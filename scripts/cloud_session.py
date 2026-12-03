#!/usr/bin/env python3
"""Thin control-plane client for the Devin v3 sessions API.

`devin --cloud -p --model X` silently ignores --model: sessions created that
way read back devin_mode 'fusion'. The real lever is this API, which takes an
explicit devin_mode in the create body. Cloud sessions run server-side, so a
session created here keeps running after the local CLI relay exits.
"""
from __future__ import annotations

import argparse
import http.client
import json
import re
import socket
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_API_BASE = 'https://api.devin.ai'
CREDENTIALS = Path.home() / '.local/share/devin/credentials.toml'
CONFIG = Path.home() / '.config/devin/config.json'
# Every devin_mode the v3 API accepts is paid — including lite, the cheapest —
# and draws real plan quota on self-serve accounts (Pro daily+weekly, Max
# weekly). acus_consumed is the enterprise meter; it reads 0.0 on self-serve
# plans regardless of spend, so it is not a cost signal there. The genuinely
# free mode (the interactive picker's SWE-2.x entries) is not selectable
# through this API. Quota burn is the failure mode, so create has no default
# mode and a hard gate: it refuses to run without an explicit --mode the user
# chose and --confirm-paid attesting the user approved the spend.
SESSION_FIELDS = (
    'session_id', 'title', 'url', 'devin_mode', 'selected_devin_mode', 'status',
    'status_detail', 'acus_consumed', 'created_at', 'updated_at',
    'parent_session_id', 'child_session_ids', 'pull_requests',
)
# Observed v3 status enum is coarse (2026-12): `running` while the agent can
# still write — with `status_detail` refining it ('working') — and `suspended`
# once it idles or exits, with 'inactivity' as the detail. Drain polls while
# the session is provably active; any other status drains immediately and is
# reported verbatim, so a terminal value this build predates never hangs it.
ACTIVE_STATUSES = frozenset({'running', 'pending', 'queued', 'provisioning', 'resuming'})
ACTIVE_STATUS_DETAILS = frozenset({'working'})
# Free sessions are the exception: a finished worker parks in 'running' +
# status_detail 'waiting_for_user' indefinitely instead of exiting — it is
# done, but still reads as active. Drain treats waiting_for_user as settled
# once a devin-source message exists in the transcript.
WAITING_FOR_USER = 'waiting_for_user'
# The only zero-quota mode, and the only sessions a human can start. `send`
# gates on it: injecting a message spends no quota itself, but it wakes the
# target into working, so any other selected_devin_mode — paid — requires
# --confirm-paid before the POST goes out.
FREE_MODE = 'free-for-teams'


class ConfigError(Exception):
    """Local credentials or config needed for the v3 API are absent."""


class ApiError(Exception):
    """The v3 API was unreachable or returned a non-2xx response."""


class ApprovalRequired(Exception):
    """The command would wake a paid session without --confirm-paid."""


def load_credentials(path: Path) -> dict[str, str]:
    try:
        text = path.read_text()
    except OSError as exc:
        raise ConfigError(f'credentials file unreadable: {path} ({exc})')
    values = {}
    for line in text.splitlines():
        match = re.match(r'\s*([A-Za-z_.]+)\s*=\s*"(.*)"\s*$', line)
        if match:
            values[match.group(1)] = match.group(2)
    if not values.get('windsurf_api_key'):
        raise ConfigError(f'api token missing: {path} has no windsurf_api_key line')
    return values


def load_org_id(path: Path) -> str:
    try:
        data = json.loads(path.read_text())
    except OSError as exc:
        raise ConfigError(f'config file unreadable: {path} ({exc})')
    except json.JSONDecodeError as exc:
        raise ConfigError(f'config file is not JSON: {path} ({exc})')
    org = (data.get('devin') or {}).get('org_id')
    if not org:
        raise ConfigError(f'org id missing: {path} has no devin.org_id')
    return str(org)


def resolve_auth(credentials_path: Path = CREDENTIALS, config_path: Path = CONFIG) -> dict[str, str]:
    creds = load_credentials(credentials_path)
    return {
        'token': creds['windsurf_api_key'],
        'base_url': creds.get('devin_api_url') or DEFAULT_API_BASE,
        'org_id': load_org_id(config_path),
    }


