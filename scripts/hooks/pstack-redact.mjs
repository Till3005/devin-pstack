// devin-pstack secret-redaction hook — PostToolUse output rewriting.
//
// Self-contained Node ESM (no dependencies). Registered by hooks.json for
// PostToolUse on the tools that surface externally-sourced text (file reads,
// shell output, search, web fetches, MCP calls). When a tool result contains
// high-confidence secret shapes, the hook rewrites it through
// hookSpecificOutput.updatedToolOutput — the runtime replaces the tool result
// before the model reads it, so the secret never enters context, transcripts,
// summaries, or downstream tool calls.
//
// Contract: PostToolUse stdin carries tool_name, tool_input, and
// tool_response = { success, output, error, overflow_path? }. The replacement
// is the tool_response shape with `output` (and `error`) swapped for the
// redacted text; every other field passes through untouched.
//
// Precision over recall, deliberately: a missed secret is the pre-hook status
// quo, but a false positive corrupts content the model needed. Two pattern
// families are context-free — named token shapes (PEM blocks, AKIA keys,
// ghp_ tokens, JWTs, …) and assignments whose key names a credential — while
// generic long base64/hex values only count inside credential-ish file
// contexts (.env, *.pem, ~/.aws/*, and friends). The negative corpus in
// tests/test_pstack_redact.py pins the false-positive rate at zero on
// realistic source, config, and prose.
//
// Redaction only protects, it never restricts, so it is on by default. Opt
// out in the same user config as routing
// ($XDG_CONFIG_HOME/devin/devin-pstack.json): {"version": 1,
// "redaction": false} — or set "redaction": "off". Any internal error exits 0
// with no output: the model sees the unredacted tool result, identical to the
// hook not running.
//
// The hook writes no state. Redaction counts go to stderr, which the runtime
// logs; the `[redacted by devin-pstack]` markers in the rewritten output tell
// the model what was removed.

import { realpathSync } from "node:fs";
import { readFile } from "node:fs/promises";
import { homedir } from "node:os";
import { posix, resolve, win32 } from "node:path";
import { fileURLToPath } from "node:url";

const MARKER = "[redacted by devin-pstack]";

