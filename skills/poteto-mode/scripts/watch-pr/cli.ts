import { setTimeout as delay } from "node:timers/promises";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { parseArgs as parseArgv } from "node:util";
import {
  GhGitHubReader,
  WatcherQueryError,
  discoverStack,
  resolveContext,
} from "./github.ts";
import {
  runQueued,
  runSimple,
  statusQueryVerdict,
  verdictFactory,
  type WatchClock,
} from "./policy.ts";
import { renderJson, renderPretty } from "./render.ts";
import type * as T from "./types.ts";
import { nonEmpty, parsePrNumber } from "./types.ts";

export interface CliOptions {
  readonly owner: string | null;
  readonly repo: string | null;
  readonly pr: T.PrNumber | null;
  readonly mode: T.WatchMode;
  readonly stackPrs: readonly T.PrNumber[];
  readonly statusOnly: boolean;
  readonly pretty: boolean;
  readonly polling: T.PollingOptions;
}

const DESCRIPTION =
  "Watch one pull request, a connected stack, or an immutable queued stack.\nJSON (NDJSON while polling) is the default; --pretty renders human text.";

const HELP = `Usage: watch-pr [options]

${DESCRIPTION}

Options:
  --owner <owner>             GitHub repository owner
  --repo <repo>               GitHub repository name
  --pr <number>               pull request number
  --stack                     watch the connected open stack
  --queued-stack              watch the captured stack until all PRs merge
  --stack-prs <n,...>         frozen bottom-to-top queue (queued mode only)
  --interval <seconds>        poll interval (default: 60)
  --sweep-interval <seconds>  whole-stack sweep interval (default: 300)
  --timeout <seconds>         deadline; 0 disables it (default: 0)
  --max-query-errors <count>  consecutive query-error budget (default: 5)
  --status-only               print one status table and exit 0
  --allow-draft               do not treat a draft as a merge gate
  --pretty                    render human text instead of JSON
  -h, --help                  display help for command
`;

// Usage errors and --help share one exit path: the parser writes to io, throws,
// and main maps the thrown code. This mirrors the upstream commander contract,
// where --help exits 0 and every usage error exits EX_USAGE (64).
class UsageExit extends Error {
  readonly exitCode: number;
  constructor(exitCode: number) {
    super("usage exit");
    this.name = "UsageExit";
    this.exitCode = exitCode;
  }
}

type Io = Pick<CliRuntime, "stdout" | "stderr">;

const fail = (io: Io, message: string): never => {
  io.stderr(`error: ${message}\n`);
  throw new UsageExit(64);
};

const invalid = (io: Io, label: string, value: string, reason: string): never =>
  fail(io, `option '${label}' argument '${value}' is invalid: ${reason}`);

function numeric(
  io: Io,
  label: string,
  value: string | undefined,
  fallback: number,
  valid: (parsed: number) => boolean,
  reason: string
): number {
  if (value === undefined) return fallback;
  const parsed = Number(value);
  if (!Number.isFinite(parsed) || !valid(parsed))
    invalid(io, label, value, reason);
  return parsed;
}

