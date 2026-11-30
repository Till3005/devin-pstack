import json
import tempfile
import unittest
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))

import route_execution


def caps(surface='desktop-local', mcp='absent', subagents='enabled'):
    return {'surface': surface, 'devin_mcp': mcp, 'subagents': subagents}


class RouteExecutionTest(unittest.TestCase):
    def test_cloud_surface_uses_cloud_native(self):
        result = route_execution.choose_lane(caps(surface='cloud'), {'parallel-fanout'})
        self.assertEqual(result['lane'], 'cloud-native')

    def test_desktop_without_mcp_uses_local_subagent_for_same_machine_fanout(self):
        result = route_execution.choose_lane(caps(), {'parallel-fanout', 'same-machine'})
        self.assertEqual(result['lane'], 'local-subagent')

    def test_desktop_without_mcp_blocks_durable_work(self):
        result = route_execution.choose_lane(caps(), {'durable'})
        self.assertEqual(result['lane'], 'blocked')
        self.assertIn('connected devin-cloud MCP server', result['missing'])

    def test_desktop_with_mcp_routes_durable_work_to_cloud(self):
        result = route_execution.choose_lane(caps(mcp='connected'), {'durable'})
        self.assertEqual(result['lane'], 'cloud-via-mcp')

    def test_desktop_with_mcp_routes_cross_platform_to_cloud(self):
        result = route_execution.choose_lane(caps(mcp='connected'), {'cross-platform'})
        self.assertEqual(result['lane'], 'cloud-via-mcp')

    def test_same_machine_work_blocks_when_subagents_disabled(self):
        result = route_execution.choose_lane(caps(subagents='disabled', mcp='connected'), {'same-machine'})
        self.assertEqual(result['lane'], 'blocked')


    def test_mixed_cloud_and_local_requirements_block_closed(self):
        result = route_execution.choose_lane(caps(mcp='connected'), {'durable', 'same-machine'})
        self.assertEqual(result['lane'], 'blocked')
        self.assertIn('decompose the work into separate cloud and local units', result['missing'])

    def test_cloud_surface_cannot_read_local_history(self):
        result = route_execution.choose_lane(caps(surface='cloud'), {'local-history'})
        self.assertEqual(result['lane'], 'blocked')

    def test_unknown_requirement_blocks_closed(self):
        result = route_execution.choose_lane(caps(), {'made-up'})
        self.assertEqual(result['lane'], 'blocked')

    def test_capability_view_accepts_probe_shape(self):
        payload = {
            'capabilities': {
                'surface': 'desktop-local',
                'control_plane': {'devin_mcp': 'absent'},
                'local_execution': {'subagents': 'enabled'},
            }
        }
        self.assertEqual(route_execution.capability_view(payload)['devin_mcp'], 'absent')


if __name__ == '__main__':
    unittest.main()
