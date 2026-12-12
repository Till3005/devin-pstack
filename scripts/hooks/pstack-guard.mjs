// devin-pstack repo guard hook — opt-in per repo.
//
// Self-contained Node ESM (no dependencies). Registered by hooks.json for
// PreToolUse (shell tools) and Stop. The hook is a universal pass-through —
// exit 0, no output — unless the working repo opts in with a config file at
// <repo>/.devin/pstack-guard.json:
//
//   {
//     "version": 1,
//     "verify": "python3 scripts/validate_plugin.py && python3 -m unittest discover -s tests",
//     "guardCommit": true,
//     "stopReminder": true,
//     "verifyTimeoutSeconds": 120
//   }
//
// Discovery walks up from DEVIN_PROJECT_DIR (the runtime sets it to the
// project root) or, failing that, the hook's own cwd. The first config found
// wins, but the walk never crosses a `.git` boundary: a nested repo without
// its own config is not governed by a parent repo's file. A stray config in
// a non-repo directory still opts in for whatever runs beneath it — the file
// is the consent; verify then runs with that directory as cwd.
//
// PreToolUse (guardCommit): when a shell command segment invokes `git
// commit`, the configured verify command runs at the repo root under
// /bin/sh -c. Failure blocks the tool call with the output tail as the
// reason; a timeout also blocks (an unverified commit must not pass).
// Matching precision: the command text is split on unquoted separators
// (`;`, `&&`, `||`, `|`, `&`, newline, `$(...)`, backticks, parens) while
// single- and double-quoted text is skipped — `echo "git commit"` does not
// match. Per segment, leading env assignments and prefix keywords
// (sudo/time/exec/then/do/...) are stripped, git's own global options
// (-C, -c, --git-dir, ...) are skipped, and the first real token must be
// `git` (or `git-commit`, or an absolute path to either) followed by the
// `commit` subcommand. `sh -c "<cmd>"` and `eval "<cmd>"` recurse one level.
// Known gaps by design: shell aliases (`git ci`), helper scripts, and
// xargs/nice-style wrappers that interpose option-bearing prefixes are not
// detected — this gates the normal commit path, it is not a sandbox.
//
// Stop (stopReminder): if the session stops while the opted-in repo has
// uncommitted changes (git status --porcelain), the hook emits
// additionalContext reminding the agent to run verify before finishing.
// It never blocks stopping: the docs warn a blocking Stop hook can loop the
// agent, and a fail-open reminder carries the same information without the
// loop risk. `stop_hook_active` suppresses repeats within one stop attempt.
// Docs list additionalContext for UserPromptSubmit/SessionStart/PostToolUse
// but not Stop, so the reminder is best-effort: if the runtime drops it,
// nothing breaks.
//
// Fail-open everywhere, matching pstack-routing.mjs: any internal error —
// missing tools, unreadable config, spawn failure — exits 0 with no output.
// The hook writes no state. A verify-result cache keyed by working-tree
// content hash was considered and deferred: a content-accurate hash of
// tracked + untracked files without index side-effects is not simple, and a
// name-only hash would let stale passes cover edited content. Future work.

import { realpathSync } from "node:fs";
import { access, readFile } from "node:fs/promises";
import { spawn } from "node:child_process";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const CONFIG_RELATIVE = ".devin/pstack-guard.json";
const DEFAULT_VERIFY_TIMEOUT_SECONDS = 120;
const GIT_STATUS_TIMEOUT_MS = 10_000;
const REASON_TAIL_LIMIT = 4_000;
const SHELL_TOOLS = new Set(["exec", "write_to_process"]);
const HOOK_EVENTS = new Set(["PreToolUse", "Stop"]);

