// devin-pstack sticky poteto-mode routing hook.
//
// Self-contained Node ESM (no dependencies). Registered by hooks.json for
// UserPromptSubmit, PostCompaction, and SessionStart. Reads the hook event as
// JSON on stdin and, when poteto-mode routing should be injected or refreshed,
// prints a hookSpecificOutput object on stdout.
//
// Ported from raffr85/pstack-devin (MIT). Adapted to devin-pstack's two install
// layouts: the skill may be invoked as `/poteto-mode` (bare symlink install) or
// `/devin-pstack:poteto-mode` (managed plugin install).
//
// Plugin hooks are best effort and fail open: any error below exits 0 with no
// output so the session continues untouched.

import { createHash, randomUUID } from "node:crypto";
import { realpathSync } from "node:fs";
import { chmod, mkdir, readFile, readdir, rename, rm, stat, writeFile } from "node:fs/promises";
import { homedir } from "node:os";
import { basename, dirname, posix, resolve, win32 } from "node:path";
import { fileURLToPath } from "node:url";

const SESSION_STATE_TTL_MS = 30 * 24 * 60 * 60 * 1_000;

// ---------------------------------------------------------------------------
// Session state: one hashed mode-0600 JSON file per session_id, atomic writes,
// TTL cleanup. Storage root prefers the plugin-provided PLUGIN_DATA dir (which
// survives plugin updates), then XDG_DATA_HOME / %APPDATA% fallbacks.
// ---------------------------------------------------------------------------

