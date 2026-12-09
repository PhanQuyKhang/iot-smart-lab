# Node 1: YoloUNO + DHT20

Implements the revised two-path sensor node:

```text
DHT20 -> YoloUNO -> Wi-Fi/MQTT -> Mosquitto on laptop -> Python gateway -> CoreIOT
                 -> ESP-NOW   -> Node 2 (relay protection)
```

Every 2 seconds the firmware reads/validates DHT20, updates its RGB LED, and sends
one valid measurement over both transports. It does not control relays or call
CoreIOT directly. Sensor errors are published over MQTT without numeric readings;
no invalid ESP-NOW packet is sent, allowing Node 2 to detect stale data.

**Hardware operation has not been verified.** Building is separate from testing
sensor wiring, radio delivery, MQTT access and reconnect on the actual boards.

Validation on 2026-12-09: PlatformIO `compile_check` built successfully for the
pinned ESP32-S3 target; host C++ contract tests passed, and generated telemetry
was parsed as JSON against the documented payloads. No board was flashed.

## Modules

| File | Responsibility |
|---|---|
| `src/main.cpp` | Initialization and periodic sampling/distribution |
| `src/sensor.cpp` | DHT20 library, CRC/conversion errors, range/status validation |
| `src/indicator.cpp` | NeoPixel colours |
| `src/espnow.cpp` | Fixed-channel ESP-NOW broadcast |
| `src/network.cpp` | Wi-Fi recovery and MQTT in a separate FreeRTOS task |
| `include/config.h` | Pins, intervals, LED thresholds and MQTT topics |
| `include/sample.h` | Reading validation and telemetry serialization |
| `../common/env_packet.h` | Shared, size-checked v1 ESP-NOW wire structure |

A one-element queue holds only the latest sample. MQTT connect/read/write waits
run separately from the sensor/ESP-NOW loop. Publish retries never create an
unbounded history; samples older than 4 seconds are dropped. Broker outages do
not stop the sampling task. Wi-Fi and ESP-NOW still share one radio, so software
task isolation does not guarantee uninterrupted RF delivery during association.

## Configure

1. Check your exact YoloUNO revision. Current defaults in `include/config.h`:
   SDA **11**, SCL **12**, NeoPixel **45**. Plug DHT20 into the I2C Grove port.
   The generic ESP32-S3 DevKitC build target is used with explicit pins; it is
   not a claim that every DevKitC board has the same wiring/flash as YoloUNO.
2. Copy `secrets.example.h` to `secrets.h` in this folder and fill it in.
   Do not commit the copy. Existing templates without MQTT auth macros still build.
3. Set router **2.4 GHz** to a fixed channel and use it for `WIFI_CHANNEL` on
   both boards. Disable automatic channel changes for the demo.
4. `MQTT_HOST` must be the laptop's numeric LAN IPv4 address, not `localhost`,
   a hostname or the CoreIOT server. Set the matching broker username/password
   if enabled. Firmware uses local MQTT over TCP, not TLS.
5. Configure Mosquitto to listen on the LAN, allow client-to-client communication
   on the router, and allow TCP 1883 on the laptop's private demo network.
   An authenticated broker example (adjust the password-file location):

   ```conf
   listener 1883 0.0.0.0
   allow_anonymous false
   password_file C:/mosquitto-config/passwords
   ```

   Create the password file using `mosquitto_passwd`, and set the same account in
   `secrets.h`. `gateway/main.py` and `mock_nodes.py` currently do not configure
   MQTT authentication; add matching client credentials there before running the
   full authenticated stack. For a temporary isolated demo broker, anonymous
   access can be enabled explicitly with empty firmware credentials instead.

## Build and upload

Install PlatformIO (VS Code extension or CLI). From this folder:

```powershell
pio run -e yolouno
pio run -e yolouno -t upload
pio device monitor -b 115200
```

From the repository root, use `--project-dir firmware/node1_yolouno_env`.
The first build downloads pinned platform/libraries. There is no startup wait
for a serial monitor, so standalone power-up continues without a laptop USB console.

For a compile-only check without private configuration:

```powershell
pio run -e compile_check
```

This environment intentionally compiles with placeholder credentials, ignores any
real `secrets.h`, and is **not** the environment to upload for a real demo.

Host contract tests (from this folder, with a C++11-or-newer host compiler):

```powershell
New-Item -ItemType Directory -Force .pio/host-tests | Out-Null
g++ -std=c++11 -Iinclude -I../common tests/test_sample.cpp -o .pio/host-tests/test_sample.exe
./.pio/host-tests/test_sample.exe
```