def api_request(auth: dict[str, str], method: str, resource: str, body: dict | None = None) -> Any:
    url = auth['base_url'].rstrip('/') + resource
    payload = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=payload, method=method)
    request.add_header('Authorization', 'Bearer ' + auth['token'])
    request.add_header('Accept', 'application/json')
    if payload is not None:
        request.add_header('Content-Type', 'application/json')
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors='replace')[:500].replace(auth['token'], '[redacted]')
        raise ApiError(f'{method} {resource} failed: HTTP {exc.code} {detail}'.rstrip())
    except urllib.error.URLError as exc:
        raise ApiError(f'{method} {resource} failed: {exc.reason}')


def session_summary(data: dict) -> dict:
    return {key: data[key] for key in SESSION_FIELDS if key in data}


def message_summary(item: dict, max_chars: int) -> dict:
    text = item.get('message')
    if not isinstance(text, str):
        text = json.dumps(text, sort_keys=True)
    return {
        'event_id': item.get('event_id'),
        'created_at': item.get('created_at'),
        'source': item.get('source'),
        'message': text[:max_chars],
        'truncated': len(text) > max_chars,
    }


def create(auth: dict[str, str], args: argparse.Namespace) -> dict:
    prompt = args.prompt if args.prompt is not None else Path(args.prompt_file).read_text()
    if not prompt.strip():
        raise ConfigError('prompt is empty')
    body = {'prompt': prompt, 'devin_mode': args.mode}
    if args.title:
        body['title'] = args.title
    data = api_request(auth, 'POST', f"/v3/organizations/{auth['org_id']}/sessions", body)
    result = session_summary(data)
    result.setdefault('devin_mode', args.mode)
    return result


def status(auth: dict[str, str], args: argparse.Namespace) -> dict:
    data = api_request(auth, 'GET', f"/v3/organizations/{auth['org_id']}/sessions/{args.session_id}")
    return session_summary(data)


def page_items(data: Any, resource: str) -> list:
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and isinstance(data.get('items'), list):
        return data['items']
    keys = sorted(data) if isinstance(data, dict) else type(data).__name__
    raise ApiError(f'unexpected response shape for {resource}: keys={keys}')


def paged_items(auth: dict[str, str], resource: str, limit: int,
                tail: bool = False) -> tuple[list, bool, Any]:
    # The v3 pagination contract is `first` (page size, max 200) + `after`
    # (end_cursor of the previous page). `limit` is not a real parameter and
    # the server silently ignores it, so it must never be sent. Pages come
    # oldest-first, so the newest messages only exist on the final page:
    # tail mode walks the cursor to the end and keeps the last `limit`
    # items, while the default head mode stops as soon as `limit` is filled.
    if limit <= 0:
        # An empty page needs no API data; without a response there is no
        # evidence of another page, matching head mode's zero-call result.
        return [], False, None
    items: list = []
    after: str | None = None
    more = False
    total = None
    while tail or len(items) < limit:
        query = f'?first={min(limit - len(items), 200) if not tail else 200}'
        if after is not None:
            query += '&after=' + urllib.parse.quote(after, safe='')
        data = api_request(auth, 'GET', resource + query)
        items.extend(page_items(data, resource))
        previous = after
        if isinstance(data, dict):
            more = bool(data.get('has_next_page'))
            total = data.get('total', total)
            after = data.get('end_cursor')
        else:
            more = False
            after = None
        # A stuck cursor would page forever; bail out and report what we have.
        if not more or not after or after == previous:
            break
    if len(items) > limit:
        # `more` keeps one meaning in both modes: messages exist beyond the
        # printed page — newer ones in head mode, older ones in tail mode.
        items = items[-limit:] if tail else items[:limit]
        more = True
    return items, more, total


def messages(auth: dict[str, str], args: argparse.Namespace) -> dict:
    resource = f"/v3/organizations/{auth['org_id']}/sessions/{args.session_id}/messages"
    items, more, _ = paged_items(auth, resource, args.limit, tail=args.tail)
    return {
        'session_id': args.session_id,
        'has_next_page': more,
        'messages': [message_summary(item, args.max_chars) for item in items],
    }


