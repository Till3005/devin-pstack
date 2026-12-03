#!/usr/bin/env python3
"""Paid cloud sessions on picker-only SWE-2.x models, via `devin --cloud`.

This script does NOT create free sessions — none can be scripted. The
server rejects every API, CLI, and pty-driven free-mode start: only a
human picking "Free (powered by SWE-2)" in the webapp/Desktop gets
`selected_devin_mode: free-for-teams`. A session started here reads back
`selected_devin_mode: swe-2-*` — a paid preview tier that draws real
plan quota regardless of what the picker UI suggests.

Its real niche: SWE-2.x is the only model family the v3 API cannot
reach. The API rejects `swe-2-1` and `swe-2-flash` outright, and
`swe-2-medium`/`swe-2-high`/`swe-2-max` are rejected for the account;
`devin --cloud -p --model` silently ignores --model. Driving the
interactive REPL's `/model <capability>` (or the arrow-key picker)
before the first message is the only programmatic path that lands a
cloud session on an SWE-2.x model. This script spawns the REPL under a
pty, answers the terminal queries the TUI blocks on (ESC[6n, ESC[?u,
ESC[c), sets the capability, then sends the prompt and streams the
ANSI-stripped transcript until the turn completes.

Completion heuristic, stated honestly: the TUI emits a proprietary OSC
`ESC]7501;state=<name>:app=devin` — `state=working` while the agent runs
and `state=idle` when it returns. The turn is done when `idle` is seen
after `working`, or when output has been quiet for --quiet-secs after work
started (the thinking spinner redraws constantly, so quiet output really
does mean the turn ended). Both are heuristics; `cloud_session.py status`
on the created session is the authoritative check.

Safety: a wrong-model session burns real plan quota, so the script refuses
to send the prompt unless it observed `✓ Capability set to <requested>`
with no `Could not change` error afterwards. Only the SWE-2.x picker
entries are accepted — every other mode is reachable through the v3 API
via `cloud_session.py create`, so this tool stays the SWE-2.x-only path.

Approval contract: every session this script creates is paid — it draws
real plan quota. The agent invoking it must have explicit user approval
and a user-chosen --model first — the script enforces the flag, it
cannot verify the approval.
"""
from __future__ import annotations

import argparse
import fcntl
import os
import pty
import re
import select
import signal
import struct
import sys
import termios
import time
from pathlib import Path

# Verified against devin 3000.16.11 (2026-12). `/model` accepts a full
# display name verbatim; anything else prints `✗ Unknown capability`.
# These are the picker's SWE-2.x entries — paid preview tiers, selected
# only here because the v3 API cannot reach them. The picker's other
# entries (Fusion/Ultra/Normal/Lite, Gemini 4 Neon) are API-reachable or
# non-SWE-2.x and are rejected up front.
SWE2_CAPABILITIES = (
    'SWE-2.1 Low (Preview)',
    'SWE-2.1 Medium (Preview)',
    'SWE-2.1 High (Preview)',
    'SWE-2.1 Extra High (Preview)',
    'SWE-2.1 Max (Preview)',
    'SWE-2.1 Low (Ultrafast)',
    'SWE-2.1 Medium (Ultrafast)',
    'SWE-2.1 High (Ultrafast)',
    'SWE-2.1 Extra High (Ultrafast)',
    'SWE-2.1 Max (Ultrafast)',
    'SWE-2 Flash Medium (Preview)',
    'SWE-2 Flash High (Preview)',
    'SWE-2 Flash Max (Preview)',
    'SWE-2 Flash Medium (Ultrafast)',
    'SWE-2 Flash High (Ultrafast)',
    'SWE-2 Flash Max (Ultrafast)',
)

# Bare names map to the effort level the interactive picker preselects.
MODEL_ALIASES = {
    'swe-2.1': 'SWE-2.1 Low (Preview)',
    'swe-2 flash': 'SWE-2 Flash Medium (Preview)',
}

# Cursor order of the interactive picker, used only as a fallback for CLIs
# that reject the direct `/model <name>` form.
PICKER_ORDER = ('Fusion', 'Ultra', 'Normal', 'Lite', 'SWE-2.1', 'SWE-2 Flash', 'Gemini 4 Neon')

# Answers for the terminal queries the TUI waits on before it will draw.
# ESC[6n wants a cursor-position report, ESC[?u is the kitty keyboard
# query, ESC[c is the device-attributes query.
TERMINAL_QUERIES = (
    (b'\x1b[6n', b'\x1b[1;1R'),
    (b'\x1b[?u', b'\x1b[?0u'),
    (b'\x1b[c', b'\x1b[?1;0c'),
)

