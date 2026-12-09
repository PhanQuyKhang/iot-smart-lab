# Interface definition (DRAFT, to be agreed by the team)

## Local MQTT: nodes and gateway

| Topic | Direction | Payload |
|---|---|---|
| `lab/env_sensor/telemetry` | node 1 → gateway | `{"sample_id":"a1b2c3d4-12","seq":12,"sampled_at_ms":24000,"age_ms":50,"sensor_ok":true,"temperature":29.5,"humidity":70.0,"alert":0}` |
| `lab/env_sensor/status` | node 1 / broker Last Will → local subscribers | Retained `online` / `offline`; see limitations below |
| `lab/relay_controller/telemetry` | node 2 → gateway | Flat `ch1`–`ch4`, per-channel lock/reason, sensor age/stale, active settings/revision, storage health and current `lease` |
| `lab/relay_controller/status` | node 2 / Last Will → subscribers | Retained `online` / `offline` |
| `lab/relay_controller/command` | gateway → node 2 | `{"id":1,"command_id":"unique-id","lease":"DEVICE_TOKEN","method":"setRelay","params":{"channel":1,"state":true}}` |
| `lab/relay_controller/response` | node 2 → gateway | `{"id":1,"command_id":"unique-id","success":true,"reason":"applied","replayed":false,"ch1":true,"ch2":false,"ch3":false,"ch4":false,"config_revision":0}` |

Channels: 1 fan, 2 light, 3 dehumidifier, 4 alarm.

