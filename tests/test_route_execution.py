import unittest
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))

import route_execution


def caps(surface='desktop-local', subagents='enabled', scheduler='available', docker='present'):
    return {'surface': surface, 'subagents': subagents, 'scheduler': scheduler, 'docker': docker}


class RouteExecutionTest(unittest.TestCase):
    def test_cloud_surface_uses_cloud_native(self):
        self.assertEqual(route_execution.choose_lane(caps(surface='cloud'), {'durable'})['lane'], 'cloud-native')

    def test_local_fanout_is_local_full(self):
        self.assertEqual(route_execution.choose_lane(caps(), {'parallel-fanout', 'same-machine'})['lane'], 'local-full')

    def test_local_durable_is_local_full(self):
        result = route_execution.choose_lane(caps(), {'durable'})
        self.assertEqual(result['lane'], 'local-full')

    def test_local_automations_are_local_full(self):
        self.assertEqual(route_execution.choose_lane(caps(), {'automations'})['lane'], 'local-full')

    def test_local_pr_takeover_is_local_full(self):
        self.assertEqual(route_execution.choose_lane(caps(), {'live-pr-takeover'})['lane'], 'local-full')

    def test_cross_platform_local_with_docker(self):
        self.assertEqual(route_execution.choose_lane(caps(), {'cross-platform'})['lane'], 'local-full')

    def test_windows_platform_blocked_physically(self):
        result = route_execution.choose_lane(caps(), {'windows-platform'})
        self.assertEqual(result['lane'], 'blocked')

    def test_lid_closed_blocked_physically(self):
        result = route_execution.choose_lane(caps(), {'lid-closed-durability'})
        self.assertEqual(result['lane'], 'blocked')

    def test_cloud_history_blocked_in_local(self):
        result = route_execution.choose_lane(caps(), {'cloud-history'})
        self.assertEqual(result['lane'], 'blocked')
        self.assertIn('cloud session', result['missing'][0])

    def test_subagents_disabled_blocks_fanout(self):
        result = route_execution.choose_lane(caps(subagents='disabled'), {'parallel-fanout'})
        self.assertEqual(result['lane'], 'blocked')

    def test_unknown_requirement_blocks_closed(self):
        self.assertEqual(route_execution.choose_lane(caps(), {'made-up'})['lane'], 'blocked')

    def test_capability_view_accepts_probe_shape(self):
        payload = {'capabilities': {'surface': 'desktop-local', 'local_execution': {'subagents': 'enabled', 'scheduler': 'available', 'docker': 'present'}}}
        self.assertEqual(route_execution.capability_view(payload)['scheduler'], 'available')


if __name__ == '__main__':
    unittest.main()
