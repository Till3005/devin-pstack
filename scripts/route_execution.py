#!/usr/bin/env python3
"""Choose the pstack execution lane: cloud-native, local-full, or blocked."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Requirements that only a cloud session itself can satisfy. In a local session
# these are blocked: not for lack of cloud access, but because they name cloud
# resources or physical impossibilities.
CLOUD_RESOURCE_ONLY = {'cloud-history', 'cloud-agent-modes'}
PHYSICALLY_BLOCKED_LOCAL = {'lid-closed-durability', 'windows-platform'}
LOCAL_CAPABLE = {
    'same-machine', 'local-ui', 'parallel-fanout', 'write-files', 'low-cost',
    'inspect-events', 'local-history', 'interactive-pr',
    'vm-isolation',      # seatbelt sandbox or Docker container
    'cross-platform',    # macOS native + Linux via Docker; Windows excluded
    'durable',           # launchd + headless CLI while the Mac is awake
    'automations',       # launchd triggers installed per automation
    'review',            # gh-based review triage
    'live-pr-takeover',  # local watcher loop via launchd/gh
}
KNOWN_REQUIREMENTS = CLOUD_RESOURCE_ONLY | PHYSICALLY_BLOCKED_LOCAL | LOCAL_CAPABLE


def load_json(path: str) -> dict:
    return json.loads(Path(path).read_text())


def capability_view(payload: dict) -> dict:
    caps = payload.get('capabilities', payload)
    return {
        'surface': caps.get('surface', payload.get('surface', 'unknown')),
        'subagents': caps.get('local_execution', {}).get('subagents', 'unknown'),
        'scheduler': caps.get('local_execution', {}).get('scheduler', 'unknown'),
        'docker': caps.get('local_execution', {}).get('docker', 'unknown'),
    }


def choose_lane(caps: dict, requirements: set[str]) -> dict:
    unknown = sorted(requirements - KNOWN_REQUIREMENTS)
    if unknown:
        return {'lane': 'blocked', 'reasons': ['unknown requirements: ' + ', '.join(unknown)], 'missing': ['known-requirement']}

    surface = caps.get('surface', 'unknown')
    cloud_resource = sorted(requirements & CLOUD_RESOURCE_ONLY)
    physical = sorted(requirements & PHYSICALLY_BLOCKED_LOCAL)

    if surface == 'cloud':
        return {'lane': 'cloud-native', 'reasons': ['the session is already running in Devin Cloud'], 'missing': []}

    if cloud_resource:
        return {
            'lane': 'blocked',
            'reasons': ['requirements name cloud-resident resources: ' + ', '.join(cloud_resource)],
            'missing': ['run inside a cloud session instead; local sessions do not depend on cloud'],
        }
    if physical:
        return {
            'lane': 'blocked',
            'reasons': ['physically impossible on this machine: ' + ', '.join(physical)],
            'missing': ['hardware/OS outside local control'],
        }

    reasons = ['local session: all execution is local']
    missing = []
    if requirements & {'parallel-fanout', 'write-files', 'same-machine', 'local-ui'}:
        if caps.get('subagents') in {'absent', 'disabled'}:
            missing.append('enabled local subagents')
        elif caps.get('subagents') != 'enabled':
            reasons.append('subagent status unprobed: fan-out confidence degrades to the session surface')
    if requirements & {'durable', 'automations', 'live-pr-takeover'} and caps.get('scheduler') not in {'available', 'unknown'}:
        missing.append('launchd scheduler')
    if 'cross-platform' in requirements and caps.get('docker') == 'absent':
        reasons.append('docker absent: fleet degrades to macOS-only with an explicit coverage gap')
    if missing:
        return {'lane': 'blocked', 'reasons': ['local prerequisites missing'], 'missing': missing}
    return {'lane': 'local-full', 'reasons': reasons, 'missing': []}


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
    parser.add_argument('--capabilities', required=True)
    parser.add_argument('--require', action='append', default=[])
    args = parser.parse_args()
    payload = load_json(args.capabilities)
    result = choose_lane(capability_view(payload), parse_requirements(args.require))
    result['requirements'] = sorted(parse_requirements(args.require))
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result['lane'] != 'blocked' else 2


if __name__ == '__main__':
    sys.exit(main())