STATE_RE = re.compile(rb'\x1b\]7501;state=([a-z-]+)')
READY_RE = re.compile(r'Ask Devin to build')
CONFIRM_RE = re.compile(r'✓ Capability set to (.+)')
UNKNOWN_RE = re.compile(r'Unknown capability')
SET_CONFIG_FAIL_RE = re.compile(r'Could not change the devin_version')
WORKING_TEXT_RE = re.compile(r'esc twice to interrupt')

DEFAULT_TIMEOUT = 1200
DEFAULT_QUIET_SECS = 30
STARTUP_TIMEOUT = 60
CONFIRM_TIMEOUT = 20
SETTLE_SECS = 3
WORKING_TIMEOUT = 90

EXIT_OK = 0
EXIT_USAGE = 2
EXIT_TIMEOUT = 3
EXIT_MODEL_FAILED = 4
EXIT_NO_TURN = 5


class UsageError(Exception):
    """Bad arguments or a model outside the accepted SWE-2.x set."""


class ModelFailed(Exception):
    """The capability could not be confirmed; sending a prompt would be unsafe."""


class NoTurn(Exception):
    """The prompt never produced a working turn."""


def strip_ansi(data: bytes) -> str:
    """Remove CSI, OSC/DCS (BEL- or ST-terminated), and single-ESC sequences."""
    text = data.decode('utf-8', 'replace')
    text = re.sub(r'\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)', '', text)
    text = re.sub(r'\x1bP[^\x1b]*\x1b\\', '', text)
    text = re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]', '', text)
    text = re.sub(r'\x1b[()][0-9A-B]', '', text)
    return text


def _escape_len(tail: bytes) -> int | None:
    """Length of the escape sequence at tail[0], or None if it is truncated."""
    if len(tail) < 2:
        return None
    kind = tail[1:2]
    if kind == b'[':  # CSI: param/intermediate bytes 0x20-0x3F, final 0x40-0x7E
        for i in range(2, len(tail)):
            c = tail[i]
            if 0x40 <= c <= 0x7E:
                return i + 1
            if not 0x20 <= c <= 0x3F:
                return i
        return None
    if kind == b']':  # OSC: ends at BEL or ST
        ends = [pos + size for pos, size in
                ((tail.find(b'\x07', 2), 1), (tail.find(b'\x1b\\', 2), 2))
                if pos != -1]
        return min(ends) if ends else None
    if kind == b'P':  # DCS: ends at ST
        st = tail.find(b'\x1b\\', 2)
        return st + 2 if st != -1 else None
    if kind in (b'(', b')'):  # charset select
        return 3 if len(tail) >= 3 else None
    return 2


def extract_states(raw: bytes) -> list[str]:
    return [m.group(1).decode() for m in STATE_RE.finditer(raw)]


def resolve_capability(requested: str) -> str:
    """Map a --model value to a full capability name from the SWE-2.x set."""
    if requested in SWE2_CAPABILITIES:
        return requested
    alias = MODEL_ALIASES.get(requested.strip().lower())
    if alias:
        return alias
    raise UsageError(
        f'model {requested!r} is not selectable here — only SWE-2.x picker '
        f'entries are accepted (paid preview tiers the v3 API cannot '
        f'create); pass a bare name '
        f'({", ".join(sorted(MODEL_ALIASES))}) or a full name like '
        f'{SWE2_CAPABILITIES[0]!r}; other modes go through '
        f'cloud_session.py create'
    )


def picker_base(capability: str) -> str:
    for base in PICKER_ORDER[4:]:
        if capability.startswith(base):
            return base
    raise UsageError(f'no picker entry known for {capability!r}')


def picker_down_count(capability: str) -> int:
    return PICKER_ORDER.index(picker_base(capability))


def confirmed_for(text: str, capability: str) -> bool:
    """True when a `✓ Capability set to X` line names the requested model."""
    match = CONFIRM_RE.search(text)
    if not match:
        return False
    base = picker_base(capability)
    return base in match.group(1)


def flatten_prompt(prompt: str) -> str:
    """Newlines would submit early; the TUI input is single-line."""
    return re.sub(r'\s*\n\s*', ' ', prompt).strip()


