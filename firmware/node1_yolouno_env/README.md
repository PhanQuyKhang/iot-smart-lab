# Node 1: YoloUNO + DHT20

Reads temperature and humidity every 2 s, shows status on the RGB LED and sends an
`EnvPacket` to node 2 over ESP-NOW. See [the interface definition](../../docs/INTERFACE.md).

Not implemented yet. Copy `secrets.example.h` to `secrets.h` for the Wi-Fi name
(used to find the Wi-Fi channel).