function isRecord(value) {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

// ---------------------------------------------------------------------------
// Pattern family 1: named token shapes. Context-free — each shape is
// distinctive enough that a match is a secret essentially always.
// ---------------------------------------------------------------------------

const TOKEN_PATTERNS = [
  // A PEM private-key block is never shareable material; certificates and
  // public keys are deliberately not matched.
  { name: "pem-private-key", re: /-----BEGIN [A-Z0-9 ]*PRIVATE KEY[A-Z0-9 ]*-----[\s\S]{16,}?-----END [A-Z0-9 ]*PRIVATE KEY[A-Z0-9 ]*-----/g },
  { name: "aws-access-key-id", re: /\b(?:AKIA|ASIA|ABIA|ACCA)[0-9A-Z]{16}\b/g },
  { name: "github-token", re: /\b(?:gh[opsur]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{22,})\b/g },
  { name: "gitlab-token", re: /\bglpat-[A-Za-z0-9_-]{20,}\b/g },
  { name: "slack-token", re: /\bxox[baprs]-[A-Za-z0-9-]{10,}\b/g },
  { name: "google-api-key", re: /\bAIza[0-9A-Za-z_-]{35}\b/g },
  { name: "stripe-key", re: /\b(?:[sr]k_(?:live|test)_[0-9A-Za-z]{16,}|whsec_[0-9A-Za-z]{16,})\b/g },
  { name: "openai-anthropic-key", re: /\bsk-(?:proj|ant|admin|svcacct)-[A-Za-z0-9_-]{16,}\b|\bsk-[A-Za-z0-9]{32,}\b/g },
  { name: "age-secret-key", re: /\bAGE-SECRET-KEY-[A-Z0-9]{40,}\b/g },
  { name: "npm-token", re: /\bnpm_[A-Za-z0-9]{36}\b/g },
  { name: "pypi-token", re: /\bpypi-[A-Za-z0-9_-]{30,}\b/g },
  { name: "jwt", re: /\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b/g },
  { name: "auth-header", re: /\b(?:bearer|basic)[ \t]+[A-Za-z0-9._~+/=-]{20,}\b/gi },
];

// ---------------------------------------------------------------------------
// Pattern family 2: credential-named assignments. The regex finds
// `key [:=>] value` candidates; the key must name a credential and the value
// must look like a literal, not code. Only the value is replaced, so the
// file's structure (which variable held the secret) stays readable.
// ---------------------------------------------------------------------------

// Group 2/3 capture quoted values (spaces allowed, e.g. "my secret phrase"),
// group 4 bare values. The quote on the key side stays in group 1 (prefix).
const ASSIGNMENT_RE = /(["']?[A-Za-z_][A-Za-z0-9_.-]*["']?[ \t]*(?::|=>?)[ \t]*)(?:"([^"\n]{8,})"|'([^'\n]{8,})'|([A-Za-z0-9+/=_~.@-]{8,}))/g;

// The key names a credential when any [-_. ]-separated segment is one, when
// it ends in a credential compound (clientSecret, authToken, API_KEY), or
// when camelCase ends in Key/Secret/Token/Password/Credential. `public`
// disqualifies — public keys are meant to be shared.
const CRED_SEGMENT = new Set([
  "secret", "secrets", "token", "tokens", "password", "passwords",
  "passwd", "pwd", "credential", "credentials",
]);
const CRED_SUFFIX_RE =
  /(?:secrets?|tokens?|passwords?|passwds?|credentials?)$|(?:api|private|access|secret|client|auth|session|signing|encryption|master|service|account|ssh|gpg|pgp)keys?$/i;
const CRED_CAMEL_RE = /[a-z](?:Keys?|Secrets?|Tokens?|Passwords?|Passwds?|Credentials?)$/;

export function isCredentialKey(name) {
  const raw = name.replace(/["']/g, "");
  const lowered = raw.toLowerCase();
  const segments = lowered.split(/[-_.\s]+/).filter(Boolean);
  if (segments.includes("public")) return false;
  if (segments.some((segment) => CRED_SEGMENT.has(segment))) return true;
  // `*_key` names a credential; a field literally called "key" usually does
  // not, so a bare `key`/`keys` alone does not qualify.
  const last = segments[segments.length - 1];
  if (segments.length > 1 && (last === "key" || last === "keys")) return true;
  return CRED_SUFFIX_RE.test(lowered) || CRED_CAMEL_RE.test(raw);
}

// A value counts as literal material when it is not a path, not a URL, not a
// code reference (`process.env.X`, `get_secret`, `os.environ`), not a
// placeholder, and mixes at least two character classes. Two relaxations:
// quoted values skip the identifier check — `"hunter2"` after `password =` is
// a literal — and credential-file context skips both the identifier check and
// the class mix, because .env-style files hold literals, not references.
const IDENTIFIER_RE = /^[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*$/;
const PLACEHOLDER_RE =
  /^(?:your|changeme|change_me|example|placeholder|sample|dummy|none|null|todo|tbd|insert|fake|redacted|not.?set|xxx+|test)/i;

function isLiteralValue(value, quoted, credentialContext) {
  if (value.length < 8) return false;
  if (/^(?:~|\.{0,2})?\//.test(value) || value.includes("://")) return false;
  if (PLACEHOLDER_RE.test(value)) return false;
  if (!credentialContext) {
    if (!quoted && IDENTIFIER_RE.test(value)) return false;
    const classes =
      Number(/[a-z]/.test(value)) +
      Number(/[A-Z]/.test(value)) +
      Number(/[0-9]/.test(value)) +
      Number(/[^A-Za-z0-9]/.test(value));
    return classes >= 2;
  }
  return true;
}

// ---------------------------------------------------------------------------
// Pattern family 3: generic long encoded values, gated on credential-ish
// file context — a 30-char base64 blob in .env is a secret, the same blob in
// a source file is content. `=` or `:` assignments only; URLs and paths
// truncate before 20 chars, so they survive.
// ---------------------------------------------------------------------------

const GENERIC_ASSIGN_RE = /(["']?[A-Za-z_][A-Za-z0-9_.-]*["']?[ \t]*[:=][ \t]*["']?)([A-Za-z0-9+/=_-]{20,})(["']?)/g;

const CRED_CONTEXT_RE =
  /(\.env\b|credential|secret|\.pem\b|\.key\b|\.p12\b|\.pfx\b|id_(?:rsa|ed25519|dsa|ecdsa)|\.netrc|\.npmrc|\.pypirc|\.dockercfg|\.pgpass|\.htpasswd|kubeconfig|wp-config|\.aws[\/\\]|\.ssh[\/\\]|\.gnupg[\/\\]|\.docker[\/\\]config)/i;

export function isCredentialContext(toolInput) {
  return isRecord(toolInput) && CRED_CONTEXT_RE.test(JSON.stringify(toolInput));
}

// ---------------------------------------------------------------------------
// The scanner. Returns the rewritten text plus per-pattern hit counts.
// ---------------------------------------------------------------------------

function addCount(stats, name, n) {
  stats[name] = (stats[name] ?? 0) + n;
}

export function redactText(text, options = {}) {
  const stats = {};
  let out = text;

  for (const { name, re } of TOKEN_PATTERNS) {
    re.lastIndex = 0;
    out = out.replace(re, () => {
      addCount(stats, name, 1);
      return MARKER;
    });
  }

  ASSIGNMENT_RE.lastIndex = 0;
  out = out.replace(ASSIGNMENT_RE, (match, prefix, doubleQuoted, singleQuoted, bare) => {
    const key = /[A-Za-z_][A-Za-z0-9_.-]*/.exec(prefix)?.[0] ?? "";
    if (!isCredentialKey(key)) return match;
    const value = doubleQuoted ?? singleQuoted ?? bare;
    if (!isLiteralValue(value, bare === undefined, options.credentialContext === true)) return match;
    addCount(stats, "credential-assignment", 1);
    const quote = doubleQuoted !== undefined ? '"' : singleQuoted !== undefined ? "'" : "";
    return `${prefix}${quote}${MARKER}${quote}`;
  });

  if (options.credentialContext) {
    GENERIC_ASSIGN_RE.lastIndex = 0;
    out = out.replace(GENERIC_ASSIGN_RE, (match, prefix, value, closeQuote) => {
      addCount(stats, "credential-file-value", 1);
      return `${prefix}${MARKER}${closeQuote}`;
    });
  }

  return { text: out, stats };
}

// ---------------------------------------------------------------------------
// Config: redaction is on by default; {"version": 1, "redaction": false} (or
// "off") in the shared devin-pstack.json opts out. Same resolution as
// pstack-routing.mjs: $DEVIN_PSTACK_CONFIG_ROOT, else
// $XDG_CONFIG_HOME/devin, else ~/.config/devin (APPDATA on Windows).
// ---------------------------------------------------------------------------

function joinFor(options, ...parts) {
  return (options.platform ?? process.platform) === "win32" ? win32.join(...parts) : posix.join(...parts);
}

function resolveConfigPath(options = {}) {
  const env = options.env ?? process.env;
  if (env.DEVIN_PSTACK_CONFIG_ROOT) {
    return joinFor(options, env.DEVIN_PSTACK_CONFIG_ROOT, "devin-pstack.json");
  }
  const platform = options.platform ?? process.platform;
  if (platform === "win32") {
    if (!env.APPDATA) throw new Error("APPDATA is required to resolve devin-pstack config");
    return win32.join(env.APPDATA, "devin", "devin-pstack.json");
  }
  const configHome = env.XDG_CONFIG_HOME || posix.join(options.homeDirectory ?? homedir(), ".config");
  return posix.join(configHome, "devin", "devin-pstack.json");
}

async function redactionEnabled(options = {}) {
  try {
    const value = JSON.parse(await readFile(resolveConfigPath(options), "utf8"));
    if (isRecord(value)) {
      return value.redaction !== false && value.redaction !== "off";
    }
  } catch (error) {
    if (isRecord(error) && error.code === "ENOENT") return true;
    if (!(error instanceof SyntaxError)) throw error;
  }
  return true;
}

// ---------------------------------------------------------------------------
// Event handler.
// ---------------------------------------------------------------------------

export async function handleRedactHook(input, options = {}) {
  if (!isRecord(input) || input.hook_event_name !== "PostToolUse") return undefined;
  const response = input.tool_response;
  if (!isRecord(response)) return undefined;
  if (!(await redactionEnabled(options))) return undefined;

  const credentialContext = isCredentialContext(input.tool_input);
  const next = { ...response };
  const stats = {};
  for (const field of ["output", "error"]) {
    const text = response[field];
    if (typeof text !== "string" || text === "") continue;
    const redacted = redactText(text, { credentialContext });
    if (redacted.text !== text) {
      next[field] = redacted.text;
      for (const [name, n] of Object.entries(redacted.stats)) addCount(stats, name, n);
    }
  }
  const total = Object.values(stats).reduce((a, b) => a + b, 0);
  if (total === 0) return undefined;

  const detail = Object.entries(stats).map(([name, n]) => `${name}=${n}`).join(", ");
  process.stderr.write(
    `devin-pstack redact: ${total} redaction(s) in ${input.tool_name ?? "?"} output [${detail}]\n`,
  );
  return {
    hookSpecificOutput: {
      hookEventName: "PostToolUse",
      updatedToolOutput: next,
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
    const output = await handleRedactHook(value);
    if (output) process.stdout.write(`${JSON.stringify(output)}\n`);
  } catch {
    // Fail open: exit 0, no stdout. The model sees the unredacted result.
    console.error("devin-pstack redact hook failed; continuing without redaction");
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