class TuiDriver:
    """Reads a pty, answers terminal queries, keeps a stripped transcript."""

    def __init__(self, fd: int):
        self.fd = fd
        self.raw = bytearray()
        self._scan = bytearray()  # consumed prefix checked for terminal queries
        self._pending = b''  # unstripped tail that may hold a partial escape
        self.text = ''
        self.states: list[str] = []

    def send(self, data: bytes) -> None:
        os.write(self.fd, data)

    def _answer_queries(self, chunk: bytes) -> None:
        self._scan += chunk
        replies = bytearray()
        while True:
            for query, reply in TERMINAL_QUERIES:
                i = self._scan.find(query)
                if i != -1:
                    del self._scan[i:i + len(query)]
                    replies += reply
                    break
            else:
                break
        if replies:
            self.send(bytes(replies))
        # Keep only a tail long enough to hold a split query; the rest is
        # ordinary output and never re-scanned.
        del self._scan[:-8]

    def _strip_incremental(self) -> None:
        # Hold back only a genuinely truncated trailing escape; a complete
        # escape followed by more text is safe to strip in full.
        buf = self._pending
        last_esc = buf.rfind(b'\x1b')
        if last_esc != -1 and _escape_len(buf[last_esc:]) is None:
            safe, self._pending = buf[:last_esc], buf[last_esc:]
        else:
            safe, self._pending = buf, b''
        self.text += strip_ansi(safe)

    def pump(self, timeout: float) -> bool:
        """Read available output for up to `timeout` seconds; True if any arrived."""
        got = False
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            ready, _, _ = select.select([self.fd], [], [], min(0.25, max(0, deadline - time.monotonic())))
            if not ready:
                continue
            try:
                chunk = os.read(self.fd, 65536)
            except OSError:
                return got
            if not chunk:
                return got
            got = True
            self.raw += chunk
            self._answer_queries(chunk)
            self.states.extend(extract_states(chunk))
            self._pending += chunk
            self._strip_incremental()
        return got

    def wait_text(self, pattern: re.Pattern, timeout: float) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if pattern.search(self.text):
                return True
            self.pump(min(0.5, deadline - time.monotonic()))
        return bool(pattern.search(self.text))


def spawn_repl(devin_bin: str) -> tuple[int, TuiDriver]:
    pid, fd = pty.fork()
    if pid == 0:
        os.execvp(devin_bin, [devin_bin, '--cloud'])
        os._exit(127)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack('HHHH', 40, 120, 0, 0))
    return pid, TuiDriver(fd)


def kill_repl(pid: int) -> None:
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
        try:
            os.kill(pid, sig)
        except ProcessLookupError:
            break
        for _ in range(4):
            try:
                done, _ = os.waitpid(pid, os.WNOHANG)
            except ChildProcessError:
                return
            if done:
                return
            time.sleep(0.5)
    try:
        os.waitpid(pid, 0)
    except ChildProcessError:
        pass


def capability_set_ok(tui: TuiDriver, capability: str) -> None:
    """Confirm landed AND the cloud RPC did not unwind it afterwards."""
    match = CONFIRM_RE.search(tui.text)
    if match is None or not confirmed_for(tui.text, capability):
        raise ModelFailed(
            f'no capability confirmation observed for {capability!r}; '
            'refusing to send the prompt'
        )
    if SET_CONFIG_FAIL_RE.search(tui.text[match.start():]):
        raise ModelFailed(
            'session/set_config_option failed after confirm — the model did not stick'
        )


def set_capability(tui: TuiDriver, capability: str) -> None:
    """Set the model via `/model <name>`; fall back to the arrow picker."""
    tui.send(f'/model {capability}'.encode())
    time.sleep(0.8)
    tui.send(b'\r')
    tui.wait_text(
        re.compile(r'Capability set to|Unknown capability|Could not change'),
        CONFIRM_TIMEOUT,
    )
    if UNKNOWN_RE.search(tui.text):
        _set_via_picker(tui, capability)
        return
    capability_set_ok(tui, capability)


def _set_via_picker(tui: TuiDriver, capability: str) -> None:
    base = picker_base(capability)
    tui.send(b'/model')
    time.sleep(0.5)
    tui.send(b'\r')
    if not tui.wait_text(re.compile(r'Type to search'), 10):
        raise ModelFailed('/model picker did not open; refusing to send the prompt')
    cursor_re = re.compile(r'❭\s*' + re.escape(base))
    for _ in range(len(PICKER_ORDER) + 2):
        if cursor_re.search(tui.text):
            break
        tui.send(b'\x1b[B')
        tui.pump(1.0)
    if not cursor_re.search(tui.text):
        raise ModelFailed(f'picker cursor never reached {base!r}; refusing to send the prompt')
    tui.send(b'\r')
    tui.wait_text(
        re.compile(r'Capability set to|Could not change'),
        CONFIRM_TIMEOUT,
    )
    capability_set_ok(tui, capability)


def check_settled(tui: TuiDriver, capability: str) -> None:
    """The cloud RPC can still fail after the ✓; give it a settle window."""
    tui.pump(SETTLE_SECS)
    capability_set_ok(tui, capability)


def _idle_after_working(states: list[str]) -> bool:
    """True when a `state=idle` OSC arrives after a `state=working` one."""
    try:
        first_working = states.index('working')
    except ValueError:
        return False
    return 'idle' in states[first_working + 1:]


