"""MQTT topics, JSON envelopes and ThingsBoard Gateway protocol mapping."""
import json
import time
from ..application.service import GatewayService

RELAY_COMMAND = "lab/relay_controller/command"
RELAY_RESPONSE = "lab/relay_controller/response"
VISION_TOPIC = "lab/vision_ai/telemetry"
TELEMETRY_TOPICS = {"lab/env_sensor/telemetry": "env_sensor",
                    "lab/relay_controller/telemetry": "relay_controller"}
CLOUD_CONNECT = "v1/gateway/connect"
CLOUD_TELEMETRY = "v1/gateway/telemetry"
CLOUD_RPC = "v1/gateway/rpc"


def parse(payload):
    try:
        value = json.loads(payload, parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))
        return value if isinstance(value, dict) else None
    except (ValueError, TypeError, UnicodeError):
        return None


class MqttBus:
    """Outbound adapter: application messages -> MQTT topics/envelopes."""
    def __init__(self, publish_cloud, publish_local):
        self._publish_cloud, self._publish_local = publish_cloud, publish_local

    def telemetry(self, device, values):
        record = {"ts": int(time.time()*1000), "values": values}
        self._publish_cloud(CLOUD_TELEMETRY, {device: [record]})

    def announce_device(self, device):
        self._publish_cloud(CLOUD_CONNECT, {"device": device, "type": device})

    def reply_rpc(self, response):
        self._publish_cloud(CLOUD_RPC, response)

    def send_command(self, command):
        self._publish_local(RELAY_COMMAND, command)


class MqttMessageRouter:
    """Inbound adapter: decode/route messages, then call an application use case."""
    def __init__(self, gateway: GatewayService):
        self.gateway = gateway

    def on_local(self, topic, payload, retained=False):
        if retained or len(payload) > 8192:
            return
        data = parse(payload)
        if data is None:
            return
        if topic == "lab/env_sensor/telemetry":
            self.gateway.ingest_environment(data)
        elif topic == "lab/relay_controller/telemetry":
            self.gateway.ingest_relay(data)
        elif topic == RELAY_RESPONSE:
            self.gateway.ingest_response(data)
        elif topic == VISION_TOPIC:
            # The transport subscribes here only in explicit simulation mode.
            self.gateway.on_vision(data)

    def on_cloud_rpc(self, payload):
        if len(payload) > 8192:
            return
        message = parse(payload)
        if not message or not isinstance(message.get("data"), dict):
            return
        data = message["data"]
        self.gateway.handle_rpc(message.get("device"), data.get("id"),
                                data.get("method"), data.get("params"))