def send(auth: dict[str, str], args: argparse.Namespace) -> dict:
    """Inject a user-source message into an existing session. Sending creates
    nothing and consumes no quota itself, but it wakes the target into
    working — so the paid gate rides on the session's selected_devin_mode,
    fetched with one GET before the POST."""
    if args.text is not None and args.file is not None:
        raise ConfigError('pass <text> or --file, not both')
    if args.text is not None:
        text = args.text
    elif args.file is not None:
        text = Path(args.file).read_text(encoding='utf-8')
    else:
        raise ConfigError('message text required: pass <text> or --file')
    if not text.strip():
        raise ConfigError('message is empty')
    resource = f"/v3/organizations/{auth['org_id']}/sessions/{args.session_id}"
    session = api_request(auth, 'GET', resource)
    mode = session.get('selected_devin_mode') or 'unknown'
    if mode != FREE_MODE and not args.confirm_paid:
        raise ApprovalRequired(
            f"session {args.session_id} has selected_devin_mode '{mode}'; a "
            f"message wakes it into working and a paid session draws real "
            f"plan quota. Confirm the user approved, then re-run with "
            f"--confirm-paid.")
    data = api_request(auth, 'POST', resource + '/messages', {'message': text})
    return {
        'session_id': args.session_id,
        'status': data.get('status'),
        'injected_chars': len(text),
    }


def list_sessions(auth: dict[str, str], args: argparse.Namespace) -> dict:
    items, _, total = paged_items(auth, f"/v3/organizations/{auth['org_id']}/sessions", args.limit)
    return {
        'total': total,
        'sessions': [session_summary(item) for item in items],
    }


def message_text(item: dict) -> str:
    text = item.get('message')
    if isinstance(text, str):
        return text
    if text is None:
        return ''
    return json.dumps(text, sort_keys=True, ensure_ascii=False)


def discover(auth: dict[str, str], args: argparse.Namespace) -> list:
    if not args.nonce.strip():
        raise ConfigError('nonce is empty')
    sessions, _, _ = paged_items(auth, f"/v3/organizations/{auth['org_id']}/sessions", args.scan)
    matches = []
    for session in sessions:
        session_id = session.get('session_id')
        if not session_id:
            continue
        resource = f"/v3/organizations/{auth['org_id']}/sessions/{session_id}/messages"
        items, _, _ = paged_items(auth, resource, 20)
        first_user = next((item for item in items if item.get('source') == 'user'), None)
        if first_user is None or args.nonce not in message_text(first_user):
            continue
        match = {'session_id': session_id, 'matched': True}
        for key in ('title', 'status', 'created_at'):
            if key in session:
                match[key] = session[key]
        matches.append(match)
    return matches


def session_active(summary: dict) -> bool:
    """True while the session can still write to its transcript."""
    if str(summary.get('status_detail')) in ACTIVE_STATUS_DETAILS:
        return True
    return str(summary.get('status')) in ACTIVE_STATUSES


def session_waiting_for_user(summary: dict) -> bool:
    """True when the session is parked on user input. The live API reports
    this as status_detail 'waiting_for_user' under status 'running'; the
    status field is checked too so the signal resolves wherever it lands."""
    return WAITING_FOR_USER in (str(summary.get('status')),
                                str(summary.get('status_detail')))


def final_assistant_messages(items: list) -> list:
    """The session's last assistant output: the contiguous run of
    devin-sourced events containing the final one. The result contract for
    a worker is that run; empty when nothing assistant-side exists."""
    last = next((i for i in range(len(items) - 1, -1, -1)
                 if items[i].get('source') == 'devin'), -1)
    if last == -1:
        return []
    first = last
    while first > 0 and items[first - 1].get('source') == 'devin':
        first -= 1
    return items[first:last + 1]


