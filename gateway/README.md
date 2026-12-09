# Laptop gateway

The gateway is one Python process: MQTT transport, shared control service, fan state
machine, YOLO capture/inference workers, SQLite event journal, and FastAPI/local web.
Node 2 remains the final authority for relay safety. No cloud server deployment is needed.

The code follows a modular monolith with domain, application, infrastructure and
presentation layers. Concrete adapters are wired only in `bootstrap.py`.
See [architecture and module boundaries](../docs/GATEWAY_ARCHITECTURE.md).

## Run without hardware

Run these commands from the repository root. Python 3.12+ is recommended; this change
was also checked on Python 3.14. The lightweight demo does not need Torch or a camera.

```powershell
.venv\Scripts\python -m pip install -r gateway/requirements-dev.txt
```

Start Mosquitto in terminal 1, unless a broker already listens on port 1883:

```powershell
& "C:\Program Files\mosquitto\mosquitto.exe" -v
```

Terminal 2:

```powershell
.venv\Scripts\python -m gateway.main --config gateway/config.demo.yaml
```

Terminal 3:

```powershell
.venv\Scripts\python -m gateway.mock_nodes
```

Open <http://127.0.0.1:8000>. The demo uses simulated counts instead of camera images;
the camera panel has no image in this mode. CoreIOT is disabled explicitly.

Mock commands: `t 31` temperature, `h 85` humidity, `n 4` people, `i` toggle one
person, `x` toggle failed sensor, `q` quit. Counts publish every 0.5 s; the gateway
uses one result per completed second, then the median of three seconds. Sensor
readings publish every 2 s. The mock approximates safety hysteresis, 10 s sensor
timeout, command IDs, leases and revision checking. Its settings/cache are RAM only;
it does not emulate radio, NVS, electrical contacts or a real fan.

Suggested checks:

- Set `t 27`, `n 1`; wait about 35 s for the baseline to initialize.
- Set `t 29`, `n 4`; after smoothing and **60 continuous seconds**, crowd cooling turns ON.
- At `t 24`, the same increase does not activate crowd cooling. At `t 31`, heat cooling turns ON immediately.
- Reduce temperature below 27 or people near the frozen baseline for 60 s; automatic
  OFF also waits until both H/C are clear, inputs are fresh and the 120 s ON minimum has elapsed.
- Send a manual relay command. It holds until the next change in combined demand F;
  changing H while C still holds F ON does not cancel the manual hold.
- Set `t 35`; OFF is rejected by Node 2 protection. A timeout means outcome unknown,
  so inspect the displayed state instead of assuming the load is OFF.
- Enable Armed, wait 15 s, then `n 1` for more than 2 s. An intrusion event latches
  and CH4 is requested ON. Acknowledge clears it; the same continuous presence does
  not trigger repeatedly. Normal/disarm and acknowledgement are separate actions.

## Camera and real devices

```powershell
.venv\Scripts\python -m pip install -r gateway/requirements-vision.txt
Copy-Item gateway/config.yaml.example gateway/config.yaml
.venv\Scripts\python -m gateway.main --check-config
.venv\Scripts\python -m gateway.main
```

Only copy the example if you do not already have a private config. Keep existing
tokens/passwords. Existing older configs need `coreiot.enabled: true` to reconnect
to the cloud; cloud connections are disabled by default.

Set `vision.video_source: 0` for a webcam or a local MP4 path. All file paths are
relative to the YAML file. `vision.model: yolo11s.pt` downloads the pretrained
weights on first use; subsequent runs can work offline. Person class is COCO class 0.
`device: cpu` is the default. An exported OpenVINO model directory can also be used
after installing the corresponding Ultralytics export/runtime dependencies.

The capture worker keeps only the latest frame; inference timestamps refer to
capture, not completion. Results older than 3 s are discarded. File playback follows
its FPS and optionally loops. A loop boundary invalidates the baseline/timers; use
a sufficiently long clip for the 30/60 s crowd scenario. A camera failure is unknown,
never zero people. The controller requires a NEW result in each one-second window;
slow inference can therefore interrupt crowd confirmation even while the last image
is still less than 3 s old. Counts cover the camera view, not unseen parts of the room.

Use only one gateway process/worker per lab. `--reload` and multiple Uvicorn workers
would create competing MQTT/control loops. Camera/MQTT errors do not stop the local
web. Check `/api/health` for separate connection, freshness and worker-error flags.

Node 1 and Node 2 must point to the laptop broker on the LAN. For access from another
device set `web.host: 0.0.0.0` and a password of at least 8 characters; then use the
laptop LAN IP and HTTP Basic login. Password can come from `GATEWAY_WEB_PASSWORD`.
MQTT credentials use `local_mqtt.username/password` or `LOCAL_MQTT_PASSWORD`.
Enable broker authentication/ACLs before sharing the LAN. Device lease tokens are
freshness checks, not credentials. Use TLS or a trusted private LAN for transport.

