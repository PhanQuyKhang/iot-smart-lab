# Node 2: four-relay controller (YD-ESP32-C3-4IN4OUT)

Implements ESP-NOW sensor reception, always-active temperature/humidity protection,
MQTT commands/state, persistent user thresholds and an authenticated local web page.
It receives raw sensor readings from YoloUNO; camera decisions and cloud rules arrive
as ON/OFF requests through the gateway. It does not process camera frames/counts.

**Verified board: YD-ESP32-C3-4IN4OUT (see below). Other relay boards need their
own GPIO and active-level check.**

## YD-ESP32-C3-4IN4OUT (build env `relay_c3`)

| Item | Value |
|---|---|
| Chip | ESP32-C3 |
| Relays CH1..CH4 | GPIO 4, 5, 6, 7, active HIGH |
| Upload and serial | on-board CH340 |
| Relay power | 9-24 V DC on the barrel jack (12 V adapter tested) |

USB alone runs the ESP32-C3 but the relays and OUT LEDs stay off. Do not connect
mains to the board for this project.

Copy `secrets.example.h` to `secrets.h`, set the values above, your network and
the Node 1 MAC, then from this directory:

```powershell
pio run -e relay_c3 -t upload
```

Checked on hardware on 2026-12-10: ESP-NOW reception from the YoloUNO, MQTT
telemetry, relay control from the gateway web, temperature protection, and CH1/CH3
forced ON when the DHT20 is unplugged. The board web page, threshold persistence,
latency and packet loss are not yet checked.

Validation on 2026-12-09: `compile_check` and `hardware_path_check` builds passed;
controller/protocol host executables and four gateway unit tests passed. Embedded
JavaScript syntax and an isolated Mosquitto gateway smoke test passed (relay was a
test double). A hardware build without private wiring config was rejected as intended.

## Build profiles and wiring guard

The default hardware target is the YD-ESP32-C3-4IN4OUT (`relay_c3`). An ESP32-S3
DevKitC-1 profile (`relay_s3`) remains for other boards; confirm its chip, flash,
upload interface and schematic first. This is not a Yolo:Bit build and does not claim
compatibility with every product sold as an ESP32 relay.

| Environment | Purpose |
|---|---|
| `compile_check` | Builds with examples; ALL relay GPIO writes disabled |
| `hardware_path_check` | Compiles real GPIO validation/writer with invalid placeholders; if uploaded accidentally, stops before GPIO initialization |
| `relay_c3` | Default hardware profile for YD-ESP32-C3-4IN4OUT; requires private `secrets.h` with verified wiring |
| `relay_s3` | Optional ESP32-S3 profile for another board; requires its own verified wiring |

From this directory:

```powershell
pio run -e compile_check -e hardware_path_check
```

Do not upload either check profile. To prepare a real board (for the YD-ESP32-C3-4IN4OUT use the values in its section above):

1. Read the schematic/model. Identify four output pins and each relay's active-high
   or active-low level, supply voltage, load rating and default state at reset.
2. Copy `secrets.example.h` to `secrets.h`. Set pins/polarities, then set
   `RELAY_WIRING_CONFIRMED` to 1 only after checking them. Template pins are -1;
   there is deliberately no guessed pinout.
3. Set the YoloUNO station MAC in `NODE1_MAC` (from Node 1 serial log), the same
   fixed 2.4 GHz channel as Node 1/router, broker LAN IPv4 and optional MQTT login.
4. Set a non-default web admin password of at least eight characters. Real startup
   refuses an empty/multicast/zero sender MAC or invalid/duplicate/reserved GPIOs.
   Conservative GPIO exclusions include USB, strapping and S3 flash/PSRAM pins.
5. With loads disconnected, build/upload `relay_c3` (or `relay_s3` for an S3 board), verify OFF polarity/defaults
   and protection with indicators/meters before connecting low-voltage demo loads.

```powershell
pio run -e relay_c3
pio run -e relay_c3 -t upload
pio device monitor -b 115200
```

Use proper board/load supplies; a relay switches power, it does not supply the load.
Firmware cannot guarantee the electrical reset/boot state of an unknown board.
The example pins and wiring-confirmation flag intentionally prevent a real build.

## Control behaviour

| Channel | Load | Always-active protection |
|---|---|---|
| CH1 | Fan | ON above 32 C; unlock below 30 C |
| CH2 | Room light | Requested ON/OFF |
| CH3 | Dehumidifier / labelled demo indicator | ON above 80% RH; unlock below 75% RH |
| CH4 | Alarm light | Requested ON/OFF (e.g. gateway AI event) |

