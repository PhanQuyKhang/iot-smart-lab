"""Compatibility facade for pre-layered imports. Production uses GatewayService."""
import time
from .application.service import GatewayService
from .domain.commands import valid_command
from .infrastructure.mqtt_protocol import (MqttBus, MqttMessageRouter, parse,
    RELAY_COMMAND, RELAY_RESPONSE, VISION_TOPIC, TELEMETRY_TOPICS,
    CLOUD_CONNECT, CLOUD_TELEMETRY, CLOUD_RPC)


class Gateway(GatewayService):
    def __init__(self, publish_cloud, publish_local, clock=time.monotonic, store=None):
        super().__init__(MqttBus(publish_cloud, publish_local), clock=clock, store=store)
        self._router = MqttMessageRouter(self)

    def on_local(self, topic, payload, retained=False):
        return self._router.on_local(topic, payload, retained)

    def on_cloud_rpc(self, payload):
        return self._router.on_cloud_rpc(payload)
