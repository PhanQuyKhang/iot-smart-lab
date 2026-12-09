import unittest
from gateway.domain.fan import FanPolicy


class FanTest(unittest.TestCase):
    def setUp(self):
        self.events = []
        self.f = FanPolicy(lambda k, d: self.events.append((k, dict(d))))
        self.now = -1

    def step(self, temp=29, count=1):
        self.now += 1
        self.f.temperature_reading(temp, self.now, self.now)
        self.f.people_bin(count, self.now, self.now)

    def run_for(self, seconds, temp=29, count=1):
        for _ in range(seconds):
            self.step(temp, count)

    def warm(self, temp=29):
        self.run_for(35, temp)

    def test_hot_immediate_boundaries_unknown_and_or(self):
        self.f.temperature_reading(30, 0, 0)
        self.assertIsNone(self.f.demand)
        self.f.temperature_reading(31, 1, 1)
        self.assertTrue(self.f.demand)
        self.f.temperature_reading(28, 2, 2)
        self.assertTrue(self.f.hot)
        self.f.crowd = True
        self.f.temperature_reading(27, 3, 3)
        self.assertTrue(self.f.demand)

    def test_frozen_baseline_sixty_seconds_and_cold_example(self):
        self.warm()
        self.run_for(61, 29, 4) # smoothing delays the start by one window
        self.assertEqual(self.f.baseline, 1)
        self.assertFalse(self.f.crowd)
        self.step(29, 4)
        self.assertTrue(self.f.crowd)
        self.run_for(65, 27.5, 4)
        self.assertTrue(self.f.crowd)
        self.run_for(61, 26, 4)
        self.assertFalse(self.f.crowd)
        self.assertEqual(self.f.baseline, 1) # cooling does not erase occupancy surge
        cold = FanPolicy()
        for n in range(130):
            cold.temperature_reading(24, n, n)
            cold.people_bin(1 if n<35 else 4, n, n)
        self.assertFalse(cold.crowd)

    def test_interruption_does_not_accumulate_and_independent_release(self):
        self.warm()
        self.run_for(40, 29, 4)
        self.step(28, 4)
        self.run_for(59, 29, 4)
        self.assertFalse(self.f.crowd)
        self.step(29, 4); self.step(29, 4)
        self.assertTrue(self.f.crowd)
        self.run_for(40, 26, 4)
        self.run_for(40, 29, 1)
        self.assertTrue(self.f.crowd) # 40 cool + 40 low != 60 continuous either
        self.run_for(23, 31, 1)
        self.assertFalse(self.f.crowd)
        self.assertTrue(self.f.hot)
        self.assertTrue(self.f.demand)

    def test_missing_window_and_sensor_stale_freeze_active_demand(self):
        self.warm(); self.run_for(65, 29, 4)
        self.assertTrue(self.f.crowd)
        self.now += 10
        self.f.evaluate(self.now)
        self.assertTrue(self.f.crowd)
        self.assertFalse(self.f.can_send(self.now))
        self.f.camera_lost()
        self.assertEqual(self.f.baseline, 1)
        self.run_for(63, 26, 1)
        self.assertFalse(self.f.crowd)

    def test_manual_hold_only_released_by_real_combined_transition(self):
        self.warm(27)
        self.f.manual()
        self.run_for(5, 27)
        self.assertTrue(self.f.manual_hold)
        self.step(31)
        self.assertFalse(self.f.manual_hold)
        self.assertTrue(self.f.target)
        self.f.acknowledged_on(self.now)
        self.step(27)
        self.assertFalse(self.f.can_send(self.now))
        self.run_for(120, 27)
        self.assertTrue(self.f.can_send(self.now))
        self.assertFalse(self.f.can_send(self.now, locked=True))

    def test_missing_bin_never_counts_as_zero(self):
        self.warm(); self.run_for(45, 29, 4)
        self.step(29, None)
        self.run_for(60, 29, 4)
        self.assertFalse(self.f.crowd)
        self.assertEqual(self.f.people, 4)


if __name__ == "__main__":
    unittest.main()
