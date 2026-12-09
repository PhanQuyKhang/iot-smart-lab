"""Pretend to be node 1 and node 2 so the gateway can be built without hardware.

Message formats follow docs/INTERFACE.md. This is a development tool only.
"""
import argparse
import json
import random
import threading
import time
import math

if __package__ in (None, ""):
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gateway.domain.commands import valid_command

PREFIX = "lab"
ENV_TOPIC = f"{PREFIX}/env_sensor/telemetry"
RELAY_TOPIC = f"{PREFIX}/relay_controller/telemetry"
COMMAND_TOPIC = f"{PREFIX}/relay_controller/command"
RESPONSE_TOPIC = f"{PREFIX}/relay_controller/response"
VISION_TOPIC = f"{PREFIX}/vision_ai/telemetry"


class MockNodes:
    def __init__(self):
        self.temperature = 28.0
        self.humidity = 65.0
        self.relays = {f"ch{n}": False for n in range(1, 5)}
        self.sensor_ok = True
        self.intruder = False
        self.seq = 0
        self.boot_id = f"{random.getrandbits(32):08x}"
        self.started = time.monotonic()
        self.lock = threading.RLock()
        self.people = 0
        self.last_valid = None
        self.sample = None
        self.hot = self.humid = False
        self.requested = dict(self.relays)
        self.metadata = {}
        self.history = {}
        self.settings = dict(revision=0, temperature_on=32, temperature_off=30,
                             humidity_on=80, humidity_off=75)

    def env_reading(self):
        """The same message node 1's firmware sends, with a little sensor noise."""
        self.seq += 1
        reading = {
            "sample_id": f"{self.boot_id}-{self.seq}",
            "seq": self.seq,
            "sampled_at_ms": int((time.monotonic() - self.started) * 1000),
            "age_ms": 0,
            "sensor_ok": self.sensor_ok,
        }
        if not self.sensor_ok:
            reading["sensor_error"] = -100  # no numbers when the read fails
            return reading
        temperature = round(self.temperature + random.uniform(-0.2, 0.2), 2)
        humidity = round(self.humidity + random.uniform(-0.5, 0.5), 2)
        alert = (1 if temperature > 32 else 0) | (2 if humidity > 80 else 0)
        reading.update(temperature=temperature, humidity=humidity, alert=alert)
        self.last_valid, self.sample = time.monotonic(), reading
        return reading

    def led(self):
        """The colour node 1's RGB LED would show."""
        if not self.sensor_ok:
            return "yellow"
        alert = (1 if self.temperature > 32 else 0) | (2 if self.humidity > 80 else 0)
        return ("green", "red", "blue", "purple")[alert]

    def relay_reading(self):
        """Approximate Node 2 safety; radio/GPIO/NVS are NOT simulated."""
        now = time.monotonic()
        stale = now-(self.last_valid if self.last_valid is not None else self.started) >= 10
        if self.sample and not stale:
            t, h = self.sample['temperature'], self.sample['humidity']
            if t > self.settings['temperature_on']: self.hot = True
            elif t < self.settings['temperature_off']: self.hot = False
            if h > self.settings['humidity_on']: self.humid = True
            elif h < self.settings['humidity_off']: self.humid = False
        result = dict(lease=f"{self.boot_id}-{int((now-self.started)//5):08x}", simulated=True,
                      config_revision=self.settings['revision'], storage_ok=True, gpio_enabled=False,
                      sensor_available=self.sample is not None, sensor_stale=stale)
        result.update({k:v for k,v in self.settings.items() if k != 'revision'})
        for channel in range(1,5):
            key = f'ch{channel}'
            locked = (stale or self.hot) if channel == 1 else (stale or self.humid) if channel == 3 else False
            self.relays[key] = self.requested[key] or locked
            result.update({key:self.relays[key], key+'_locked':locked,
                           key+'_reason': 'sensor_stale' if locked and stale else
                               'temperature_protection' if locked and channel == 1 else
                               'humidity_protection' if locked else 'requested_on' if self.requested[key] else 'requested_off'})
            if channel in self.metadata:
                cid, source = self.metadata[channel]
                result.update({key+'_command_id':cid, key+'_source':source})
        return result

    def handle_command(self, payload):
        """Apply a setRelay command and return the response, or None if unreadable."""
        try:
            message = json.loads(payload)
            request_id = message["id"]
        except (ValueError, KeyError, TypeError):
            return None

        if not isinstance(message, dict):
            return None
        params, method, cid = message.get('params'), message.get('method'), message.get('command_id')
        result = dict(id=request_id, command_id=cid, success=False, reason='invalid_command')
        self.relay_reading()
        if type(request_id) is not int or not 0 <= request_id <= 2147483647 or not isinstance(cid,str) or not 0<len(cid)<64 or not valid_command(method,params):
            return {**result, **self.relays}
        counter = int((time.monotonic()-self.started)//5)
        leases = {f'{self.boot_id}-{n:08x}' for n in (counter,counter-1) if n>=0}
        if message.get('lease') not in leases:
            result['reason']='expired_or_unknown_lease'
            return {**result, **self.relays}
        fingerprint = json.dumps([method,params,message.get('source','mqtt_manual')],sort_keys=True)
        if cid in self.history:
            previous, cached = self.history[cid]
            if previous != fingerprint:
                result['reason']='command_id_conflict'
                return {**result,**self.relays}
            return {**cached, 'id':request_id, 'replayed':True, **self.relays}
        if method == 'setSafetyConfig':
            if params['revision'] != self.settings['revision']:
                result['reason']='revision_conflict'
            elif params['revision'] == 2**32-1:
                result['reason']='revision_exhausted'
            else:
                self.settings={**params,'revision':params['revision']+1}
                result.update(success=True,reason='applied')
        else:
            channel,state=params['channel'],params['state']
            snapshot=self.relay_reading()
            if not state and snapshot[f'ch{channel}_locked']:
                result['reason']=snapshot[f'ch{channel}_reason']
            elif not state and self.sample is None and channel in (1,3):
                result['reason']='sensor_unknown'
            else:
                self.requested[f'ch{channel}']=state
                self.metadata[channel]=(cid,message.get('source','mqtt_manual'))
                result.update(success=True,reason='applied')
        self.relay_reading()
        result.update(self.relays,config_revision=self.settings['revision'])
        self.history[cid]=(fingerprint,dict(result))
        while len(self.history)>16:
            del self.history[next(iter(self.history))]
        return result

    def handle_input(self, line):
        """Apply a typed command such as 't 35' or 'h 85'. Return False to quit."""
        parts = line.split()
        if parts == ["q"]:
            return False
        if parts == ["x"]:
            self.sensor_ok = not self.sensor_ok
            print(f"sensor {'ok' if self.sensor_ok else 'failed'}, LED {self.led()}")
            return True
        if parts == ["i"]:
            self.intruder = not self.intruder
            self.people = int(self.intruder)
            print("person in view" if self.intruder else "room empty")
            return True
        if len(parts) == 2 and parts[0] == "n":
            try:
                count = int(parts[1])
                if not 0 <= count <= 1000: raise ValueError()
                self.people = count
            except ValueError:
                print('n requires an integer 0..1000')
            return True
        if len(parts) == 2 and parts[0] in ("t", "h"):
            try:
                value = float(parts[1])
                if not math.isfinite(value) or not (-39<=value<=79 if parts[0]=='t' else 1<=value<=99):
                    raise ValueError()
            except ValueError:
                print("not a number")
                return True
            if parts[0] == "t":
                self.temperature = value
            else:
                self.humidity = value
            print(f"LED {self.led()}")
            return True
        print("commands: t <temperature>, h <humidity>, n <people>, x (sensor fail), i (person), q")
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
        with nodes.lock:
            response = nodes.handle_command(message.payload)
            snapshot = nodes.relay_reading()
        if response is None:
            print(f"ignored command: {message.payload!r}")
            return
        response["command_id"] = json.loads(message.payload).get("command_id")
        client.publish(RESPONSE_TOPIC, json.dumps(response))
        client.publish(RELAY_TOPIC, json.dumps(snapshot))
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
        last_sensor = -100
        while not stop.is_set():
            with nodes.lock:
                if time.monotonic()-last_sensor >= args.interval:
                    client.publish(ENV_TOPIC, json.dumps(nodes.env_reading()))
                    last_sensor=time.monotonic()
                client.publish(RELAY_TOPIC, json.dumps(nodes.relay_reading()))
                client.publish(VISION_TOPIC, json.dumps({"people_count":nodes.people}))
            stop.wait(0.5)

    publisher = threading.Thread(target=publish_loop, daemon=True)
    publisher.start()

    try:
        while True:
            line=input()
            with nodes.lock:
                if not nodes.handle_input(line): break
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        stop.set()
        publisher.join()
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()
