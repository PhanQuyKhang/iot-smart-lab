import json
import tempfile
import unittest
from fastapi.testclient import TestClient
from gateway.bootstrap import create_app
from gateway.config import Settings
from gateway.engine import Gateway, RELAY_RESPONSE
from gateway.storage import EventStore


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = EventStore(self.tmp.name, max_events=3)
        self.now, self.sent, self.cloud = 0, [], []
        self.g = Gateway(lambda t, d: self.cloud.append((t, d)), lambda t, d: self.sent.append(d),
                         clock=lambda: self.now, store=self.store)
        self.config = Settings(vision={"enabled": False}, web={"password": "test-password"})
        self.client = TestClient(create_app(self.config, self.g, start_workers=False))
        self.client.auth = ("admin", "test-password")

    def tearDown(self):
        self.client.close()
        self.store.close()
        self.tmp.cleanup()

    def ready(self):
        self.g.on_local("lab/relay_controller/telemetry", json.dumps({"lease": "12345678-00000000",
                        "ch1": False, "ch2": False, "ch3": False, "ch4": False}))

    def test_auth_assets_and_openapi(self):
        self.assertEqual(self.client.get("/api/state", auth=("admin", "wrong")).status_code, 401)
        self.assertEqual(self.client.get("/assets/app.js", auth=("admin", "wrong")).status_code, 401)
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertIn("/api/relays/{channel}", self.client.get("/api/openapi.json").json()["paths"])
        self.assertEqual(self.client.get("/api/camera/frame.jpg").status_code, 503)

    def test_command_ack_and_validation(self):
        self.assertEqual(self.client.post("/api/relays/1", json={"state": True}).status_code, 503)
        self.ready()
        self.assertEqual(self.client.post("/api/relays/1", json={"state": "false"}).status_code, 422)
        self.assertEqual(self.client.post("/api/relays/8", json={"state": True}).status_code, 422)
        response = self.client.post("/api/relays/2", json={"state": True})
        self.assertEqual(response.status_code, 202)
        cid = response.json()["command_id"]
        self.assertNotIn("lease", self.client.get("/api/commands/"+cid).json())
        wire = self.sent[-1]
        self.g.on_local(RELAY_RESPONSE, json.dumps({"id": wire["id"], "command_id": cid,
                                                  "success": True, "reason": "applied", "ch2": True}))
        self.assertEqual(self.client.get("/api/commands/"+cid).json()["status"], "succeeded")
        self.assertTrue(self.client.get("/api/state").json()["relay"]["ch2"])

    def test_csrf_and_config_bounds(self):
        self.assertEqual(self.client.post("/api/mode", json={"armed": True},
                         headers={"Origin": "https://evil.example"}).status_code, 403)
        self.assertEqual(self.client.post("/api/mode", data={"armed": "true"}).status_code, 415)
        self.assertEqual(self.client.post("/api/mode", json={"armed": "yes"}).status_code, 422)
        body = dict(revision=0, temperature_on=30, temperature_off=31, humidity_on=80, humidity_off=75)
        self.assertEqual(self.client.post("/api/safety-config", json=body).status_code, 422)
        self.assertEqual(self.client.post("/api/mode", content="x"*9000,
                         headers={"Content-Type": "application/json"}).status_code, 413)

    def test_events_snapshot_and_retention(self):
        self.store.add("intrusion", {"people_count": 2}, jpeg=b"test-jpeg")
        events = self.client.get("/api/events?kind=intrusion").json()
        self.assertEqual(len(events), 1)
        name = events[0]["snapshot"]
        self.assertEqual(self.client.get("/api/snapshots/"+name).content, b"test-jpeg")
        self.assertIsNone(self.store.snapshot("../events.db"))
        for _ in range(5):
            self.store.add("other", {})
        self.store.prune()
        self.assertEqual(len(self.store.list()), 3)
        self.assertFalse((self.store.snapshots / name).exists())
        self.assertEqual(self.client.get("/api/events?limit=999").status_code, 422)

    def test_intrusion_latches_ack_no_repeat_and_new_episode(self):
        self.ready(); self.g.set_armed(True)
        self.now = 15; self.g.tick()
        for n in (15, 16, 17.1):
            self.now = n
            self.g.on_vision({"people_count": 2}, jpeg=b"jpeg")
        self.assertTrue(self.g.intrusion)
        self.assertEqual(len(self.store.list(kind="intrusion")), 1)
        self.g.clear_intrusion()
        self.now = 18; self.g.on_vision({"people_count": 2})
        self.assertFalse(self.g.intrusion)
        self.now = 19; self.g.on_vision({"people_count": 0})
        for n in (20, 21, 22.1):
            self.now = n; self.g.on_vision({"people_count": 1})
        self.assertTrue(self.g.intrusion)
        self.g.set_armed(False)
        self.assertTrue(self.g.intrusion)  # disarm is independent from acknowledgement


if __name__ == "__main__":
    unittest.main()