Node 2 must run the updated firmware for per-channel command source/ID telemetry.
Old firmware cannot identify commands made through its own web page. Exact board
GPIO/polarity are still unknown; compile-check builds are not a hardware demo.

## CoreIOT

Set `coreiot.enabled: true`, host/port and the **Gateway device** access token
(`COREIOT_TOKEN` can supply it). Use `tls: true` with the server's TLS port if available.
The gateway announces `env_sensor`, `relay_controller`, `vision_ai`, sends current
telemetry and accepts child-device RPCs. The exported alerts-only RuleChain remains
responsible for alarm/email. Import/configure it as described in the root README;
disable old fan automation so that it does not compete with the local controller.

Environment telemetry includes `armed` and a latched `environment_alarm`. The latch
sets when T>32 or RH>80 and clears only when T<30 AND RH<75. Mode changes republish
a fresh valid reading to allow alarm severity escalation. Alarm thresholds are fixed
cloud/demo policy; editing relay safety thresholds does not edit this policy.
Cloud RPC: relay `setRelay`, `setSafetyConfig`; vision `setArmed`, `ackAlarm`.
Cloud disconnect drops telemetry; there is no durable offline backlog/outbox.
No real CoreIOT session or email delivery is exercised by the automated tests.

## HTTP API

All endpoints use the same service as MQTT. Basic auth, when configured, also protects
images, static assets and schema. Mutations require JSON; cross-origin browser requests
are refused. Interactive controls show the relay result, not merely HTTP acceptance.

| Method and path | Purpose |
|---|---|
| `GET /api/health`, `/api/state` | Worker/connection health and latest state with freshness |
| `POST /api/relays/{1..4}` | `{"state":true}`; returns 202 + command ID |
| `GET /api/commands/{id}` | Pending / succeeded / failed and Node 2 reason |
| `POST /api/safety-config` | Revision + all four relay thresholds; optimistic revision check |
| `POST /api/mode` | `{"armed":true}` starts 15 s countdown; false disarms |
| `POST /api/alarms/ack` | JSON `{}` acknowledges intrusion; CH4 OFF remains subject to ACK |
| `GET /api/events` | `kind`, `after`/`before` Unix seconds, `limit` 1..200, `offset` |
| `GET /api/snapshots/{name}` | Event JPEG |
| `GET /api/camera/frame.jpg`, `/api/camera/stream` | Fresh annotated JPEG / MJPEG |
| `GET /api/openapi.json` | Full API schema, available without Internet |

SQLite stores only events, metadata and snapshot references. No telemetry/video history
is stored locally. Data defaults to `gateway/data`; demo uses `gateway/data-demo`.
Events/snapshots are pruned by age (30 days) and count (10,000). These folders are
ignored by Git. Arming mode, timers and manual holds are RAM state: restart returns
to Normal, reads physical state again and initializes control only from valid inputs.
An observed ON after reconnect starts a conservative 120 s wait before automatic OFF.

Commands use fresh device leases, unique IDs and correlated application ACKs. A
channel allows only one in-flight request. There are at most 32 pending commands,
256 recent HTTP command records, and bounded cloud deduplication caches. Exact applied-command metadata plus matching output telemetry can also confirm a
lost ACK. ACK timeout is 12 s; cloud/widget timeout should exceed it (e.g. 15 s). Automatic requests retry
at most three times per target/protection context, at least 5 s apart, using new IDs
after inspecting state. A lock release, real demand transition or reconnect can
start a new context; a manual hold persists through retries/reconnects.

The transport intentionally publishes control at QoS 0 with an application ACK,
so Paho does not queue/replay old control packets after reconnect. No command is
retained or published when disconnected. A race with disconnect still has an
unknown result until telemetry/ACK arrives. This is not durable exactly-once delivery.

## Verification

```powershell
.venv\Scripts\python -m unittest discover -s gateway/tests -v
```

Includes virtual-clock H/C/timer/freshness tests, API/auth/storage tests, and a real
Mosquitto integration test on an isolated loopback port (skipped if Mosquitto is absent).
Real hardware, wireless loss, room-camera accuracy and live CoreIOT/email still need
acceptance testing. Tests do not open your webcam or send real emails.

Optional real video/inference check after weights are downloaded (no webcam):

```powershell
$env:GATEWAY_TEST_VISION = "1"
.venv\Scripts\python -m unittest discover -s gateway/tests -p test_vision_optional.py -v
Remove-Item Env:GATEWAY_TEST_VISION
```
