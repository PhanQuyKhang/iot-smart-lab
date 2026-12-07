"""Local IoT gateway: connects the devices on the laptop's broker to CoreIOT.

Data goes up:     local MQTT -> CoreIOT (ThingsBoard Gateway MQTT API)
Commands go down: CoreIOT RPC -> local MQTT
Message formats are in docs/INTERFACE.md.
"""
import json
import threading
import time
from pathlib import Path

CONFIG_FILE = Path(__file__).with_name("config.yaml")

# Local topics (between node 2 and this gateway)
RELAY_COMMAND = "lab/relay_controller/command"
RELAY_RESPONSE = "lab/relay_controller/response"
TELEMETRY_TOPICS = {
    "lab/env_sensor/telemetry": "env_sensor",
    "lab/relay_controller/telemetry": "relay_controller",
}

# CoreIOT topics
CLOUD_CONNECT = "v1/gateway/connect"
CLOUD_TELEMETRY = "v1/gateway/telemetry"
CLOUD_RPC = "v1/gateway/rpc"


def parse(payload):
    """Return the JSON object in a message, or None if it is not one."""
    try:
        data = json.loads(payload)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


class Gateway:
    """Translates messages between the two sides. It does no networking itself."""

    def __init__(self, publish_cloud, publish_local):
        self.publish_cloud = publish_cloud   # function(topic, dict)
        self.publish_local = publish_local   # function(topic, dict)
        self.waiting = set()                 # ids of CoreIOT commands not yet answered

    def announce_devices(self):
        """Tell CoreIOT which child devices are behind this gateway."""
        for device in TELEMETRY_TOPICS.values():
            self.publish_cloud(CLOUD_CONNECT, {"device": device, "type": device})

    def on_local(self, topic, payload):
        data = parse(payload)
        if data is None:
            print(f"ignored bad message on {topic}: {payload!r}")
            return

        if topic in TELEMETRY_TOPICS:
            # Add the time of arrival, so data sent late keeps its real time.
            record = {"ts": int(time.time() * 1000), "values": data}
            self.publish_cloud(CLOUD_TELEMETRY, {TELEMETRY_TOPICS[topic]: [record]})
        elif topic == RELAY_RESPONSE:
            request_id = data.get("id")
            if request_id in self.waiting:
                self.waiting.discard(request_id)
                result = {"success": data.get("success", False)}
                self.publish_cloud(CLOUD_RPC, {"device": "relay_controller",
                                               "id": request_id, "data": result})
                print(f"command {request_id} answered: {result}")

    def on_cloud_rpc(self, payload):
        message = parse(payload)
        if message is None or not isinstance(message.get("data"), dict):
            return
        device, data = message.get("device"), message["data"]
        request_id, method = data.get("id"), data.get("method")
        if not isinstance(request_id, int) or method is None:
            return

        if device != "relay_controller":
            self.publish_cloud(CLOUD_RPC, {"device": device, "id": request_id,
                                           "data": {"success": False}})
            return

        print(f"command {request_id} from CoreIOT: {method} {data.get('params')}")
        self.waiting.add(request_id)
        self.publish_local(RELAY_COMMAND, {"id": request_id, "method": method,
                                           "params": data.get("params")})


def load_config():
    import yaml

    if not CONFIG_FILE.exists():
        raise SystemExit(f"missing {CONFIG_FILE}: copy config.yaml.example and fill it in")
    config = yaml.safe_load(CONFIG_FILE.read_text(encoding="utf-8"))
    if config["coreiot"]["access_token"] == "PUT_GATEWAY_TOKEN_HERE":
        raise SystemExit(f"put your gateway access token in {CONFIG_FILE}")
    return config


def run(config, stop):
    """Connect to both brokers and pass messages until `stop` is set."""
    import paho.mqtt.client as mqtt

    local = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="gateway_local")
    cloud = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="gateway_cloud")
    cloud.username_pw_set(config["coreiot"]["access_token"])
    cloud.max_queued_messages_set(1000)   # keep recent data while the Internet is down

    gateway = Gateway(
        publish_cloud=lambda topic, data: cloud.publish(topic, json.dumps(data), qos=1),
        publish_local=lambda topic, data: local.publish(topic, json.dumps(data), qos=1),
    )

    def on_local_connect(client, userdata, flags, reason_code, properties):
        print(f"local broker: {reason_code}")
        for topic in (*TELEMETRY_TOPICS, RELAY_RESPONSE):
            client.subscribe(topic, qos=1)

    def on_cloud_connect(client, userdata, flags, reason_code, properties):
        print(f"CoreIOT: {reason_code}")
        if not reason_code.is_failure:
            client.subscribe(CLOUD_RPC, qos=1)
            gateway.announce_devices()

    def on_cloud_disconnect(client, userdata, flags, reason_code, properties):
        print(f"CoreIOT disconnected: {reason_code}")

    local.on_connect = on_local_connect
    local.on_message = lambda c, u, m: gateway.on_local(m.topic, m.payload)
    cloud.on_connect = on_cloud_connect
    cloud.on_disconnect = on_cloud_disconnect
    cloud.on_message = lambda c, u, m: gateway.on_cloud_rpc(m.payload)

    host, port = config["local_mqtt"]["host"], config["local_mqtt"]["port"]
    try:
        local.connect(host, port)
    except OSError as error:
        raise SystemExit(f"cannot reach the local broker at {host}:{port}: {error}")
    # connect_async keeps retrying, so the local side works without Internet.
    cloud.connect_async(config["coreiot"]["host"], config["coreiot"]["port"])
    local.loop_start()
    cloud.loop_start()

    try:
        while not stop.wait(0.5):
            pass
    except KeyboardInterrupt:
        pass
    finally:
        for client in (local, cloud):
            client.disconnect()
            client.loop_stop()


if __name__ == "__main__":
    run(load_config(), threading.Event())
