// Live progress for `npm test`, written to stderr while node --test buffers
// TAP per file on stdout. Wired through --test-reporter in package.json; the
// reporter contract is an async generator yielding chunks for its destination.
import path from "node:path";

const HEARTBEAT_MS = Number(process.env.STATECHART_TEST_HEARTBEAT_MS) || 30_000;

// File-level events carry line 1, column 1, and a name that is the file's own
// path; tests inside files carry their declaration site and title instead.
const isFile = (data) =>
  typeof data === "object" &&
  data !== null &&
  data.line === 1 &&
  data.column === 1 &&
  typeof data.name === "string" &&
  typeof data.file === "string" &&
  path.basename(data.name) === path.basename(data.file);

const elapsed = (start) => {
  const s = Math.max(0, Math.round((Date.now() - start) / 1000));
  return s < 60 ? `${s}s` : `${Math.floor(s / 60)}m${String(s % 60).padStart(2, "0")}s`;
};

export default async function* progress(source) {
  const running = new Map();
  let total = 0;
  let done = 0;
  const heartbeat = setInterval(() => {
    if (!running.size) return;
    const files = [...running].map(([file, at]) => `${path.basename(file)} (${elapsed(at)})`);
    process.stderr.write(`… still running: ${files.join(", ")}\n`);
  }, HEARTBEAT_MS);
  heartbeat.unref();
  for await (const { type, data } of source) {
    if (isFile(data)) {
      if (type === "test:enqueue") {
        total += 1;
      } else if (type === "test:dequeue") {
        running.set(data.file, Date.now());
        process.stderr.write(`▶ ${path.basename(data.file)} — ${done + running.size}/${total} files started\n`);
      } else if (type === "test:complete") {
        done += 1;
        const at = running.get(data.file);
        running.delete(data.file);
        const mark = data.details?.passed === false ? "✗" : "✓";
        const took = at === undefined ? "?" : elapsed(at);
        process.stderr.write(`${mark} ${path.basename(data.file)} finished in ${took} — ${done}/${total} files done\n`);
      }
    }
    yield "";
  }
}
