#!/usr/bin/env python3
"""Choose the pstack execution lane from a probed capability matrix."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

CLOUD_ONLY = {
    'vm-isolation',
    'cross-platform',
    'cloud-agent-modes',
    'durable',
    'automations',
    'review',
    'live-pr-takeover',
    'cloud-history',
}
LOCAL_ONLY = {'same-machine', 'local-ui', 'local-history'}
KNOWN_REQUIREMENTS = CLOUD_ONLY | LOCAL_ONLY | {
    'parallel-fanout',
    'write-files',
    'low-cost',
    'inspect-events',
    'local-history',
    'interactive-pr',
}


def load_json(path: str) -> dict:
    return json.loads(Path(path).read_text())


def capability_view(payload: dict) -> dict:
    caps = payload.get('capabilities', payload)
    return {
        'surface': caps.get('surface', payload.get('surface', 'unknown')),
        'devin_mcp': caps.get('control_plane', {}).get('devin_mcp', 'unknown'),
        'subagents': caps.get('local_execution', {}).get('subagents', 'unknown'),
        'write_permissions': caps.get('local_execution', {}).get('write_permissions', 'unknown'),
    }


def choose_lane(caps: dict, requirements: set[str]) -> dict:
    unknown = sorted(requirements - KNOWN_REQUIREMENTS)
    if unknown:
        return {'lane': 'blocked', 'reasons': ['unknown requirements: ' + ', '.join(unknown)], 'missing': ['known-requirement']}

    surface = caps.get('surface', 'unknown')
    mcp = caps.get('devin_mcp', 'unknown')
    subagents = caps.get('subagents', 'unknown')
    cloud_need = sorted(requirements & CLOUD_ONLY)
    local_need = sorted(requirements & LOCAL_ONLY)

    if cloud_need and local_need:
        return {
            'lane': 'blocked',
            'reasons': [
                'no single execution lane satisfies both cloud-only requirements (' + ', '.join(cloud_need) +
                ') and local-machine requirements (' + ', '.join(local_need) + ')'
            ],
            'missing': ['decompose the work into separate cloud and local units'],
        }

    if surface == 'cloud':
        if local_need:
            return {
                'lane': 'blocked',
                'reasons': ['a cloud session cannot directly satisfy local-machine requirements: ' + ', '.join(local_need)],
                'missing': ['local-hands-or-local-session'],
            }
        return {'lane': 'cloud-native', 'reasons': ['the session is already running in Devin Cloud'], 'missing': []}

    if cloud_need:
        if mcp == 'connected':
            return {
                'lane': 'cloud-via-mcp',
                'reasons': ['requirements need cloud capabilities: ' + ', '.join(cloud_need)],
                'missing': [],
            }
        return {
            'lane': 'blocked',
            'reasons': ['requirements need cloud capabilities: ' + ', '.join(cloud_need)],
            'missing': ['connected devin-cloud MCP server'],
        }

    if subagents == 'enabled':
        reasons = ['local subagents are enabled']
        if local_need:
            reasons.append('requirements are local-machine work: ' + ', '.join(local_need))
        elif 'low-cost' in requirements:
            reasons.append('local execution avoids cloud session cost for same-machine work')
        else:
            reasons.append('no cloud-only requirement was declared')
        return {'lane': 'local-subagent', 'reasons': reasons, 'missing': []}

    if mcp == 'connected' and not local_need:
        return {
            'lane': 'cloud-via-mcp',
            'reasons': ['local subagents are unavailable, but the cloud control plane is connected'],
            'missing': [],
        }

    missing = []
    if subagents != 'enabled':
        missing.append('enabled local subagents')
    if mcp != 'connected':
        missing.append('connected devin-cloud MCP server')
    return {
        'lane': 'blocked',
        'reasons': ['no execution lane can satisfy the request'],
        'missing': missing,
    }


def parse_requirements(values: list[str]) -> set[str]:
    result = set()
    for value in values:
        for item in value.split(','):
            item = item.strip()
            if item:
                result.add(item)
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--capabilities', required=True, help='JSON produced by probe_devin_local.py or a fixture with the same shape')
    parser.add_argument('--require', action='append', default=[], help='required capability, comma-separated or repeated')
    args = parser.parse_args()
    payload = load_json(args.capabilities)
    result = choose_lane(capability_view(payload), parse_requirements(args.require))
    result['requirements'] = sorted(parse_requirements(args.require))
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result['lane'] != 'blocked' else 2


if __name__ == '__main__':
    sys.exit(main())
