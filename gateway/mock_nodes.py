"""Pretend to be node 1 and node 2 so the gateway can be built without hardware.

Message formats follow docs/INTERFACE.md. This is a development tool only.
"""
import argparse
import json
import random
import threading

PREFIX = "lab"
ENV_TOPIC = f"{PREFIX}/env_sensor/telemetry"
RELAY_TOPIC = f"{PREFIX}/relay_controller/telemetry"
COMMAND_TOPIC = f"{PREFIX}/relay_controller/command"
RESPONSE_TOPIC = f"{PREFIX}/relay_controller/response"


class MockNodes:
    def __init__(self):
        self.temperature = 28.0
        self.humidity = 65.0
        self.relays = {f"ch{n}": False for n in range(1, 5)}

    def env_reading(self):
        """Current values with a little noise, like a real sensor."""
        return {
            "temperature": round(self.temperature + random.uniform(-0.2, 0.2), 1),
            "humidity": round(self.humidity + random.uniform(-0.5, 0.5), 1),
        }

    def handle_command(self, payload):
        """Apply a setRelay command and return the response, or None if unreadable."""
        try:
            message = json.loads(payload)
            request_id = message["id"]
        except (ValueError, KeyError, TypeError):
            return None

        params = message.get("params")
        if message.get("method") != "setRelay" or not isinstance(params, dict):
            return {"id": request_id, "success": False}

        channel, state = params.get("channel"), params.get("state")
        if channel not in (1, 2, 3, 4) or not isinstance(state, bool):
            return {"id": request_id, "success": False}

        self.relays[f"ch{channel}"] = state
        return {"id": request_id, "success": True}

    def handle_input(self, line):
        """Apply a typed command such as 't 35' or 'h 85'. Return False to quit."""
        parts = line.split()
        if parts == ["q"]:
            return False
        if len(parts) == 2 and parts[0] in ("t", "h"):
            try:
                value = float(parts[1])
            except ValueError:
                print("not a number")
                return True
            if parts[0] == "t":
                self.temperature = value
            else:
                self.humidity = value
            return True
        print("commands: t <temperature>, h <humidity>, q")
        return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", type=int, default=1883)
    parser.add_argument("--interval", type=float, default=2.0, help="seconds")
    args = parser.parse_args()

    import paho.mqtt.client as mqtt

    nodes = MockNodes()
    stop = threading.Event()

    def on_connect(client, userdata, flags, reason_code, properties):
        print(f"connected: {reason_code}")
        client.subscribe(COMMAND_TOPIC)

    def on_message(client, userdata, message):
        response = nodes.handle_command(message.payload)
        if response is None:
            print(f"ignored command: {message.payload!r}")
            return
        client.publish(RESPONSE_TOPIC, json.dumps(response))
        client.publish(RELAY_TOPIC, json.dumps(nodes.relays))
        print(f"command {response}, relays {nodes.relays}")

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="mock_nodes")
    client.on_connect = on_connect
    client.on_message = on_message
    try:
        client.connect(args.host, args.port)
    except OSError as error:
        raise SystemExit(f"cannot reach the MQTT broker at {args.host}:{args.port}: {error}")
    client.loop_start()

    def publish_loop():
        while not stop.is_set():
            client.publish(ENV_TOPIC, json.dumps(nodes.env_reading()))
            client.publish(RELAY_TOPIC, json.dumps(nodes.relays))
            stop.wait(args.interval)

    publisher = threading.Thread(target=publish_loop, daemon=True)
    publisher.start()

    try:
        while nodes.handle_input(input()):
            pass
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        stop.set()
        publisher.join()
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()