def run_turn(tui: TuiDriver, prompt: str, timeout: float, quiet_secs: float,
             out, raw_file: Path | None) -> str:
    """Send the prompt and stream output until idle-after-working or quiet."""
    tui.send(flatten_prompt(prompt).encode())
    time.sleep(0.5)
    tui.send(b'\r')
    prompt_sent_at = time.monotonic()
    deadline = prompt_sent_at + timeout
    last_output = prompt_sent_at
    saw_working = False
    saw_idle_after = False
    emitted = 0
    raw_emitted = 0
    while time.monotonic() < deadline:
        got = tui.pump(1.0)
        if got:
            last_output = time.monotonic()
        if raw_file is not None and len(tui.raw) > raw_emitted:
            with raw_file.open('ab') as fh:
                fh.write(bytes(tui.raw[raw_emitted:]))
            raw_emitted = len(tui.raw)
        new = tui.text[emitted:]
        if new:
            out.write(new)
            out.flush()
            emitted = len(tui.text)
        if 'working' in tui.states or WORKING_TEXT_RE.search(tui.text):
            saw_working = True
        if _idle_after_working(tui.states):
            saw_idle_after = True
            break
        if saw_working and time.monotonic() - last_output >= quiet_secs:
            break
        if not saw_working and time.monotonic() - prompt_sent_at >= WORKING_TIMEOUT:
            raise NoTurn('prompt produced no working turn within '
                         f'{WORKING_TIMEOUT}s — no session was started')
    else:
        raise TimeoutError(f'no completion signal within {timeout}s')
    out.write(tui.text[emitted:])
    out.flush()
    return 'idle-after-working' if saw_idle_after else f'quiet-{quiet_secs}s'


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--devin-bin', default='devin', help=argparse.SUPPRESS)
    sub = parser.add_subparsers(dest='command', required=True)
    run_p = sub.add_parser('run')
    prompt = run_p.add_mutually_exclusive_group()
    prompt.add_argument('--prompt')
    prompt.add_argument('--prompt-file')
    run_p.add_argument('--model', required=True,
                     help="SWE-2.x picker capability — required, no default: "
                          "the user must choose the model. Bare name "
                          "('SWE-2 Flash', 'SWE-2.1') or a full name like "
                          "'SWE-2 Flash Medium (Preview)'. Every session this "
                          'creates is PAID — it draws real plan quota '
                          '(free sessions are human-started only, by server '
                          'enforcement); the invoking agent must have explicit '
                          'user approval — this script cannot check that')
    run_p.add_argument('--timeout', type=float, default=DEFAULT_TIMEOUT,
                       help='overall cap in seconds for the turn to complete')
    run_p.add_argument('--quiet-secs', type=float, default=DEFAULT_QUIET_SECS,
                       help='fallback completion: this many seconds without output')
    run_p.add_argument('--dry-run', action='store_true',
                       help='verify model selection, then exit without sending a prompt')
    run_p.add_argument('--raw-file', type=Path,
                       help='also write the raw (unstripped) pty stream here')
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    prompt_text = None
    if args.prompt is not None:
        prompt_text = args.prompt
    elif args.prompt_file is not None:
        try:
            prompt_text = Path(args.prompt_file).read_text()
        except OSError as exc:
            print(f'error: prompt file unreadable: {exc}', file=sys.stderr)
            return EXIT_USAGE
    if not args.dry_run:
        if not prompt_text or not prompt_text.strip():
            print('error: run needs --prompt/--prompt-file (or --dry-run)', file=sys.stderr)
            return EXIT_USAGE
        if prompt_text.lstrip().startswith('/'):
            print('error: prompt starts with / — the REPL would run it as a command',
                  file=sys.stderr)
            return EXIT_USAGE
    try:
        capability = resolve_capability(args.model)
    except UsageError as exc:
        print(f'error: {exc}', file=sys.stderr)
        return EXIT_USAGE

    pid, tui = spawn_repl(args.devin_bin)
    try:
        if not tui.wait_text(READY_RE, STARTUP_TIMEOUT):
            print('error: REPL prompt never appeared', file=sys.stderr)
            return EXIT_NO_TURN
        set_capability(tui, capability)
        check_settled(tui, capability)
        if args.dry_run:
            print(f'dry-run: capability confirmed — {capability}')
            return EXIT_OK
        reason = run_turn(tui, prompt_text, args.timeout, args.quiet_secs,
                          sys.stdout, args.raw_file)
        print(f'--- cloud_pty_session: done ({reason}); verify with '
              f'cloud_session.py list ---', file=sys.stderr)
        return EXIT_OK
    except ModelFailed as exc:
        print(f'error: {exc}', file=sys.stderr)
        return EXIT_MODEL_FAILED
    except NoTurn as exc:
        print(f'error: {exc}', file=sys.stderr)
        return EXIT_NO_TURN
    except TimeoutError as exc:
        print(f'error: {exc}', file=sys.stderr)
        return EXIT_TIMEOUT
    finally:
        kill_repl(pid)


if __name__ == '__main__':
    sys.exit(main())
