#!/usr/bin/env python3
"""Probe the official Devin MCP endpoint without storing or printing secrets."""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

SCHEMA_VERSION = 1
DEFAULT_ENDPOINT = 'https://mcp.devin.ai/mcp'


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z')


def request(method: str, url: str, body: dict | None = None, headers: dict | None = None, timeout: int = 10) -> dict:
    data = None
    req_headers = {'User-Agent': 'devin-pstack-probe/1'}
    if headers:
        req_headers.update(headers)
    if body is not None:
        data = json.dumps(body).encode()
        req_headers.setdefault('Content-Type', 'application/json')
        req_headers.setdefault('Accept', 'application/json, text/event-stream')
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            text = res.read(4096).decode('utf-8', 'replace')
            return {'ok': True, 'status': res.status, 'headers': dict(res.headers), 'body_prefix': text[:1000]}
    except urllib.error.HTTPError as exc:
        text = exc.read(4096).decode('utf-8', 'replace')
        return {'ok': False, 'status': exc.code, 'headers': dict(exc.headers), 'body_prefix': text[:1000], 'error': str(exc)}
    except Exception as exc:
        return {'ok': False, 'status': None, 'headers': {}, 'body_prefix': '', 'error': str(exc)}


def safe_headers(headers: dict) -> dict:
    keep = {}
    for key, value in headers.items():
        lower = key.lower()
        if lower in {'www-authenticate', 'content-type', 'mcp-protocol-version', 'x-request-id'}:
            keep[key] = value
    return keep


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--endpoint', default=DEFAULT_ENDPOINT)
    parser.add_argument('--output')
    parser.add_argument('--bearer-env', help='environment variable containing a token; value is never printed')
    parser.add_argument('--org-env', help='environment variable containing X-Org-Id; value is never printed')
    args = parser.parse_args()

    parsed = urlparse(args.endpoint)
    origin = f'{parsed.scheme}://{parsed.netloc}'
    auth_headers = {}
    auth_state = 'unauthenticated'
    if args.bearer_env:
        token = os.environ.get(args.bearer_env)
        if token:
            auth_headers['Authorization'] = 'Bearer ' + token
            auth_state = f'bearer-from-env:{args.bearer_env}'
        else:
            auth_state = f'bearer-env-missing:{args.bearer_env}'
    if args.org_env:
        org = os.environ.get(args.org_env)
        if org:
            auth_headers['X-Org-Id'] = org

    initialize = {
        'jsonrpc': '2.0',
        'id': 1,
        'method': 'initialize',
        'params': {
            'protocolVersion': '2025-03-26',
            'capabilities': {},
            'clientInfo': {'name': 'devin-pstack-probe', 'version': '1.0.0'},
        },
    }
    init = request('POST', args.endpoint, initialize, auth_headers)
    oauth_server = request('GET', origin + '/.well-known/oauth-authorization-server')
    protected_resource = request('GET', origin + '/.well-known/oauth-protected-resource')

    authorization_servers = []
    protected_resource_metadata = {}
    try:
        protected_resource_metadata = json.loads(protected_resource['body_prefix'])
        if isinstance(protected_resource_metadata, dict):
            authorization_servers = [x for x in protected_resource_metadata.get('authorization_servers', []) if isinstance(x, str)]
    except json.JSONDecodeError:
        pass

    discovered_auth_servers = []
    for server in authorization_servers:
        server = server.rstrip('/')
        probe = request('GET', server + '/.well-known/oauth-authorization-server')
        metadata = {}
        try:
            metadata = json.loads(probe['body_prefix'])
        except json.JSONDecodeError:
            pass
        discovered_auth_servers.append({
            'issuer': server,
            'status': probe['status'],
            'authorization_endpoint': metadata.get('authorization_endpoint'),
            'token_endpoint': metadata.get('token_endpoint'),
            'code_challenge_methods_supported': metadata.get('code_challenge_methods_supported'),
            'grant_types_supported': metadata.get('grant_types_supported'),
        })

    init_headers = safe_headers(init['headers'])
    www_auth = init_headers.get('WWW-Authenticate') or init_headers.get('www-authenticate')
    if init['status'] in (401, 403):
        auth_result = 'authentication-required'
    elif init['status'] and 200 <= init['status'] < 300:
        auth_result = 'initialize-accepted'
    elif init['status'] is None:
        auth_result = 'network-error'
    else:
        auth_result = 'unexpected-status'

    report = {
        'schema_version': SCHEMA_VERSION,
        'generated_at': utc_now(),
        'endpoint': args.endpoint,
        'credential_source': auth_state,
        'secrets_printed': False,
        'initialize': {
            'status': init['status'],
            'result': auth_result,
            'headers': init_headers,
            'oauth_challenge_present': bool(www_auth),
            'body_prefix': init['body_prefix'][:500],
        },
        'oauth_discovery': {
            'authorization_server_status': oauth_server['status'],
            'protected_resource_status': protected_resource['status'],
            'authorization_server_reachable': bool(oauth_server['status']),
            'protected_resource_reachable': bool(protected_resource['status']),
            'protected_resource_metadata': {
                'resource': protected_resource_metadata.get('resource'),
                'authorization_servers': authorization_servers,
                'scopes_supported': protected_resource_metadata.get('scopes_supported'),
                'bearer_methods_supported': protected_resource_metadata.get('bearer_methods_supported'),
            },
            'discovered_authorization_servers': discovered_auth_servers,
        },
        'desktop_oauth_support': 'untested-requires-live-desktop-connect-flow',
        'cli_resume_bridge': 'untested-requires-authenticated-cli',
    }
    text = json.dumps(report, indent=2, sort_keys=True) + '\n'
    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text)
    sys.stdout.write(text)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