- Outputs start OFF. Before any reading, OFF requests for CH1/CH3 return
  `sensor_unknown`. After 10s without a valid reading (also from boot), CH1/CH3
  are forced ON. CH2/CH4 are unaffected by sensor loss.
- Protection is evaluated on every control-loop iteration, every sample and every
  command. OFF is refused while a safety lock is active; it is not queued for later.
- Equality/in-between thresholds holds the previous protection lock (hysteresis).
  Unlocking removes forced ON; a previously accepted ON request can still hold the
  output ON. During cloud outage a former cloud ON request can therefore remain
  ON until a new allowed OFF request arrives.
- Sensor validation checks MAC, 14-byte v1 packet, version, ranges, finite values
  and sequence. Duplicate/out-of-order packets do not refresh freshness. Lower
  sequence is accepted after timeout to recover a rebooted v1 Node 1. Radio v1
  lacks boot identity/encryption: this is not replay-proof authentication.
- Missing MQTT/gateway does not by itself turn all channels ON. Safety depends on
  direct ESP-NOW readings; existing requested states remain until changed.
- Relay output state means the GPIO command that was applied, not measured contact
  closure or proof that a physical fan is rotating.

The missing-sensor ON policy is for the agreed low-voltage demo. Reassess it and
minimum run/rest requirements before controlling an actual compressor/dehumidifier.

## Runtime structure

| File | Responsibility |
|---|---|
| `include/controller.h` | Hardware-free priority/hysteresis/freshness state machine and command leases |
| `src/main.cpp` | Single owner of controller/GPIO; NVS configuration; bounded command-result cache |
| `src/protocol.cpp` | Strict JSON validation and actual-state/result serialization |
| `src/communication.cpp` | ESP-NOW callback, Wi-Fi/MQTT task and HTTP UI |
| `include/config.h` | Private configuration and real-build guard |
| `../common/env_packet.h` | Shared sensor wire format, unchanged from Node 1 |

Callbacks enqueue bounded messages; only the control loop applies GPIO states.
MQTT/TCP/HTTP connection waits run in a separate task. This does not eliminate
shared-radio/flash stalls; measure actual response latency, including NVS writes.
A radio initialization failure leaves the control loop running to enforce sensor
expiry. If only the communication task fails, local ESP-NOW protection continues.
No SoftAP fallback, OTA, camera processing or scheduled operation is included.

## User threshold configuration

Open `http://<relay-LAN-IP>/` and authenticate. The page shows last readings, stale
status, four output states/reasons, controls, current thresholds and storage health.
It has one admin form for the relay's safety settings. The UI does not change
YoloUNO LED thresholds or the cloud fan RuleChain.

All four thresholds must be submitted with the current revision:

```json
{"id":2,"command_id":"unique-config-id","lease":"TOKEN_FROM_STATE","method":"setSafetyConfig","params":{"revision":0,"temperature_on":34,"temperature_off":31,"humidity_on":82,"humidity_off":76}}
```

Temperature ON 20?50 C, OFF 10?49 C with gap >=1 C; humidity ON 40?95%, OFF
20?94% with gap >=2%. Non-finite/string/boolean/missing/inverted thresholds are
rejected. Valid changes write one versioned NVS value before application/revision
increment. Storage failure leaves active configuration unchanged. Stored invalid
configuration is reported and edits disabled, while defaults keep protection active.

The HTTP API is `/api/state`, `POST /api/command`, and
`/api/result?command_id=...`. POST JSON needs `X-Relay-Lease` matching its payload.
HTTP 202 only confirms queueing; the UI polls the actual command result.
Authentication is HTTP Basic over a private demo LAN, not HTTPS/public hosting.
Use MQTT accounts/ACLs to restrict command publishing when enabling broker auth.

## Freshness, duplicates and gateway compatibility

See [INTERFACE.md](../../docs/INTERFACE.md) for complete topics/envelopes.

Node 2 issues a freshness token every ~5s; each expires within 10s on its own clock.
Commands/config edits need `command_id` plus a valid `lease`. This avoids comparing
unsynchronized laptop and board clocks and refuses old-boot/expired MQTT commands.
It is not authentication and does not establish when the original cloud rule was
calculated. Sensor protection is still checked at execution regardless of the token.

