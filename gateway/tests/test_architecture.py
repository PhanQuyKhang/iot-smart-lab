"""Dependency rules and a service use case with only in-memory application ports."""
import ast
import importlib.util
from pathlib import Path
import sys
import unittest
from gateway.application.service import GatewayService

ROOT = Path(__file__).resolve().parents[1]


def imports(path):
    package = "gateway." + ".".join(path.relative_to(ROOT).parts[:-1])
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            yield from (name.name for name in node.names)
        elif isinstance(node, ast.ImportFrom):
            name = "." * node.level + (node.module or "")
            yield importlib.util.resolve_name(name, package) if node.level else name


class ArchitectureTest(unittest.TestCase):
    def test_dependencies_point_toward_application_and_domain(self):
        allowed = {
            "domain": {"gateway.domain"},
            "application": {"gateway.domain", "gateway.application"},
            "presentation": {"gateway.domain", "gateway.application", "gateway.presentation"},
            "infrastructure": {"gateway.domain", "gateway.application", "gateway.infrastructure"},
        }
        for layer, prefixes in allowed.items():
            for path in (ROOT/layer).rglob("*.py"):
                for dependency in imports(path):
                    with self.subTest(file=str(path.relative_to(ROOT)), dependency=dependency):
                        if dependency.startswith("gateway"):
                            self.assertTrue(any(dependency == prefix or dependency.startswith(prefix+".")
                                                for prefix in prefixes), "Forbidden layer dependency")
                        elif layer in ("domain", "application"):
                            self.assertIn(dependency.split(".")[0], sys.stdlib_module_names,
                                          "Inner layers must not depend on third-party frameworks")

    def test_http_and_vision_do_not_access_service_storage_or_mutable_state(self):
        paths = [ROOT/"presentation/http.py", ROOT/"infrastructure/yolo_vision.py", ROOT/"infrastructure/mqtt_transport.py"]
        private = {"store", "commands", "lock", "waiting", "completed", "mode_results", "fan"}
        for path in paths:
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Attribute) and node.attr in private:
                    owner = ast.unparse(node.value)
                    self.assertNotIn(owner, ("gateway", "self.gateway"),
                                     f"{path.name} bypasses application boundary: {owner}.{node.attr}")

    def test_service_controls_relay_without_mqtt_http_database_or_yolo(self):
        class MemoryBus:
            def __init__(self): self.commands = []; self.readings = []
            def telemetry(self, device, values): self.readings.append((device, values))
            def announce_device(self, device): pass
            def reply_rpc(self, response): pass
            def send_command(self, command): self.commands.append(command)

        bus = MemoryBus()
        service = GatewayService(bus, clock=lambda: 0)
        service.ingest_relay({"lease": "device-token", "ch1": False})
        service.ingest_environment({"sample_id": "1234abcd-1", "seq": 1, "age_ms": 0,
                                    "sensor_ok": True, "temperature": 31, "humidity": 60})
        self.assertEqual(len(bus.commands), 1)
        self.assertEqual(bus.commands[0]["params"], {"channel": 1, "state": True})
        self.assertTrue(service.state()["fan"]["H"])
        self.assertFalse(hasattr(service, "on_local"))
        self.assertFalse(hasattr(service, "on_cloud_rpc"))


if __name__ == "__main__":
    unittest.main()
