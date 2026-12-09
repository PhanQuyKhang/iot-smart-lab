"""Real Mosquitto + HTTP + mock relay. Uses a private ephemeral loopback broker."""
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import unittest
import paho.mqtt.client as mqtt
from fastapi.testclient import TestClient
from gateway.bootstrap import create_app
from gateway.config import Settings
from gateway.mock_nodes import MockNodes

BROKER = shutil.which("mosquitto") or str(Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "mosquitto/mosquitto.exe")


@unittest.skipUnless(Path(BROKER).is_file(), "Mosquitto executable not installed")
class MqttIntegrationTest(unittest.TestCase):
    def test_http_mqtt_ack_cloud_rpc_and_broker_loss(self):
        with tempfile.TemporaryDirectory() as directory:
            with socket.socket() as reserved:
                reserved.bind(("127.0.0.1", 0))
                port = reserved.getsockname()[1]
            conf = Path(directory)/"mosquitto.conf"
            conf.write_text(f"listener {port} 127.0.0.1\nallow_anonymous true\npersistence false\n")
            broker = subprocess.Popen([BROKER,"-c",str(conf)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                      creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="test-mock-and-cloud")
            nodes, messages = MockNodes(), []
            done = threading.Event()

            def eventually(predicate, timeout=8):
                deadline=time.monotonic()+timeout
                while time.monotonic()<deadline:
                    if predicate(): return
                    time.sleep(.05)
                self.fail("Timed out waiting for MQTT integration condition")

            def message(c,u,m):
                data=json.loads(m.payload)
                messages.append((m.topic,data))
                if m.topic=="lab/relay_controller/command":
                    with nodes.lock:
                        result=nodes.handle_command(m.payload)
                        c.publish("lab/relay_controller/response",json.dumps(result))
                        c.publish("lab/relay_controller/telemetry",json.dumps(nodes.relay_reading()))

            def publisher():
                while not done.wait(.25):
                    with nodes.lock:
                        client.publish("lab/env_sensor/telemetry",json.dumps(nodes.env_reading()))
                        client.publish("lab/relay_controller/telemetry",json.dumps(nodes.relay_reading()))
                        client.publish("lab/vision_ai/telemetry",json.dumps({"people_count":0}))

            thread=None
            try:
                def listening():
                    try:
                        with socket.create_connection(("127.0.0.1",port),timeout=.1): return True
                    except OSError: return False
                eventually(listening)
                client.on_message=message
                client.on_connect=lambda c,u,f,r,p: c.subscribe([("lab/relay_controller/command",1),
                    ("v1/gateway/telemetry",0),("v1/gateway/rpc",1)])
                client.connect("127.0.0.1",port); client.loop_start()
                config=Settings(local_mqtt={"host":"127.0.0.1","port":port},
                                coreiot={"enabled":True,"host":"127.0.0.1","port":port,"access_token":"fake-test-token"},
                                vision={"enabled":False,"simulation":True}, storage={"directory":directory})
                app=create_app(config)
                with TestClient(app) as http:
                    eventually(lambda: app.state.gateway.local_connected and app.state.gateway.cloud_connected)
                    thread=threading.Thread(target=publisher,daemon=True); thread.start()
                    eventually(lambda: http.get('/api/state').json()['relay']['fresh'])
                    response=http.post('/api/relays/2',json={"state":True})
                    self.assertEqual(response.status_code,202)
                    cid=response.json()['command_id']
                    eventually(lambda: http.get('/api/commands/'+cid).json()['status']=='succeeded')
                    self.assertTrue(http.get('/api/state').json()['relay']['ch2'])
                    client.publish("v1/gateway/rpc",json.dumps({"device":"relay_controller","data":{
                        "id":44,"method":"setRelay","params":{"channel":2,"state":False}}}))
                    eventually(lambda:any(t=="v1/gateway/rpc" and m.get('id')==44 and m.get('data',{}).get('success') for t,m in messages))
                    eventually(lambda:any(t=="v1/gateway/telemetry" and 'env_sensor' in m for t,m in messages))
                    self.assertFalse(nodes.relays['ch2'])
                    broker.terminate(); broker.wait(timeout=5)
                    eventually(lambda:not http.get('/api/health').json()['local_mqtt'])
                    self.assertEqual(http.post('/api/relays/2',json={"state":True}).status_code,503)
                    self.assertEqual(http.get('/').status_code,200)
            finally:
                done.set()
                if thread: thread.join(timeout=2)
                client.disconnect(); client.loop_stop()
                if broker.poll() is None:
                    broker.terminate(); broker.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()
