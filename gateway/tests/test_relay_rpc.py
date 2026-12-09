"""No broker/cloud needed: validate the gateway side of the Node 2 contract."""
import importlib.util
import json
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("gateway_main", Path(__file__).parents[1] / "main.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class RelayRpcTest(unittest.TestCase):
    def setUp(self):
        self.cloud, self.local = [], []
        self.now = 0
        self.gateway = module.Gateway(lambda t, d: self.cloud.append((t, d)),
                                      lambda t, d: self.local.append((t, d)),
                                      clock=lambda: self.now)

    def rpc(self, request_id=1, method="setRelay", params=None):
        self.gateway.on_cloud_rpc(json.dumps({"device": "relay_controller", "data": {
            "id": request_id, "method": method,
            "params": params if params is not None else {"channel": 1, "state": False}}}))

    def ready(self):
        self.gateway.on_local("lab/relay_controller/telemetry", json.dumps({"lease": "boot-token", "ch1": True}))

    def test_requires_fresh_device_token(self):
        self.rpc()
        self.assertFalse(self.local)
        self.assertEqual(self.cloud[-1][1]["data"]["reason"], "relay_not_ready")
        self.ready()
        self.now = 4
        self.rpc(2)
        self.assertFalse(self.local)

    def test_forward_token_and_preserve_blocked_response(self):
        self.ready(); self.rpc()
        command = self.local[-1][1]
        self.assertEqual(command["lease"], "boot-token")
        self.assertTrue(command["command_id"])
        self.gateway.on_local(module.RELAY_RESPONSE, json.dumps({"id": 1,
            "command_id": command["command_id"], "success": False,
            "reason": "temperature_protection", "ch1": True}))
        self.assertEqual(self.cloud[-1][1]["data"]["reason"], "temperature_protection")
        self.assertTrue(self.cloud[-1][1]["data"]["ch1"])
        self.assertFalse(self.gateway.waiting)
        self.rpc()  # repeated cloud request after completion must not re-execute
        self.assertEqual(len(self.local), 1)
        self.rpc(params={"channel": 2, "state": True})
        self.assertEqual(self.cloud[-1][1]["data"]["reason"], "rpc_id_conflict")

    def test_wrong_response_and_duplicate_inflight(self):
        self.ready(); self.rpc(); self.rpc()
        self.assertEqual(len(self.local), 1)
        self.gateway.on_local(module.RELAY_RESPONSE, json.dumps({"id": 1, "command_id": "wrong", "success": True}))
        self.assertIn(1, self.gateway.waiting)
        self.now = 12; self.gateway.expire_pending()
        self.assertFalse(self.gateway.waiting)
        self.assertEqual(self.cloud[-1][1]["data"]["reason"], "relay_timeout")

    def test_config_method_and_invalid_rpc(self):
        self.ready(); self.rpc(method="setSafetyConfig", params={"revision": 0,
            "temperature_on":32, "temperature_off":30, "humidity_on":80, "humidity_off":75})
        self.assertEqual(self.local[-1][1]["method"], "setSafetyConfig")
        self.rpc(2, "unknown")
        self.assertEqual(self.cloud[-1][1]["data"]["reason"], "invalid_command")
        size = len(self.local); self.rpc(True)
        self.assertEqual(len(self.local), size)


if __name__ == "__main__":
    unittest.main()