The updated Python gateway adds this envelope to existing `setRelay` CoreIOT RPCs,
requires recent relay telemetry, and forwards rejection reasons/current states.
Set a cloud/widget RPC timeout around 15s; gateway acknowledgement timeout is 12s.
`setSafetyConfig` can also be sent as a CoreIOT RPC with the params above; no custom
cloud settings widget has been authored in this change.

Node 2 remembers 16 command outcomes in RAM; duplicate same-ID/same-payload requests
return the previous outcome with `replayed:true` and current output states, without
reapplying the action. Different payload under an existing ID is refused. Cache and
lease windows are bounded, not durable exactly-once processing. Never retain command
messages. An absent response does not prove the action failed: inspect state.

Telemetry goes out every 2s and after responses. Both telemetry and responses are
QoS 0 (PubSubClient); status has a retained online value and offline Last Will.
No offline history is buffered. The Python mock now approximates handshake, safety hysteresis/timeout and revision checks, but
still does not simulate safety, NVS, HTTP or radio receipt.

The last sensor values in relay telemetry are diagnostic fields on `relay_controller`,
with age/stale flags. Node 2 never republishes them to `lab/env_sensor/telemetry`;
the authoritative environment stream still comes directly from YoloUNO.

## Host tests

With a host C++ compiler, run from this directory after PlatformIO fetched ArduinoJson:

```powershell
New-Item -ItemType Directory -Force .pio/host-tests | Out-Null
g++ -std=c++11 -Wall -Wextra -Werror -Iinclude -I../common tests/test_controller.cpp -o .pio/host-tests/controller.exe
./.pio/host-tests/controller.exe
g++ -std=c++11 -Wall -Wextra -Werror -Iinclude -I../common -I.pio/libdeps/compile_check/ArduinoJson/src tests/test_protocol.cpp src/protocol.cpp -o .pio/host-tests/protocol.exe
./.pio/host-tests/protocol.exe
```

From repository root:

```powershell
python -m unittest discover -s gateway/tests -v
```

Tests exercise priority, startup/timeout, equality/hysteresis, duplicate/reordered/bad
samples, reboot recovery, uptime/sequence rollover, settings validation, leases,
JSON field types, response state and gateway RPC correlation/deduplication/timeouts.
They do not prove NVS power-loss recovery, GPIO polarity, RF delivery or physical timing.

## Hardware acceptance (pending exact board)

1. Verify model, flash size, pins/polarities, supply and sender MAC; start without loads.
2. Receive YoloUNO samples and confirm sequence/values/age; send from a wrong MAC
   and verify it cannot refresh the sensor timer.
3. Test hot/humid protection while cloud/web send OFF. Confirm state/reason on all
   interfaces. Lower values through OFF thresholds and inspect requested-state behaviour.
4. Remove sensor or power off YoloUNO; after 10s CH1/CH3 must be ON, CH2/CH4 unchanged.
   Restore sensor; verify recovery and reboot sequence handling.
5. Change thresholds, restart board and verify persistence. Try wrong revision,
   invalid/incomplete values and repeated commands; no partial changes should occur.
6. Stop gateway/broker, then separately cut WAN or router power. Local protection
   must keep running; measure RF gaps during router recovery.
7. Replay an expired/old-boot command and duplicate IDs; verify rejection/no re-actuation.
8. Test UI authentication, rejected OFF, queued-versus-applied results and reconnect.
9. Measure sample-receipt-to-output latency (<500ms target) under MQTT/web traffic
   and configuration writes. Confirm actual contact/load behaviour separately.

Dependencies: pinned Arduino ESP32 core/Preferences/WebServer (Espressif),
PubSubClient 2.8 and ArduinoJson 6.21.5. The radio protocol follows
[Espressif's ESP-NOW API](https://docs.espressif.com/projects/esp-idf/en/v4.4.7/esp32s3/api-reference/network/esp_now.html).

## Gateway command origin metadata

Commands can include `source` (1..23 bytes), default `mqtt_manual`. HTTP commands
are tagged `relay_web` by the board; the gateway uses `gateway_auto`, `local_web`
or `coreiot`. Successful setRelay commands update `ch1_command_id`/`ch1_source`,
etc., in telemetry, including requests that leave an output unchanged. Safety
changes do not overwrite these fields. This lets the gateway retain manual intent
until a real combined cooling-demand transition. Source labels are not credentials;
MQTT ACL/authentication are still required. The gateway can also correlate exact
applied-command metadata with current outputs if the separate ACK was lost.

The telemetry JSON buffer is enlarged for these per-channel fields. No GPIO mapping
was inferred or enabled as part of gateway integration. See [gateway guide](../../gateway/README.md).
