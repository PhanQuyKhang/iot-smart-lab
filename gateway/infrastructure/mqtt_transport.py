"""Nonblocking MQTT connections. Commands are never queued while disconnected."""
import json
import logging
import uuid
from .mqtt_protocol import CLOUD_RPC, RELAY_RESPONSE, TELEMETRY_TOPICS, VISION_TOPIC, MqttMessageRouter, MqttBus

log = logging.getLogger(__name__)


class MqttTransport(MqttBus):
    def __init__(self, config, gateway):
        import paho.mqtt.client as mqtt
        self.gateway, self.config = gateway, config
        self.router = MqttMessageRouter(gateway)
        super().__init__(self.publish_cloud, self.publish_local)
        identity = uuid.uuid4().hex[:8]
        self.local = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="lab-local-"+identity)
        self.cloud = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="lab-cloud-"+identity)
        for client, broker in ((self.local, config.local_mqtt), (self.cloud, config.coreiot)):
            client.reconnect_delay_set(1, 15)
            client.max_queued_messages_set(64)
            client.max_inflight_messages_set(16)
            client.enable_logger(log)
            if broker.tls:
                client.tls_set()
        if config.local_mqtt.username:
            self.local.username_pw_set(config.local_mqtt.username, config.local_mqtt.password)
        self.cloud.username_pw_set(config.coreiot.access_token)
        self.local.on_connect = self.local_connect
        self.local.on_disconnect = self.local_disconnect
        self.local.on_message = self.local_message
        self.cloud.on_connect = self.cloud_connect
        self.cloud.on_disconnect = self.cloud_disconnect
        self.cloud.on_message = lambda c, u, m: self.guarded(self.router.on_cloud_rpc, m.payload)
        self.started = []

    def guarded(self, callback, *args):
        try:
            callback(*args)
        except Exception:
            # A malformed message or a failed disk write must not kill Paho's network thread.
            log.exception("MQTT message processing failed")

    def local_connect(self, client, userdata, flags, reason, properties):
        self.gateway.connection_changed("local", not reason.is_failure)
        if not reason.is_failure:
            topics = [*TELEMETRY_TOPICS, RELAY_RESPONSE, "lab/env_sensor/status", "lab/relay_controller/status"]
            if self.config.vision.simulation:
                topics.append(VISION_TOPIC)
            for topic in topics:
                client.subscribe(topic, qos=1)

    def local_disconnect(self, client, userdata, flags, reason, properties):
        self.gateway.connection_changed("local", False)

    def cloud_connect(self, client, userdata, flags, reason, properties):
        self.gateway.connection_changed("cloud", not reason.is_failure)
        if not reason.is_failure:
            client.subscribe(CLOUD_RPC, qos=1)
            self.guarded(self.gateway.announce_devices)

    def cloud_disconnect(self, client, userdata, flags, reason, properties):
        self.gateway.connection_changed("cloud", False)

    def local_message(self, client, userdata, message):
        if message.topic.endswith("/status"):
            if message.payload == b"offline":
                device = "relay_controller" if "/relay_controller/" in message.topic else "env_sensor"
                self.gateway.node_offline(device)
            return
        self.guarded(self.router.on_local, message.topic, message.payload, message.retain)

    def publish_local(self, topic, data):
        # QoS 0 deliberately avoids Paho replaying a queued control after reconnect.
        # The service correlates application ACKs; retries create new IDs/leases after inspection.
        if self.local.is_connected():
            return self.local.publish(topic, json.dumps(data, allow_nan=False), qos=0, retain=False)

    def publish_cloud(self, topic, data):
        if self.cloud.is_connected():
            return self.cloud.publish(topic, json.dumps(data, allow_nan=False), qos=0, retain=False)

    def start(self):
        for client, section, enabled in ((self.local, self.config.local_mqtt, True),
                                          (self.cloud, self.config.coreiot, self.config.coreiot.enabled)):
            if enabled:
                client.connect_async(section.host, section.port, keepalive=20)
                client.loop_start()
                self.started.append(client)

    def stop(self):
        for client in self.started:
            client.disconnect()
            client.loop_stop()