function isRecord(value) {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isMissingFile(error) {
  return isRecord(error) && error.code === "ENOENT";
}

function requireSessionId(sessionId) {
  if (typeof sessionId !== "string" || sessionId.trim() === "" || sessionId.length > 1024) {
    throw new Error("a non-empty Devin hook session_id is required");
  }
  return sessionId;
}

function parseSessionState(source) {
  let value;
  try {
    value = JSON.parse(source);
  } catch {
    return null;
  }
  if (
    !isRecord(value) ||
    value.version !== 1 ||
    (value.status !== "active" && value.status !== "opted-out") ||
    typeof value.updatedAt !== "number" ||
    !Number.isFinite(value.updatedAt)
  ) {
    return null;
  }
  return { version: 1, status: value.status, updatedAt: value.updatedAt };
}

function joinFor(options, ...parts) {
  return (options.platform ?? process.platform) === "win32" ? win32.join(...parts) : posix.join(...parts);
}

export function resolveSessionStateRoot(options = {}) {
  const env = options.env ?? process.env;
  if (env.DEVIN_PSTACK_STATE_ROOT) return env.DEVIN_PSTACK_STATE_ROOT;
  if (env.PLUGIN_DATA) return joinFor(options, env.PLUGIN_DATA, "sessions");

  const platform = options.platform ?? process.platform;
  if (platform === "win32") {
    if (!env.APPDATA) {
      throw new Error("APPDATA is required to resolve the devin-pstack session-state root");
    }
    return win32.join(env.APPDATA, "devin", "devin-pstack", "sessions");
  }
  const dataHome = env.XDG_DATA_HOME || posix.join(options.homeDirectory ?? homedir(), ".local", "share");
  return posix.join(dataHome, "devin", "devin-pstack", "sessions");
}

export function getSessionStatePath(sessionId, options = {}) {
  const key = createHash("sha256").update(requireSessionId(sessionId)).digest("hex");
  return joinFor(options, resolveSessionStateRoot(options), `${key}.json`);
}

async function readSessionState(sessionId, options = {}) {
  const path = getSessionStatePath(sessionId, options);
  let state;
  try {
    state = parseSessionState(await readFile(path, "utf8"));
  } catch (error) {
    if (isMissingFile(error)) return null;
    throw error;
  }
  if (!state) return null;

  const now = options.now ?? Date.now();
  const ttlMs = options.ttlMs ?? SESSION_STATE_TTL_MS;
  if (state.updatedAt <= now - ttlMs) {
    await rm(path, { force: true });
    return null;
  }
  return state;
}

async function writeSessionState(sessionId, status, options = {}) {
  if (status !== "active" && status !== "opted-out") {
    throw new Error(`invalid devin-pstack session routing status: ${String(status)}`);
  }

  const state = { version: 1, status, updatedAt: options.now ?? Date.now() };
  const path = getSessionStatePath(sessionId, options);
  const root = dirname(path);
  await mkdir(root, { recursive: true, mode: 0o700 });
  if (process.platform !== "win32") await chmod(root, 0o700);

  const temporaryName = `.${basename(path)}.${process.pid}.${randomUUID()}.tmp`;
  const temporaryPath = joinFor(options, root, temporaryName);
  try {
    await writeFile(temporaryPath, `${JSON.stringify(state)}\n`, {
      encoding: "utf8",
      flag: "wx",
      mode: 0o600,
    });
    await rename(temporaryPath, path);
    if (process.platform !== "win32") await chmod(path, 0o600);
  } finally {
    await rm(temporaryPath, { force: true });
  }
  return state;
}

async function cleanupExpiredSessionStates(options = {}) {
  const root = resolveSessionStateRoot(options);
  let entries;
  try {
    entries = await readdir(root, { withFileTypes: true });
  } catch (error) {
    if (isMissingFile(error)) return 0;
    throw error;
  }

  const now = options.now ?? Date.now();
  const ttlMs = options.ttlMs ?? SESSION_STATE_TTL_MS;
  let removed = 0;
  for (const entry of entries) {
    if (!entry.isFile()) continue;
    const path = joinFor(options, root, entry.name);

    let expired = false;
    if (entry.name.endsWith(".json")) {
      try {
        const state = parseSessionState(await readFile(path, "utf8"));
        expired = state !== null && state.updatedAt <= now - ttlMs;
        if (!state) expired = (await stat(path)).mtimeMs <= now - ttlMs;
      } catch (error) {
        if (isMissingFile(error)) continue;
        throw error;
      }
    } else if (entry.name.endsWith(".tmp")) {
      try {
        expired = (await stat(path)).mtimeMs <= now - ttlMs;
      } catch (error) {
        if (isMissingFile(error)) continue;
        throw error;
      }
    }

    if (expired) {
      await rm(path, { force: true });
      removed += 1;
    }
  }
  return removed;
}

// ---------------------------------------------------------------------------
// Routing decisions. Pure logic: event + prompt + routing mode + stored state
// in, decision (kind, optional state transition, optional context) out.
//
// State machine:
//   inactive  --activation token-->  active
//   active    --substantive prompt or PostCompaction-->  reinforce (stays active)
//   active    --opt-out token-->  opted-out
//   opted-out --activation token-->  active   (only explicit re-invocation)
// ---------------------------------------------------------------------------

export const ACTIVATION_TOKENS = ["/poteto-mode", "/devin-pstack:poteto-mode"];
export const OPT_OUT_TOKEN = "/poteto-mode off";

const ROUTING_MODES = new Set(["manual-sticky", "auto", "off"]);
const DEFAULT_ROUTING_MODE = "manual-sticky";

const HOOK_EVENTS = new Set(["UserPromptSubmit", "PostCompaction", "SessionStart"]);

// Bare `/poteto-mode` (symlink install) or `/devin-pstack:poteto-mode`
// (managed plugin install). Word boundaries keep `/poteto-mode-extra` and
// `/other-plugin:poteto-mode` from matching.
const ACTIVATION_RE = /(?:^|\s)\/(?:devin-pstack:)?poteto-mode(?=$|\s)/i;
const OPT_OUT_RE = new RegExp(
  "(?:^|\\s)\\/(?:devin-pstack:)?poteto-mode\\s+(?:off|--off|disable|stop)(?=$|\\s|[.!?])" +
    "|(?:^|\\s)(?:opt out of|exit|disable|stop)\\s+(?:poteto[- ]mode|devin-pstack)(?=$|\\s|[.!?])",
  "i",
);
const TRIVIAL_RE = /^(?:hi|hello|hey|thanks|thank you|ok|okay|got it|sounds good|bye)$/;

function hasActivationToken(prompt) {
  return ACTIVATION_RE.test(prompt);
}

function hasOptOut(prompt) {
  return OPT_OUT_RE.test(prompt);
}

function isTrivialPrompt(prompt) {
  const normalized = prompt
    .trim()
    .toLowerCase()
    .replace(/[.!?,]+$/g, "")
    .replace(/\s+/g, " ");
  return TRIVIAL_RE.test(normalized);
}

function activeContext(event) {
  const compaction =
    event === "PostCompaction"
      ? " Context compaction just completed, so this mandate is being re-injected."
      : "";
  return (
    `poteto-mode is active for this session (devin-pstack sticky routing).${compaction}` +
    " Keep following the poteto-mode skill's SKILL.md in full — re-read it if it was compacted away —" +
    " including its worker.md operator rules for every agent you start." +
    ` Routing persists across later substantive turns and compaction until the user opts out with \`${OPT_OUT_TOKEN}\`.`
  );
}

function optOutContext() {
  return (
    "poteto-mode routing is off for this session (devin-pstack)." +
    " Do not re-apply the poteto-mode skill's mandates automatically." +
    " Only an explicit new `/poteto-mode` or `/devin-pstack:poteto-mode` invocation re-activates it."
  );
}

const AUTO_ROUTING_GUIDANCE =
  "devin-pstack auto-routing is configured. For each non-trivial engineering or investigation prompt," +
  " invoke the poteto-mode skill (`/poteto-mode`, or `/devin-pstack:poteto-mode` under a managed install)" +
  " and read its SKILL.md in full. Skip it for greetings, thanks, acknowledgements, and other casual turns." +
  " This SessionStart guidance does not itself activate sticky routing.";

export function decideRouting(input) {
  if (input.mode === "off") return { kind: "none" };

  if (input.event === "SessionStart") {
    if (input.mode !== "auto" || input.state?.status === "opted-out") return { kind: "none" };
    return { kind: "guide", additionalContext: AUTO_ROUTING_GUIDANCE };
  }

  if (input.event === "PostCompaction") {
    if (input.state?.status !== "active") return { kind: "none" };
    return {
      kind: "reinforce",
      nextStatus: "active", // refresh updatedAt so the TTL measures last activity
      additionalContext: activeContext(input.event),
    };
  }

  const prompt = input.prompt ?? "";
  if (hasOptOut(prompt)) {
    return { kind: "opt-out", nextStatus: "opted-out", additionalContext: optOutContext() };
  }
  if (hasActivationToken(prompt)) {
    return {
      kind: "activate",
      nextStatus: "active",
      additionalContext: activeContext(input.event),
    };
  }
  if (input.state?.status === "opted-out") return { kind: "none" };
  if (isTrivialPrompt(prompt)) return { kind: "none" };
  if (input.state?.status === "active") {
    return {
      kind: "reinforce",
      nextStatus: "active",
      additionalContext: activeContext(input.event),
    };
  }
  if (input.mode === "auto" && prompt.trim() !== "") {
    return {
      kind: "activate",
      nextStatus: "active",
      additionalContext: activeContext(input.event),
    };
  }
  return { kind: "none" };
}

// ---------------------------------------------------------------------------
// Config: {"version": 1, "routingMode": "manual-sticky" | "auto" | "off"} in
// $XDG_CONFIG_HOME/devin/devin-pstack.json (or %APPDATA%\devin\devin-pstack.json).
// Missing or malformed config means manual-sticky.
// ---------------------------------------------------------------------------

function resolveRoutingConfigPath(options = {}) {
  const env = options.env ?? process.env;
  const platform = options.platform ?? process.platform;
  if (env.DEVIN_PSTACK_CONFIG_ROOT) {
    return joinFor(options, env.DEVIN_PSTACK_CONFIG_ROOT, "devin-pstack.json");
  }
  if (platform === "win32") {
    if (!env.APPDATA) throw new Error("APPDATA is required to resolve devin-pstack routing config");
    return win32.join(env.APPDATA, "devin", "devin-pstack.json");
  }
  const configHome = env.XDG_CONFIG_HOME || posix.join(options.homeDirectory ?? homedir(), ".config");
  return posix.join(configHome, "devin", "devin-pstack.json");
}

async function readRoutingMode(options = {}) {
  try {
    const value = JSON.parse(await readFile(resolveRoutingConfigPath(options), "utf8"));
    if (
      isRecord(value) &&
      value.version === 1 &&
      typeof value.routingMode === "string" &&
      ROUTING_MODES.has(value.routingMode)
    ) {
      return value.routingMode;
    }
  } catch (error) {
    if (!isMissingFile(error) && !(error instanceof SyntaxError)) throw error;
  }
  return DEFAULT_ROUTING_MODE;
}

export async function handleRoutingHook(input, options = {}) {
  if (!HOOK_EVENTS.has(input.hook_event_name)) return undefined;
  if (typeof input.session_id !== "string" || input.session_id.trim() === "") return undefined;

  await cleanupExpiredSessionStates(options);
  const mode = await readRoutingMode(options);
  const state = await readSessionState(input.session_id, options);
  const decision = decideRouting({
    event: input.hook_event_name,
    prompt: typeof input.prompt === "string" ? input.prompt : undefined,
    mode,
    state,
  });

  if (decision.nextStatus) {
    await writeSessionState(input.session_id, decision.nextStatus, options);
  }
  if (!decision.additionalContext) return undefined;
  return {
    hookSpecificOutput: {
      hookEventName: input.hook_event_name,
      additionalContext: decision.additionalContext,
    },
  };
}

async function readStdin() {
  let source = "";
  for await (const chunk of process.stdin) source += chunk.toString();
  return JSON.parse(source);
}

async function main() {
  try {
    const value = await readStdin();
    if (!isRecord(value)) return;
    const output = await handleRoutingHook(value);
    if (output) process.stdout.write(`${JSON.stringify(output)}\n`);
  } catch {
    // Fail open: exit 0, no stdout. The session continues without injection.
    console.error("devin-pstack routing hook failed; continuing without injection");
  }
}

function invokedDirectly() {
  try {
    if (!process.argv[1]) return false;
    return realpathSync(fileURLToPath(import.meta.url)) === realpathSync(resolve(process.argv[1]));
  } catch {
    return false;
  }
}

if (invokedDirectly()) await main();
