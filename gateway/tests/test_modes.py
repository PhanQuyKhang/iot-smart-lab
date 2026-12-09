"""Armed mode, fan rule and intrusion handling, without a broker or cloud."""
import importlib.util
import json
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("gateway_modes", Path(__file__).parents[1] / "main.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class ModeTest(unittest.TestCase):
    def setUp(self):
        self.cloud, self.local, self.now = [], [], 0
        self.gateway = module.Gateway(lambda t, d: self.cloud.append((t, d)),
                                      lambda t, d: self.local.append(d),
                                      clock=lambda: self.now)
        self.seq = 0

    def send(self, topic, **data):
        self.gateway.on_local(topic, json.dumps(data))

    def relay_ready(self):
        self.send("lab/relay_controller/telemetry", lease="token", ch1=self.gateway.relay.get("ch1", False))

    def temperature(self, value):
        self.relay_ready()
        self.seq += 1
        self.send("lab/env_sensor/telemetry", temperature=value, humidity=60, sensor_ok=True,
                  seq=self.seq, sample_id=f"1234abcd-{self.seq}", age_ms=0)

    def answer(self, success=True):
        c = self.local[-1]
        self.send(module.RELAY_RESPONSE, id=c["id"], command_id=c["command_id"], success=success,
                  ch1=c["params"]["state"] if c["params"]["channel"] == 1 and success else False)

    def rpc(self, device, method, params):
        self.rpc_id = getattr(self, "rpc_id", 0) + 1
        self.gateway.on_cloud_rpc(json.dumps({"device": device, "data": {
            "id": self.rpc_id, "method": method, "params": params}}))

    def sent(self):
        return [(c["params"]["channel"], c["params"]["state"]) for c in self.local]

    def last_values(self, device):
        return [d[device][0]["values"] for t, d in self.cloud
                if t == module.CLOUD_TELEMETRY and device in d][-1]

    def test_fan_only_on_crossing_with_minimum_on_time(self):
        self.temperature(31); self.answer(); self.temperature(31)
        self.assertEqual(self.sent(), [(1, True)])
        self.now = 1; self.temperature(29); self.temperature(27)
        self.assertEqual(self.sent(), [(1, True)])      # too soon to switch off
        # Automatic OFF also requires valid camera windows and a warmed baseline.
        for n in range(2, 122):
            self.now = n
            self.gateway.on_vision({"people_count": 0})
            self.temperature(27)
            self.gateway.tick()
        self.assertEqual(self.sent(), [(1, True), (1, False)])

    def test_refused_command_is_retried_later(self):
        self.temperature(31); self.answer(False); self.gateway.tick()
        self.assertEqual(len(self.local), 1)
        self.now = 5; self.relay_ready(); self.gateway.tick()
        self.assertEqual(self.sent(), [(1, True), (1, True)])

    def test_manual_command_cancels_pending_automatic_one(self):
        self.temperature(31); self.answer(False)
        self.rpc("relay_controller", "setRelay", {"channel": 1, "state": False})
        self.answer()
        self.now = 10; self.relay_ready(); self.gateway.tick()
        self.assertEqual(self.sent(), [(1, True), (1, False)])

    def test_arm_countdown_intrusion_and_acknowledge(self):
        self.relay_ready()
        self.rpc("vision_ai", "setArmed", {"armed": True})
        self.send(module.VISION_TOPIC, people_count=1, intrusion=True)
        self.assertEqual(self.sent(), [])               # still counting down
        self.now = 15; self.relay_ready(); self.gateway.tick()
        self.send(module.VISION_TOPIC, people_count=1, intrusion=True)
        self.now = 17.1; self.relay_ready()
        self.send(module.VISION_TOPIC, people_count=1, intrusion=True)
        self.answer()
        self.send(module.VISION_TOPIC, people_count=0, intrusion=False)
        self.assertTrue(self.last_values("vision_ai")["intrusion"])  # latched
        self.rpc("vision_ai", "ackAlarm", {})
        self.assertEqual(self.sent(), [(4, True), (4, False)])
        self.assertFalse(self.last_values("vision_ai")["intrusion"])

    def test_cloud_gets_mode_but_not_the_command_token(self):
        self.temperature(29)
        self.assertIs(self.last_values("env_sensor")["armed"], False)
        self.assertNotIn("lease", self.last_values("relay_controller"))


if __name__ == "__main__":
    unittest.main()