Node 1 sends directly to the laptop broker, not through Node 2. These existing topic
names remain authoritative for the current gateway; the shorter names in the proposal
were illustrative. Numeric telemetry uses QoS 0 (PubSubClient's publish support) and
is not retained. The next periodic reading replaces a lost sample; no offline history
is buffered on Node 1. MQTT failures must not block sampling or ESP-NOW.

On a failed sensor read, Node 1 publishes `sensor_ok:false` and `sensor_error` with
the same identity/time fields, **omitting temperature, humidity and alert**. For example:

```json
{"sample_id":"a1b2c3d4-13","seq":13,"sampled_at_ms":26000,"age_ms":50,"sensor_ok":false,"sensor_error":-100}
```

`sample_id` combines a random per-boot ID and sampling sequence. `sampled_at_ms` is
board uptime when the read attempt finishes, not Unix time; `age_ms` is age at publish.
Use gateway receive time for wall-clock history. Never subtract board uptime from
gateway Unix timestamps. Sequence increases every read attempt, including failures;
ESP-NOW loss measurements must distinguish sensor failures from missing radio packets.

Latest-only MQTT handoff discards samples older than 4s, and publishes at most once per
sample per connection (latest fresh sample may be sent once again on reconnect).
Status is retained for late subscribers; Last Will reports an unexpected disconnect
after broker detection, not instantly. The gateway consumes offline status locally to invalidate freshness immediately.
Live telemetry, not retained status, re-establishes control readiness. Status is not
forwarded as a separate CoreIOT online/offline API message.

## ESP-NOW: node 1 to node 2

Broadcast on the configured fixed Wi-Fi channel. `seq` matches MQTT for a valid
sample. The canonical definition is `firmware/common/env_packet.h`: version 1,
14 bytes, ESP32 little-endian integers and 32-bit IEEE-754 floats.

```c
typedef struct __attribute__((packed)) {
  uint8_t  version;      // 1
  uint32_t seq;          // sampling sequence; resets on reboot; can skip on sensor failure
  float    temperature;  // degrees C
  float    humidity;     // %RH
  uint8_t  alert;        // 0 normal, 1 high temperature, 2 high humidity, 3 both
} EnvPacket;
```

Only validated readings are transmitted over ESP-NOW. Sensor failures send no packet:
Node 2 must expire its last-good reading and use its stale-data policy. A receiver
must validate length, version, finite/ranged values and allowed sender MAC before
using a packet. `alert` describes sensor thresholds, not an output command; Node 2
enforces its own safety thresholds. Compare the same `seq` between MQTT and ESP-NOW;
the v1 packet does not include the MQTT boot ID, so receiver reboot/sequence handling
must be implemented explicitly rather than rejecting every lower sequence forever.

Broadcast is unencrypted and has no application acknowledgement. A successful
`esp_now_send` return means queued, not relay receipt or actuation. This is a lab
transport; protected unicast/acknowledgements may be added with a versioned contract.
Testing Node 2 receipt is required before claiming radio/fail-safe reliability.

## CoreIOT: gateway to cloud

ThingsBoard Gateway MQTT API, child devices `env_sensor`, `relay_controller`, `vision_ai`.

## Node 2 control and configuration

- Relay validates the configured Node 1 MAC, exact packet size/version, finite values
  and sensor ranges. Duplicates/reordered sequences do not refresh freshness. After
  10s without a new valid reading, CH1/CH3 are forced ON; CH2/CH4 remain requested.
  Outputs start OFF with a 10s startup grace; OFF for CH1/CH3 is refused until a valid
  sample has been received. Configured GPIOs/polarities are mandatory for real builds.
- Hysteresis defaults: temperature ON above 32, unlock below 30; humidity ON above
  80, unlock below 75. Equality/between thresholds retains the previous lock. Fresh
  readings clear stale protection, not an outstanding accepted ON request. Rejected
  OFF is not queued to execute later. Requests for other channels still work.
- A v1 sender reboot is accepted as a lower sequence only after the 10s timeout;
  duplicates of the last sequence never refresh. Without a boot ID/authentication in
  v1, a delayed/replayed lower frame after timeout cannot be distinguished reliably
  from reboot. Measure restart behaviour; do not claim replay-proof radio security.
- Node 2 generates a new `lease` about every 5s, keeping each valid for <10s using
  its own monotonic clock. Every command/config edit needs a current token. A token
  is freshness metadata, not authentication. Expired/old-boot tokens are refused;
  local commands must never be retained. This limits delay AFTER gateway forwarding;
  it does not date the original cloud calculation or authenticate the publisher.
- Gateway requires relay telemetry received less than 4s ago, adds `command_id` and
  the device-issued lease, and matches responses by both RPC id and command id.
  Missing responses fail after 12s. Cloud RPC ids must be unique within a session:
  a bounded 128-result/60s cache suppresses repeats and detects conflicting reuse;
  the cache resets on cloud reconnect. Node 2 caches 16 command outcomes in RAM.
  Duplicate same-id/same-payload requests replay the outcome without reapplying it;
  responses include current outputs. These are bounded deduplication windows, not
  durable exactly-once guarantees. Send a new ID for a new user intention.
- CoreIOT RPC retains its existing `setRelay` method/params. No dashboard migration
  is needed for that method; the updated Python gateway adds the local envelope.
  Keep the cloud/widget RPC timeout above the local round trip (e.g. 15s). Relay
  reasons such as `temperature_protection`, `sensor_stale`, `revision_conflict` or
  `expired_or_unknown_lease` are passed through to the cloud response.

Update relay-only thresholds with this local MQTT command, or the same method/params
as a CoreIOT RPC (Gateway adds the command id/lease):

```json
{"id":2,"command_id":"unique-config-id","lease":"DEVICE_TOKEN","method":"setSafetyConfig","params":{"revision":0,"temperature_on":34,"temperature_off":31,"humidity_on":82,"humidity_off":76}}
```

`revision` must equal the current `config_revision`. All four finite thresholds are
required: temperature ON 20–50 C, OFF 10–49 C, gap >=1 C; humidity ON 40–95%, OFF
20–94%, gap >=2%. The relay validates, writes one versioned NVS value, then applies
it and increments revision. Failed validation/storage leaves active settings unchanged.
Boot loads a valid stored value or defaults; invalid/unavailable storage is reported
and configuration edits are disabled. Relay settings do not change YoloUNO LED
thresholds or CoreIOT's RuleChain thresholds; label these separately.

The Node 2 authenticated local web page exposes `/api/state`, `POST /api/command`
and `/api/result?command_id=...`. POST is JSON and requires the `X-Relay-Lease`
header matching its payload. HTTP 202 means queued, not applied; poll for the
result or inspect the actual state. Basic auth is for a private LAN, not public hosting.
No SoftAP fallback is implemented.

Telemetry is published every 2s and after responses, at QoS 0 without retention.
Response delivery is also QoS 0; if a response is lost, do not infer the physical
load state from timeout alone. Inspect telemetry and retry within the deduplication
window only with the SAME command id/payload. GPIO ON reports output command state,
not verified relay contact/fan rotation. Locks/reasons and stale flags must accompany
the displayed state; a stale sensor's last numeric values are not live readings.

## Revised control ownership

- Node 2 safety remains independent and always takes priority over OFF requests.
- Gateway implements proposal section 4.1.1: temperature H plus confirmed occupancy
  increase C, frozen 30 s baseline, independent 60 s timers, 120 s minimum ON,
  strict freshness and manual hold until the next combined-demand transition.
- Node 1 MQTT duplicates/reordering/previous boot IDs do not refresh valid readings.
  Invalid or retained telemetry cannot make the controller ready. Boot dedup tracks
  the most recent 64 boot IDs in RAM; it is not persistent replay protection.
- Optional command `source` (string 1..23 bytes) defaults to `mqtt_manual` on Node 2.
  Gateway sends `gateway_auto`, `local_web` or `coreiot`. Node 2 overrides its HTTP
  command source to `relay_web`. Dedup compares source as part of command intent.
  Successful relay requests publish per-channel `ch1_command_id`, `ch1_source`,
  etc. Safety changes never replace this last-command metadata. Metadata identifies
  intent for arbitration; it is not authenticated publisher identity.
- Gateway recognizes successful manual commands through both ACK and telemetry,
  including Node 2's own web. A failed/blocked manual request does not establish a
  hold. Changing safety thresholds does not establish a manual fan hold.
- Local controls publish QoS 0, retain=false, only when connected, with correlated
  application ACKs. This avoids Paho replaying queued control after reconnect.
  Automatic retries use fresh IDs/leases after checking current state, at least
  5 s apart, at most 3 attempts per target/protection/connection context.
- Normal is the startup mode; Armed has a 15 s exit delay. Intrusion requires fresh
  person detections for >2 s, latches CH4 and an event/snapshot, and does not repeat
  during continuous presence. Acknowledge clears it; disarm alone does not clear it.
- Real vision calls the shared service with monotonic capture timestamps. External
  `lab/vision_ai/telemetry` counts are subscribed ONLY when `vision.simulation: true`
  and `vision.enabled: false`. Its payload is `{"people_count": 1}`; a supplied
  `intrusion` flag is ignored. Simulation timestamps use local receive time and
  cannot validate real camera latency. Missing bins are unknown, not zero.
- CoreIOT RPC to `vision_ai`: `setArmed` `{"armed": true}` and `ackAlarm` `{}`.
  Use a new integer ID for each intention. Mode RPC dedup is also bounded 128/60 s.
- Environment telemetry adds `armed` and `environment_alarm`: true when T>32 or
  RH>80, false only after T<30 AND RH<75. Null means unknown after restart.
  The exported alerts-only RuleChain uses this latch for hysteresis and severity;
  re-import the updated export before testing. Relay threshold edits do not change
  the cloud alarm or gateway comfort thresholds. No automatic fan RPC runs in cloud.
- Full HTTP endpoints and running instructions: [gateway README](../gateway/README.md).
