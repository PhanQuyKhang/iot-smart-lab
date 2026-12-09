#pragma once
#include <Arduino.h>
#if defined(COMPILE_CHECK) || defined(HARDWARE_PATH_CHECK)
#include "secrets.example.h"
#else
#if !__has_include("secrets.h")
#error "Copy secrets.example.h to secrets.h; confirm relay GPIO/polarity before hardware build"
#endif
#include "secrets.h"
#if !RELAY_WIRING_CONFIRMED
#error "Set RELAY_WIRING_CONFIRMED only after verifying exact board GPIO and active levels"
#endif
#endif

namespace config {
constexpr int pins[4] = {RELAY_CH1_PIN, RELAY_CH2_PIN, RELAY_CH3_PIN, RELAY_CH4_PIN};
constexpr bool activeLow[4] = {RELAY_CH1_ACTIVE_LOW, RELAY_CH2_ACTIVE_LOW,
                             RELAY_CH3_ACTIVE_LOW, RELAY_CH4_ACTIVE_LOW};
constexpr uint8_t sensorMac[6] = NODE1_MAC;
constexpr const char *telemetry = "lab/relay_controller/telemetry";
constexpr const char *command = "lab/relay_controller/command";
constexpr const char *response = "lab/relay_controller/response";
constexpr const char *status = "lab/relay_controller/status";
static_assert(WIFI_CHANNEL >= 1 && WIFI_CHANNEL <= 13, "Invalid fixed channel");
}
