# Node 2: 4-channel relay board

Receives ESP-NOW readings, runs the local fail-safe, bridges to the gateway over MQTT and
serves a control web page. See [the interface definition](../../docs/INTERFACE.md).

Not implemented yet. Check the board's chip (ESP32-S3 or ESP32-C3) and relay pins first.
Copy `secrets.example.h` to `secrets.h` and fill it in.
