#pragma once
// Copy to secrets.h and fill in. secrets.h is ignored by Git.
#define WIFI_SSID     "your-wifi-name"
#define WIFI_PASSWORD "your-wifi-password"
#define WIFI_CHANNEL  6
#define MQTT_HOST     "192.168.1.10"   // IP address of the gateway laptop
#define MQTT_PORT     1883
#define MQTT_USERNAME ""
#define MQTT_PASSWORD ""
// Use a private demo LAN; HTTP Basic auth is not encrypted.
#define WEB_USERNAME "admin"
#define WEB_PASSWORD "CHANGE_ME"
// Read the YoloUNO station MAC from its serial startup log. Do not use broadcast MAC.
#define NODE1_MAC {0, 0, 0, 0, 0, 0}

// Placeholders on purpose: compile checks never write GPIO.
// YD-ESP32-C3-4IN4OUT (build env relay_c3): CH1..CH4 = GPIO 4, 5, 6, 7,
// ACTIVE_LOW false, then RELAY_WIRING_CONFIRMED 1. Check any other board first.
#define RELAY_WIRING_CONFIRMED 0
#define RELAY_CH1_PIN -1
#define RELAY_CH2_PIN -1
#define RELAY_CH3_PIN -1
#define RELAY_CH4_PIN -1
#define RELAY_CH1_ACTIVE_LOW true
#define RELAY_CH2_ACTIVE_LOW true
#define RELAY_CH3_ACTIVE_LOW true
#define RELAY_CH4_ACTIVE_LOW true
