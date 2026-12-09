#pragma once
#include <stdint.h>

#if defined(COMPILE_CHECK)
#include "secrets.example.h"
#elif __has_include("secrets.h")
#include "secrets.h"
#else
#error "Copy secrets.example.h to secrets.h and configure your network first."
#endif

// Compatible with the initial secrets.h template.
#ifndef MQTT_USERNAME
#define MQTT_USERNAME ""
#endif
#ifndef MQTT_PASSWORD
#define MQTT_PASSWORD ""
#endif

namespace config {
constexpr int sda = 11;
constexpr int scl = 12;
// Default from project wiring; verify board revision before upload.
constexpr int rgb = 45;
constexpr uint32_t sampleMs = 2000;
constexpr uint32_t maxPublishAgeMs = 4000;
constexpr uint32_t wifiAttemptMs = 8000;
constexpr uint32_t wifiRetryMs = 30000;
constexpr uint32_t mqttRetryMs = 5000;
constexpr float temperatureLimit = 32.0f;
constexpr float humidityLimit = 80.0f;
// Preserve the existing gateway/main.py contract.
constexpr const char *telemetryTopic = "lab/env_sensor/telemetry";
constexpr const char *statusTopic = "lab/env_sensor/status";
static_assert(WIFI_CHANNEL >= 1 && WIFI_CHANNEL <= 13, "Set a valid fixed Wi-Fi channel");
}