They check sensor bounds/non-finite values, exact packet bytes, sample expiration
including uptime rollover, telemetry IDs, error payloads and buffer truncation.
Outputs are under the ignored `.pio/` directory. These tests do not simulate the
radio, I2C device or FreeRTOS scheduler.

## Transport details

See [the interface definition](../../docs/INTERFACE.md). The MQTT topic stays
`lab/env_sensor/telemetry`, compatible with the current Python gateway. Valid
messages include temperature, humidity, alert, sequence, a per-boot sample ID,
board uptime and age at publish. Uptime is not a synchronized wall-clock timestamp.
PubSubClient publishes telemetry at QoS 0 without retention. Latest fresh data
is sent again after reconnect, so consumers should use sample IDs for deduplication.
No sensor history is persisted on the board.

`lab/env_sensor/status` carries retained `online` and a Last Will `offline`;
current gateway code does not yet forward this status topic to CoreIOT. Last Will
is delayed by broker detection and does not prove whether DHT20 is healthy;
check `sensor_ok` and reading freshness separately.

ESP-NOW uses unencrypted broadcast and the existing **14-byte version 1** packet.
Only the sequence is shared with MQTT on this binary path; it resets on reboot.
Sender identity is available from the ESP-NOW source MAC. The future Node 2 must
validate sender/packet/ranges and handle reboot plus stale readings. Serial
`queued=yes` means the send was accepted, not that Node 2 received it.

## Reconnect behaviour

- Start the Wi-Fi radio on the configured channel before initializing ESP-NOW.
- Look for the configured SSID on that channel only, then associate using its
  BSSID/channel. Refuse a connected AP on a different channel.
- Disable automatic reconnect. Bound an association attempt to 8 seconds, restore
  the fixed channel after failure, and wait 30 seconds between attempts.
- Keep the radio enabled when the router is absent. MQTT reconnect attempts are
  spaced by 5 seconds and have bounded TCP/MQTT waits in the network task.
- Measure actual ESP-NOW gaps during router loss/recovery. A fixed channel and
  separate tasks reduce interference; they do not make radio delivery guaranteed.

## LED

| Colour | Meaning |
|---|---|
| Green | Valid reading, below both thresholds |
| Red | Temperature above 32 C |
| Blue | Humidity above 80% |
| Purple | Both thresholds exceeded |
| Yellow | Sensor read/status/range error |

Colours describe sensor state, not whether relay commands were executed or the
broker is reachable. Relay safety thresholds are independently enforced on Node 2.

## Hardware acceptance checklist

1. Build, configure credentials and upload; stop `mock_nodes.py` so it does not
   publish simulated readings as the same sensor. Serial shows node MAC/channel.
2. Subscribe to `lab/env_sensor/#` on the laptop broker. Confirm fresh readings
   roughly every 2 seconds and matching values on CoreIOT with the gateway running.
3. On a Node 2 receiver, confirm the 14-byte packet/version and matching sequence.
   Record receipt counts; do not infer delivery from the sender's queue log.
4. Stop Mosquitto or use unreachable MQTT credentials: sampling and Node 2 receipts
   continue. Restart the broker and confirm only fresh readings are published.
5. Unplug DHT20: LED yellow, MQTT reports sensor failure without temperature/humidity,
   and Node 2 expires its last-good reading. Reconnect and verify recovery.
6. Disconnect WAN only: local MQTT remains operational. Then test router power-off
   separately: sampling continues; measure ESP-NOW receipt gaps on Node 2.
7. Power router back on the same channel: verify reconnect and fresh MQTT without
   loss of relay protection. Repeat across several cycles.
8. Reboot Node 1 and confirm receiver sequence-reset handling and new MQTT sample ID.

Node 2 firmware is not implemented yet. Its fail-safe, GPIO actuation and RF receipt
cannot be validated by compiling Node 1. Current cloud fan automation also remains
legacy behaviour until the revised gateway/relay ownership is implemented.

## Dependencies and references

- [DHT20 by Rob Tillaart](https://github.com/RobTillaart/DHT20/tree/0.3.1):
  sensor protocol/calibration recovery and CRC validation (MIT).
- [PubSubClient](https://github.com/knolleary/pubsubclient/tree/v2.8): local MQTT (MIT).
- [Adafruit NeoPixel](https://github.com/adafruit/Adafruit_NeoPixel/tree/1.12.3):
  RGB output compatible with the pinned Arduino core (LGPL-3.0).
- [Espressif ESP-NOW documentation](https://docs.espressif.com/projects/esp-idf/en/v4.4.7/esp32s3/api-reference/network/esp_now.html):
  same-channel requirement and send-versus-receive semantics.
