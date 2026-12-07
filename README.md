# iot-smart-lab

Smart lab monitoring and control system with ESP32-S3 nodes, a local IoT gateway, vision AI and CoreIOT.
IoT course project, HCMUT, semester 261.

> Status: the gateway core and the mock nodes script are implemented.

## Layout

| Folder | Content |
|---|---|
| `firmware/node1_yolouno_env/` | YoloUNO + DHT20, sends readings over ESP-NOW |
| `firmware/node2_relay_bridge/` | 4-relay board: ESP-NOW receiver, MQTT bridge, web server |
| `gateway/` | Laptop gateway, vision AI, web app, mock nodes |
| `coreiot/` | Exported CoreIOT dashboard and rule chain |
| `docs/` | Interface definition, diagrams, measurements |

Message formats are defined in [docs/INTERFACE.md](docs/INTERFACE.md).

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

## Secrets

Never commit Wi-Fi passwords or CoreIOT tokens. Copy the `*.example` files and fill in the copies,
which are ignored by Git.