function isRecord(value) {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

// ---------------------------------------------------------------------------
// Opt-in discovery: walk up from startDir. First config wins; a .git entry
// (dir or worktree file) without a config stops the walk — parent repos do
// not leak their opt-in into nested repos.
// ---------------------------------------------------------------------------

async function pathExists(path) {
  try {
    await access(path);
    return true;
  } catch {
    return false;
  }
}

export async function findGuardConfigPath(startDir) {
  let dir = resolve(startDir);
  for (;;) {
    const candidate = resolve(dir, CONFIG_RELATIVE);
    if (await pathExists(candidate)) return candidate;
    if (await pathExists(resolve(dir, ".git"))) return null;
    const parent = dirname(dir);
    if (parent === dir) return null;
    dir = parent;
  }
}

function parseGuardConfig(source) {
  let value;
  try {
    value = JSON.parse(source);
  } catch {
    return null;
  }
  if (!isRecord(value) || value.version !== 1) return null;
  const timeout = value.verifyTimeoutSeconds;
  return {
    verify: typeof value.verify === "string" && value.verify.trim() !== "" ? value.verify : null,
    guardCommit: value.guardCommit !== false,
    stopReminder: value.stopReminder !== false,
    verifyTimeoutSeconds:
      typeof timeout === "number" && Number.isFinite(timeout) && timeout > 0
        ? timeout
        : DEFAULT_VERIFY_TIMEOUT_SECONDS,
  };
}

async function readGuardConfig(startDir) {
  const path = await findGuardConfigPath(startDir);
  if (!path) return null;
  let source;
  try {
    source = await readFile(path, "utf8");
  } catch {
    return null;
  }
  const config = parseGuardConfig(source);
  if (!config) return null;
  // The repo/project root is the directory holding .devin/.
  return { ...config, root: dirname(dirname(path)) };
}

// ---------------------------------------------------------------------------
// Commit-command detection. Two passes: split on unquoted command
// separators, then tokenize each segment stripping quotes.
// ---------------------------------------------------------------------------

const ASSIGNMENT_RE = /^[A-Za-z_][A-Za-z0-9_]*=/;
const PREFIX_KEYWORDS = new Set([
  "sudo", "doas", "time", "command", "builtin", "exec", "noglob",
  "then", "do", "else", "elif", "{", "!", "(",
]);
// git global options that take a separate argument token.
const GIT_VALUE_OPTIONS = new Set(["-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"]);
const SH_WRAPPERS = new Set(["sh", "bash", "zsh", "dash", "ash", "ksh"]);

export function splitCommandSegments(text) {
  const segments = [];
  let current = "";
  let state = "normal"; // normal | single | double
  let i = 0;
  const flush = () => {
    if (current.trim() !== "") segments.push(current);
    current = "";
  };
  while (i < text.length) {
    const c = text[i];
    if (state === "single") {
      // POSIX: nothing inside '...' is substituted; quotes close only on '.
      if (c === "'") state = "normal";
      current += c;
    } else if (state === "double") {
      if (c === "\\") {
        current += c + (text[i + 1] ?? "");
        i += 1;
      } else if (c === '"') {
        state = "normal";
        current += c;
      } else if (c === "`" || (c === "$" && text[i + 1] === "(")) {
        // Substitution still executes inside "..." — split and rescan the
        // inner text as a normal segment.
        flush();
        state = "normal";
        i += c === "$" ? 1 : 0;
      } else {
        current += c;
      }
    } else {
      if (c === "\\") {
        current += c + (text[i + 1] ?? "");
        i += 1;
      } else if (c === "'") {
        state = "single";
        current += c;
      } else if (c === '"') {
        state = "double";
        current += c;
      } else if (c === "`") {
        flush();
      } else if (c === "$" && text[i + 1] === "(") {
        flush();
        i += 1;
      } else if (c === "&" && text[i + 1] === "&") {
        flush();
        i += 1;
      } else if (c === "|" && text[i + 1] === "|") {
        flush();
        i += 1;
      } else if (c === ";" || c === "\n" || c === "|" || c === "&" || c === "(" || c === ")") {
        flush();
      } else {
        current += c;
      }
    }
    i += 1;
  }
  flush();
  return segments;
}

function tokenizeSegment(segment) {
  const tokens = [];
  let current = "";
  let state = "normal";
  for (let i = 0; i < segment.length; i += 1) {
    const c = segment[i];
    if (state === "single") {
      if (c === "'") state = "normal";
      else current += c;
    } else if (state === "double") {
      if (c === "\\") {
        if (i + 1 < segment.length) current += segment[i + 1];
        i += 1;
      } else if (c === '"') {
        state = "normal";
      } else {
        current += c;
      }
    } else {
      if (c === "\\") {
        if (i + 1 < segment.length) current += segment[i + 1];
        i += 1;
      } else if (c === "'") {
        state = "single";
      } else if (c === '"') {
        state = "double";
      } else if (/\s/.test(c) || c === ">" || c === "<") {
        if (current !== "") {
          tokens.push(current);
          current = "";
        }
      } else {
        current += c;
      }
    }
  }
  if (current !== "") tokens.push(current);
  return tokens;
}

function isGitToken(token) {
  return /(^|\/)git(?:\.exe)?$/.test(token) || /(^|\/)git-commit(?:\.exe)?$/.test(token);
}

// Does `tokens` invoke `git commit`? Caller passes the segment's tokens.
function tokensInvokeCommit(tokens, depth) {
  let i = 0;
  while (i < tokens.length && (ASSIGNMENT_RE.test(tokens[i]) || PREFIX_KEYWORDS.has(tokens[i]))) {
    i += 1;
  }
  if (i >= tokens.length) return false;
  const first = tokens[i];

  // sh -c "<cmd>" / bash -lc "<cmd>" / eval "<cmd>" recurse one level.
  if (depth === 0) {
    if (SH_WRAPPERS.has(first.replace(/^.*\//, ""))) {
      const flagIndex = tokens.findIndex((t, j) => j > i && /^-[a-zA-Z]*c/.test(t));
      if (flagIndex >= 0 && flagIndex + 1 < tokens.length) {
        return isCommitCommand(tokens[flagIndex + 1], depth + 1);
      }
      return false;
    }
    if (first === "eval" && i + 1 < tokens.length) {
      return isCommitCommand(tokens.slice(i + 1).join(" "), depth + 1);
    }
  }

  if (!isGitToken(first)) return false;
  if (/-commit(?:\.exe)?$/.test(first)) return true; // git-commit dashed builtin

  // Skip git's own global options; known value-taking ones consume an arg.
  let j = i + 1;
  while (j < tokens.length && tokens[j].startsWith("-")) {
    const opt = tokens[j];
    if (GIT_VALUE_OPTIONS.has(opt)) j += 1;
    j += 1;
  }
  return tokens[j] === "commit";
}

export function isCommitCommand(text, depth = 0) {
  for (const segment of splitCommandSegments(text)) {
    if (tokensInvokeCommit(tokenizeSegment(segment), depth)) return true;
  }
  return false;
}

// ---------------------------------------------------------------------------
// Subprocess helpers. Bounded output, explicit timeouts.
// ---------------------------------------------------------------------------

function runCommand(command, args, options) {
  return new Promise((resolvePromise) => {
    let settled = false;
    const finish = (result) => {
      if (!settled) {
        settled = true;
        resolvePromise(result);
      }
    };
    let child;
    try {
      child = spawn(command, args, {
        cwd: options.cwd,
        env: options.env ?? process.env,
        stdio: ["ignore", "pipe", "pipe"],
        // New process group so a timed-out shell's children die with it —
        // otherwise a surviving grandchild holds the stdout pipe open and
        // this hook never exits (observed on Linux dash; macOS sh execs a
        // lone -c command and hides it).
        detached: process.platform !== "win32",
      });
    } catch (error) {
      finish({ error });
      return;
    }
    let output = "";
    const collect = (chunk) => {
      output += chunk.toString();
      if (output.length > REASON_TAIL_LIMIT * 4) {
        output = output.slice(-REASON_TAIL_LIMIT * 4);
      }
    };
    child.stdout.on("data", collect);
    child.stderr.on("data", collect);
    const timer = setTimeout(() => {
      try {
        if (process.platform === "win32") child.kill("SIGKILL");
        else process.kill(-child.pid, "SIGKILL");
      } catch {
        try {
          child.kill("SIGKILL");
        } catch {
          /* already gone */
        }
      }
      // Destroy our read ends so a stubborn writer cannot pin the event loop.
      child.stdout.destroy();
      child.stderr.destroy();
      finish({ timedOut: true, output });
    }, options.timeoutMs);
    timer.unref?.();
    child.on("error", (error) => {
      clearTimeout(timer);
      finish({ error, output });
    });
    child.on("close", (code) => {
      clearTimeout(timer);
      finish({ code, output });
    });
  });
}

function tail(text) {
  const trimmed = (text ?? "").trim();
  return trimmed.length > REASON_TAIL_LIMIT ? trimmed.slice(-REASON_TAIL_LIMIT) : trimmed;
}

async function hasUncommittedChanges(root) {
  const result = await runCommand("git", ["-C", root, "status", "--porcelain"], {
    cwd: root,
    timeoutMs: GIT_STATUS_TIMEOUT_MS,
  });
  if (result.error || result.timedOut || result.code !== 0) return false;
  return result.output.trim() !== "";
}

// ---------------------------------------------------------------------------
// Event handlers.
// ---------------------------------------------------------------------------

function projectDir(input, options) {
  const env = options.env ?? process.env;
  return (
    options.projectDir ??
    (typeof env.DEVIN_PROJECT_DIR === "string" && env.DEVIN_PROJECT_DIR !== ""
      ? env.DEVIN_PROJECT_DIR
      : undefined) ??
    options.cwd ??
    process.cwd()
  );
}

function extractCommandText(input) {
  const toolInput = input.tool_input;
  if (!isRecord(toolInput)) return null;
  if (typeof toolInput.command === "string") return toolInput.command;
  if (typeof toolInput.text_input === "string") return toolInput.text_input;
  if (typeof toolInput.bytes_input === "string") {
    // <CR>/<LF> are command terminators; other <...> tokens are keys.
    return toolInput.bytes_input
      .replace(/<CR>/gi, "\n")
      .replace(/<LF>/gi, "\n")
      .replace(/<[^>]*>/g, " ");
  }
  return null;
}

async function handlePreToolUse(input, options) {
  if (!SHELL_TOOLS.has(input.tool_name)) return undefined;
  const commandText = extractCommandText(input);
  if (!commandText || !isCommitCommand(commandText)) return undefined;

  const guard = await readGuardConfig(projectDir(input, options));
  if (!guard || !guard.guardCommit || !guard.verify) return undefined;

  const timeoutMs = guard.verifyTimeoutSeconds * 1_000;
  const shell = process.platform === "win32" ? "cmd.exe" : "/bin/sh";
  const flag = process.platform === "win32" ? "/c" : "-c";
  const result = await runCommand(shell, [flag, guard.verify], {
    cwd: guard.root,
    timeoutMs,
  });
  if (result.error) return undefined; // verify could not run — fail open
  if (result.code === 0) return undefined;

  const reason = result.timedOut
    ? `devin-pstack guard: verify timed out after ${guard.verifyTimeoutSeconds}s ` +
      `(${guard.verify}); commit blocked. Raise verifyTimeoutSeconds in .devin/pstack-guard.json if it should be longer.`
    : `devin-pstack guard: verify failed (exit ${result.code}) in ${guard.root}; commit blocked.\n\n${tail(result.output)}`;
  return { decision: "block", reason };
}

async function handleStop(input, options) {
  if (input.stop_hook_active === true) return undefined;
  const guard = await readGuardConfig(projectDir(input, options));
  if (!guard || !guard.stopReminder) return undefined;
  if (!(await hasUncommittedChanges(guard.root))) return undefined;

  const verify = guard.verify
    ? ` Run the configured verify (\`${guard.verify}\`) and commit or stash before finishing.`
    : "";
  return {
    hookSpecificOutput: {
      hookEventName: "Stop",
      additionalContext:
        `devin-pstack guard: ${guard.root} opts in via .devin/pstack-guard.json and has ` +
        `uncommitted changes.${verify}` +
        (guard.guardCommit && guard.verify
          ? " `git commit` is blocked until verify passes."
          : ""),
    },
  };
}

export async function handleGuardHook(input, options = {}) {
  if (!isRecord(input) || !HOOK_EVENTS.has(input.hook_event_name)) return undefined;
  if (input.hook_event_name === "PreToolUse") return handlePreToolUse(input, options);
  return handleStop(input, options);
}

async function readStdin() {
  let source = "";
  for await (const chunk of process.stdin) source += chunk.toString();
  return JSON.parse(source);
}

async function main() {
  try {
    const value = await readStdin();
    const output = await handleGuardHook(value);
    if (output) process.stdout.write(`${JSON.stringify(output)}\n`);
  } catch {
    // Fail open: exit 0, no stdout. The session continues ungated.
    console.error("devin-pstack guard hook failed; continuing without enforcement");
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