class TranscriptCheckpoint:
    """Incrementally refreshed transcript cache. The v3 API pages only
    oldest-first, so the first catch-up can cost history; after that each
    refresh pays only for pages after the checkpoint cursor."""

    def __init__(self, max_items: int):
        self.max_items = max_items
        self.items: list = []
        self.seen_keys = set()
        self.scanned_count = 0
        self.after: str | None = None
        self.has_devin = False
        self.incomplete = False
        self.assistant_tail: list = []
        self.previous_source = None

    def key(self, item: dict) -> str:
        event_id = item.get('event_id')
        if event_id is not None:
            return 'event:' + str(event_id)
        return 'json:' + json.dumps(item, sort_keys=True)

    def refresh(self, auth: dict[str, str], resource: str) -> None:
        if self.max_items <= 0:
            return
        after = self.after
        while True:
            query = '?first=200'
            if after is not None:
                query += '&after=' + urllib.parse.quote(after, safe='')
            data = api_request(auth, 'GET', resource + query)
            for item in page_items(data, resource):
                key = self.key(item)
                if key in self.seen_keys:
                    continue
                self.seen_keys.add(key)
                self.scanned_count += 1
                self.items.append(item)
                source = item.get('source')
                if source == 'devin':
                    self.has_devin = True
                    if self.previous_source == 'devin':
                        self.assistant_tail.append(item)
                    else:
                        self.assistant_tail = [item]
                    if len(self.assistant_tail) > self.max_items:
                        self.assistant_tail = self.assistant_tail[-self.max_items:]
                self.previous_source = source
            if self.max_items <= 0:
                self.items = []
            elif len(self.items) > self.max_items:
                self.items = self.items[-self.max_items:]
            previous = after
            more = bool(data.get('has_next_page')) if isinstance(data, dict) else False
            end_cursor = data.get('end_cursor') if isinstance(data, dict) else None
            if end_cursor:
                after = end_cursor
                self.after = end_cursor
            if not more or not end_cursor or end_cursor == previous:
                self.incomplete = self.incomplete or more
                break

    def truncated(self) -> bool:
        if self.max_items <= 0:
            return False
        return self.incomplete or self.scanned_count > len(self.items)


# Drain polls for the whole --timeout window, so a transport drop that
# would kill a one-shot caller must not kill it — the harvest loop died
# twice in production to `ssl.SSLError: UNEXPECTED_EOF_WHILE_READING`
# escaping api_request as a raw exception while the cloud session itself
# was unaffected. A transient failure counts, sleeps the normal interval,
# and retries; a consecutive streak this long means the network is really
# down and the drain gives up. HTTP-level failures still arrive as
# ApiError and fail fast.
TRANSIENT_POLL_ERRORS = (
    ssl.SSLError, socket.timeout, http.client.RemoteDisconnected,
    urllib.error.URLError,
)
MAX_CONSECUTIVE_TRANSIENT_FAILURES = 10


def transient_network_error(exc: BaseException) -> bool:
    """Whether a failed drain poll is worth retrying: transport drops
    (TLS EOF, timeout, reset, disconnect) are, HTTP-level failures are
    not. URLError carries the underlying cause in `reason`, so it counts
    only when that reason is itself a socket-level error."""
    if isinstance(exc, urllib.error.HTTPError):
        return False
    if isinstance(exc, urllib.error.URLError):
        return isinstance(exc.reason, OSError)
    return True


def drain(auth: dict[str, str], args: argparse.Namespace) -> dict:
    """Poll a session until it settles or --timeout, then read back the
    final assistant message(s). This is the missing lever for sessions the
    API did not create — the read endpoints work on sessions of any origin,
    including human-started free-mode workers."""
    resource = f"/v3/organizations/{auth['org_id']}/sessions/{args.session_id}"
    deadline = time.monotonic() + args.timeout
    polls = 0
    transient_failures = 0
    consecutive_transient = 0
    timed_out = True
    summary: dict = {}
    transcript = TranscriptCheckpoint(args.max_messages)
    while True:
        try:
            summary = session_summary(api_request(auth, 'GET', resource))
            probe = False
            if session_waiting_for_user(summary):
                transcript.refresh(auth, resource + '/messages')
                probe = transcript.has_devin
        except TRANSIENT_POLL_ERRORS as exc:
            if not transient_network_error(exc):
                raise
            transient_failures += 1
            consecutive_transient += 1
            if consecutive_transient >= MAX_CONSECUTIVE_TRANSIENT_FAILURES:
                raise ApiError(
                    f"drain: {consecutive_transient} consecutive transient "
                    f"network failures polling session {args.session_id}; "
                    f"last error: {exc}")
        else:
            consecutive_transient = 0
            polls += 1
            if session_waiting_for_user(summary):
                # A parked worker writes nothing more until the user
                # replies, so once it has spoken the transcript is final.
                # Before the first devin message it may just be starting —
                # keep polling and let the timeout stay the fallback.
                if probe:
                    timed_out = False
                    break
            elif not session_active(summary):
                timed_out = False
                break
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        time.sleep(min(args.interval, remaining))
    transcript.refresh(auth, resource + '/messages')
    result = {
        'session_id': args.session_id,
        'status': summary.get('status'),
        'status_detail': summary.get('status_detail'),
        'timed_out': timed_out,
        'polls': polls,
        'transcript_truncated': transcript.truncated(),
        'final_messages': [message_summary(item, args.max_chars)
                           for item in transcript.assistant_tail],
    }
    if transient_failures:
        result['transient_failures'] = transient_failures
    return result


