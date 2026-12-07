# Interface definition (DRAFT, to be agreed by the team)

## Local MQTT: node 2 and gateway

| Topic | Direction | Payload |
|---|---|---|
| `lab/env_sensor/telemetry` | node 2 → gateway | `{"temperature": 29.5, "humidity": 70.0}` |
| `lab/relay_controller/telemetry` | node 2 → gateway | `{"ch1": false, "ch2": false, "ch3": false, "ch4": false}` |
| `lab/relay_controller/command` | gateway → node 2 | `{"id": 1, "method": "setRelay", "params": {"channel": 1, "state": true}}` |
| `lab/relay_controller/response` | node 2 → gateway | `{"id": 1, "success": true}` |

Channels: 1 fan, 2 light, 3 dehumidifier, 4 alarm.

## ESP-NOW: node 1 to node 2

```c
typedef struct __attribute__((packed)) {
  uint8_t  version;      // 1
  uint32_t seq;          // increases by 1 per packet, used to measure loss
  float    temperature;  // degrees C
  float    humidity;     // %RH
  uint8_t  alert;        // 0 normal, 1 high temperature, 2 high humidity, 3 both
} EnvPacket;
```

## CoreIOT: gateway to cloud

ThingsBoard Gateway MQTT API, child devices `env_sensor`, `relay_controller`, `vision_ai`.

## Open decisions

- Which controller wins when the fail-safe, the CoreIOT rule chain and the web app disagree.
- Where the auto / manual / armed mode is stored.
