# Zenlab

Zenlab is a smart lab monitoring and control system with an ESP32-S3 YoloUNO sensor node, an ESP32-C3 relay board, a local IoT gateway, vision AI and CoreIOT.
IoT course project, HCMUT, semester 261.

## Status

| Part | State |
|---|---|
| Local gateway synchronized with CoreIOT | Working with mock nodes |
| CoreIOT dashboard (chart and 4 relay switches) | Working with mock nodes |
| Rule chain: alerts by room mode; gateway: fan rule and Armed mode | Local tests passed; not yet run on CoreIOT |
| Email alerts (environment, intrusion) | Not yet run on CoreIOT |
| Node 1 firmware (sensor, LED, ESP-NOW, MQTT) | Revised modular firmware; build and host contract tests passed; hardware pending |
| Node 2 firmware (ESP-NOW, safety, MQTT, config, web) | Implemented for YD-ESP32-C3-4IN4OUT; ESP-NOW, MQTT, relay control and temperature protection checked on hardware (2026-12-10); web page, threshold persistence, latency and packet loss pending |
| Vision AI, local web app, event log | Implemented; local tests, isolated Mosquitto integration and YOLO11s inference passed; hardware/cloud acceptance pending |

Cloud (rule chain, email), the camera on real hardware and the measurement table are still pending.

## Layout

| Folder | Content |
|---|---|
| `firmware/node1_yolouno_env/` | Node 1: YoloUNO + DHT20 |
| `firmware/node2_relay_bridge/` | Node 2 firmware; board GPIO/polarity confirmation required |
| `gateway/` | Modular Python gateway, YOLO11s, FastAPI/web, SQLite events and mock nodes |
| `coreiot/` | Exported CoreIOT dashboard and rule chain |
| `docs/` | Interface definition |

Start here: [gateway setup, demo and API](gateway/README.md).

Message formats are defined in [docs/INTERFACE.md](docs/INTERFACE.md).

## Get the code

```powershell
git clone https://github.com/PhanQuyKhang/iot-smart-lab.git
```

```powershell
cd iot-smart-lab
```

Run all commands below from this folder.

## Run the mock nodes

Requires Python 3.12+ and an MQTT broker (Mosquitto) on `localhost:1883`.

Install Mosquitto once:

```powershell
winget install --id EclipseFoundation.Mosquitto --exact
```

If nothing is listening on port 1883 afterwards, start the broker in a separate terminal and leave it open:

```powershell
& "C:\Program Files\mosquitto\mosquitto.exe" -v
```

Then set up Python and run the script:

```powershell
python -m venv .venv
```

```powershell
.venv\Scripts\python -m pip install -r gateway\requirements.txt
```

```powershell
.venv\Scripts\python gateway\mock_nodes.py
```

While it runs, type `t 35` to set the temperature, `h 85` to set the humidity, `x` to make the sensor fail or recover, `i` to put a person in view, or `q` to quit.

## Run the gateway

1. On CoreIOT, create a device with **Is gateway** turned on and copy its access token.
2. Copy `gateway/config.yaml.example` to `gateway/config.yaml` if needed, put the token in it, and set `coreiot.enabled: true`. For the full camera/web setup see [gateway/README.md](gateway/README.md).
3. With the broker running, start the gateway (stop it with Ctrl+C):

```powershell
.venv\Scripts\python gateway\main.py
```

The child devices `env_sensor`, `relay_controller` and `vision_ai` appear on CoreIOT automatically.
Keep the gateway and the mock nodes running for the steps below.

## Set up CoreIOT

Start the gateway first, so that `env_sensor`, `relay_controller` and `vision_ai` exist.

### Rule chain (alerts only)

1. **Rule chains** (switch to **Advanced** mode if the menu is hidden): import `coreiot/rulechain.json`.
2. Fill in the placeholders: sender and recipient in the **three** `... email` nodes, and the
   SMTP username and password in `Send email` (for Gmail, an app password).
3. Make **Smart Lab alerts** the root rule chain. This replaces the current root chain for all
   devices, and the old chain no longer switches the fan: the gateway does that now.

### Dashboard

1. **Dashboards**: import `coreiot/dashboard.json`.
2. Select the devices again, because the file holds IDs from the original account:
   - chart: `env_sensor`, keys `temperature` and `humidity`;
   - the 4 relay switches: `relay_controller`;
   - `Armed` and `Intrusion` switches: `vision_ai`.
3. In edit mode, add an **Alarms table** widget for `env_sensor` and `vision_ai`.

### Check with the mock nodes

| Do | Expect |
|---|---|
| Type `t 31` | Fan (CH1) turns on, no email |
| Type `t 35` | `EnvironmentWarning` alarm and one email |
| Type `t 26` | Alarm clears; fan OFF waits for clear H/C, fresh camera/baseline and at least 120 s ON |
| Switch `Armed` on, wait 15 s, type `t 35` | `EnvironmentCritical` alarm and an urgent email |
| In simulation mode, while armed, type `i` and wait >2 s | CH4 turns on, `Intrusion` alarm and email (when CoreIOT configured) |
| Type `i` again, then switch `Intrusion` off | CH4 turns off, alarm clears |

## Secrets

Never commit Wi-Fi passwords or CoreIOT tokens. Copy the `*.example` files and fill in the copies,
which are ignored by Git.