def emit(data: Any) -> None:
    print(json.dumps(data, indent=2, sort_keys=True))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--credentials', default=str(CREDENTIALS), help=argparse.SUPPRESS)
    parser.add_argument('--config', default=str(CONFIG), help=argparse.SUPPRESS)
    sub = parser.add_subparsers(dest='command', required=True)

    create_p = sub.add_parser(
        'create',
        help='create a PAID cloud session — every API-selectable mode draws '
             'real plan quota; free-mode sessions are not creatable via this API')
    prompt = create_p.add_mutually_exclusive_group(required=True)
    prompt.add_argument('--prompt')
    prompt.add_argument('--prompt-file')
    create_p.add_argument('--mode', required=True,
                         help='devin_mode for the session — required, no default. '
                              'The user must choose it explicitly: every mode '
                              "draws the plan's weekly/daily quota")
    create_p.add_argument('--confirm-paid', action='store_true',
                         help='required in practice: attests the user explicitly '
                              'approved spending plan quota on this session. '
                              'create refuses to run without it')
    create_p.add_argument('--title')

    status_p = sub.add_parser('status')
    status_p.add_argument('session_id')

    messages_p = sub.add_parser('messages')
    messages_p.add_argument('session_id')
    messages_p.add_argument('--limit', type=int, default=20)
    messages_p.add_argument('--max-chars', type=int, default=300)
    messages_p.add_argument('--tail', action='store_true',
                            help='print the NEWEST messages instead of the '
                                 'oldest-first head page; walks the cursor to '
                                 'the end of the transcript and keeps the '
                                 'final --limit items')

    list_p = sub.add_parser('list')
    list_p.add_argument('--limit', type=int, default=10)

    discover_p = sub.add_parser(
        'discover',
        help='find recent sessions whose first user message contains a nonce')
    discover_p.add_argument('nonce')
    discover_p.add_argument('--scan', type=int, default=20,
                            help='number of recent sessions to inspect')

    drain_p = sub.add_parser(
        'drain',
        help='poll a session until it settles or --timeout, then print its '
             'final assistant message(s) — the result contract for workers '
             'the API did not create (e.g. human-started free sessions)')
    drain_p.add_argument('session_id')
    drain_p.add_argument('--timeout', type=float, default=600,
                         help='seconds to wait for the session to settle; '
                              '0 polls once and reads whatever exists')
    drain_p.add_argument('--interval', type=float, default=10,
                         help='seconds between status polls')
    drain_p.add_argument('--max-messages', type=int, default=1000,
                         help='transcript page cap while walking to the tail')
    drain_p.add_argument('--max-chars', type=int, default=4000,
                         help='per-message character cap in the result')

    send_p = sub.add_parser(
        'send',
        help='inject a user message into an existing session — the feed '
             'lever for human-started free sessions. Waking a session whose '
             'selected_devin_mode is not free-for-teams spends paid quota '
             'and requires --confirm-paid')
    send_p.add_argument('session_id')
    send_p.add_argument('text', nargs='?',
                        help='message text to inject; or use --file')
    send_p.add_argument('--file',
                        help='UTF-8 file to read the message from')
    send_p.add_argument('--confirm-paid', action='store_true',
                        help='attests the user approved waking a paid '
                             'session; required unless the target reads '
                             'free-for-teams')
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    # Hard cost gate, checked before credentials so it fires even offline:
    # the API can only create paid sessions, so the caller must attest the
    # user approved the spend and chose the mode.
    if args.command == 'create' and not args.confirm_paid:
        emit({'error': f"cloud sessions consume real plan quota. Confirm the "
                       f"user has explicitly approved mode '{args.mode}', then "
                       f"re-run with --confirm-paid."})
        return 2
    handlers = {'create': create, 'status': status, 'messages': messages,
                'list': list_sessions, 'discover': discover,
                'drain': drain, 'send': send}
    try:
        auth = resolve_auth(Path(args.credentials), Path(args.config))
        emit(handlers[args.command](auth, args))
        return 0
    except (ConfigError, ApiError, ApprovalRequired, OSError) as exc:
        emit({'error': str(exc)})
        return 2


if __name__ == '__main__':
    sys.exit(main())
