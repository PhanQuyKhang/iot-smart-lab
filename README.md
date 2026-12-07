# iot-smart-lab

Smart lab monitoring and control system with ESP32-S3 nodes, a local IoT gateway, vision AI and CoreIOT.
IoT course project, HCMUT, semester 261.

## Status

| Part | State |
|---|---|
| Local gateway synchronized with CoreIOT | Working with mock nodes |
| CoreIOT dashboard (chart and 4 relay switches) | Working with mock nodes |
| Rule chain: fan on above 32 °C, off below 30 °C | Working with mock nodes |
| Email alert on high temperature | Working with mock nodes |
| Node firmware (ESP-NOW, fail-safe, web server) | Not implemented |
| Vision AI, local web app, event log | Not implemented |

Nothing has been tested on real hardware yet.

## Layout

| Folder | Content |
|---|---|
| `firmware/node1_yolouno_env/` | Node 1: YoloUNO + DHT20 (planned) |
| `firmware/node2_relay_bridge/` | Node 2: 4-relay board (planned) |
| `gateway/` | Laptop gateway and mock nodes; vision AI and web app planned |
| `coreiot/` | Exported CoreIOT dashboard and rule chain |
| `docs/` | Interface definition |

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

Requires Python 3.12 and an MQTT broker (Mosquitto) on `localhost:1883`.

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

While it runs, type `t 35` to set the temperature, `h 85` to set the humidity, or `q` to quit.

## Run the gateway

1. On CoreIOT, create a device with **Is gateway** turned on and copy its access token.
2. Copy `gateway/config.yaml.example` to `gateway/config.yaml` and put the token in it.
3. With the broker running, start the gateway (stop it with Ctrl+C):

```powershell
.venv\Scripts\python gateway\main.py
```

The child devices `env_sensor` and `relay_controller` appear on CoreIOT automatically.
Keep the gateway and the mock nodes running for the steps below.

## Set up CoreIOT

Start the gateway first, so that the two child devices exist.

### Dashboard

1. **Dashboards**: import `coreiot/dashboard.json`.
2. The file refers to devices by the ID they had in the original account, so select them again:
   - chart: data source `env_sensor`, keys `temperature` and `humidity`;
   - each of the 4 switches: target device `relay_controller`.

### Rule chain

The export is a full copy of the root rule chain with the project's nodes added.

1. **Rule chains** (switch to **Advanced** mode if the menu is hidden): import `coreiot/rulechain.json`.
2. Fill in the email values, which are placeholders in the file:
   - `to email` node: sender and recipient addresses;
   - `send email` node: SMTP username and password (for Gmail, an app password).
3. Make the imported chain the **root** rule chain. This replaces the current root chain for all devices.

### Check

In the mock nodes terminal, type `t 35`: the fan relay turns on and an email arrives.
Type `t 28`: the fan relay turns off and the alarm is cleared.

## Secrets

Never commit Wi-Fi passwords or CoreIOT tokens. Copy the `*.example` files and fill in the copies,
which are ignored by Git.