function prNumber(io: Io, value: string): T.PrNumber {
  try {
    return parsePrNumber(Number(value.replace(/^#/, "")));
  } catch {
    return invalid(io, "--pr <number>", value, "must be a positive integer");
  }
}

function stackPrList(io: Io, value: string): T.NonEmpty<T.PrNumber> {
  const numbers = value
    .split(",")
    .map((part) => prNumber(io, part.trim()));
  if (new Set(numbers).size !== numbers.length)
    invalid(io, "--stack-prs <n,...>", value, "contains a duplicate PR");
  const parsed = nonEmpty(numbers);
  if (parsed === null)
    invalid(io, "--stack-prs <n,...>", value, "cannot be empty");
  return parsed;
}

export function parseArgs(
  argv: readonly string[],
  io: Pick<CliRuntime, "stdout" | "stderr">
): CliOptions {
  let values: Record<string, string | boolean | undefined>;
  try {
    ({ values } = parseArgv({
      args: [...argv],
      strict: true,
      allowPositionals: false,
      options: {
        owner: { type: "string" },
        repo: { type: "string" },
        pr: { type: "string" },
        stack: { type: "boolean" },
        "queued-stack": { type: "boolean" },
        "stack-prs": { type: "string" },
        interval: { type: "string" },
        "sweep-interval": { type: "string" },
        timeout: { type: "string" },
        "max-query-errors": { type: "string" },
        "status-only": { type: "boolean" },
        "allow-draft": { type: "boolean" },
        pretty: { type: "boolean" },
        help: { type: "boolean", short: "h" },
      },
    }));
  } catch (error) {
    return fail(io, error instanceof Error ? error.message : String(error));
  }
  if (values.help === true) {
    io.stdout(HELP);
    throw new UsageExit(0);
  }
  const stack = values.stack === true;
  const queuedStack = values["queued-stack"] === true;
  if (stack && queuedStack)
    fail(io, "option '--stack' cannot be used with option '--queued-stack'");
  const stackPrsValue = values["stack-prs"];
  if (stackPrsValue !== undefined && !queuedStack)
    fail(io, "--stack-prs requires --queued-stack");
  const prValue = values.pr;
  return {
    owner: typeof values.owner === "string" ? values.owner : null,
    repo: typeof values.repo === "string" ? values.repo : null,
    pr: typeof prValue === "string" ? prNumber(io, prValue) : null,
    mode: queuedStack ? "queued-stack" : stack ? "stack" : "single",
    stackPrs:
      typeof stackPrsValue === "string" ? stackPrList(io, stackPrsValue) : [],
    statusOnly: values["status-only"] === true,
    pretty: values.pretty === true,
    polling: {
      interval: numeric(
        io,
        "--interval <seconds>",
        values.interval as string | undefined,
        60,
        (parsed) => parsed > 0,
        "must be greater than zero"
      ),
      sweepInterval: numeric(
        io,
        "--sweep-interval <seconds>",
        values["sweep-interval"] as string | undefined,
        300,
        (parsed) => parsed > 0,
        "must be greater than zero"
      ),
      timeout: numeric(
        io,
        "--timeout <seconds>",
        values.timeout as string | undefined,
        0,
        (parsed) => parsed >= 0,
        "must be zero or greater"
      ),
      maxQueryErrors: numeric(
        io,
        "--max-query-errors <count>",
        values["max-query-errors"] as string | undefined,
        5,
        (parsed) => Number.isInteger(parsed) && parsed > 0,
        "must be a positive integer"
      ),
      allowDraft: values["allow-draft"] === true,
    },
  };
}

export interface CliRuntime {
  readonly reader: T.GitHubReader;
  readonly clock: WatchClock;
  readonly stdout: (value: string) => void;
  readonly stderr: (value: string) => void;
}

function realRuntime(): CliRuntime {
  return {
    reader: new GhGitHubReader(),
    clock: {
      now: () => performance.now() / 1_000,
      observedAt: () => new Date().toISOString(),
      sleep: async (seconds) => {
        await delay(seconds * 1_000);
      },
    },
    stdout: (value) => process.stdout.write(value),
    stderr: (value) => process.stderr.write(value),
  };
}

export async function main(
  argv: readonly string[],
  runtime: CliRuntime = realRuntime()
): Promise<number> {
  let options: CliOptions;
  try {
    options = parseArgs(argv, runtime);
  } catch (error) {
    if (!(error instanceof UsageExit)) throw error;
    return error.exitCode;
  }
  const render = options.pretty ? renderPretty : renderJson;
  const emit = (verdict: T.ProgressVerdict): void =>
    runtime.stdout(render(verdict));
  let contexts: T.NonEmpty<T.PrContext>;
  try {
    const seed = await resolveContext({
      reader: runtime.reader,
      owner: options.owner,
      repo: options.repo,
      pr: options.pr ?? options.stackPrs[0] ?? null,
    });
    contexts =
      nonEmpty(options.stackPrs.map((number) => ({ ...seed, number }))) ??
      (options.mode === "single"
        ? [seed]
        : await discoverStack(runtime.reader, seed));
  } catch (error) {
    if (!(error instanceof WatcherQueryError)) throw error;
    const verdict = statusQueryVerdict(
      verdictFactory(runtime.clock, options.mode),
      1,
      error.failure
    );
    runtime.stdout(render(verdict));
    return verdict.exitCode;
  }
  const dependencies = { reader: runtime.reader, clock: runtime.clock, emit };
  const verdict =
    options.mode === "queued-stack" && !options.statusOnly
      ? await runQueued({ dependencies, contexts, options: options.polling })
      : await runSimple({
          dependencies,
          contexts,
          mode: options.mode,
          statusOnly: options.statusOnly,
          options: options.polling,
        });
  runtime.stdout(render(verdict));
  return verdict.exitCode;
}

const invokedAs =
  process.argv[1] === undefined
    ? null
    : pathToFileURL(resolve(process.argv[1])).href;
if (invokedAs !== null && import.meta.url === invokedAs)
  process.exitCode = await main(process.argv.slice(2));
