#pragma once
#include <cmath>
#include <cstdio>
#include <cstring>
#include "env_packet.h"

namespace relay {
constexpr uint32_t sensorTimeoutMs = 10000;
constexpr uint32_t leaseLifetimeMs = 10000;

struct Settings {
  uint32_t revision = 0;
  float temperatureOn = 32, temperatureOff = 30;
  float humidityOn = 80, humidityOff = 75;
};

inline bool validSettings(const Settings &s) {
  return std::isfinite(s.temperatureOn) && std::isfinite(s.temperatureOff) &&
      std::isfinite(s.humidityOn) && std::isfinite(s.humidityOff) &&
      s.temperatureOn >= 20 && s.temperatureOn <= 50 &&
      s.temperatureOff >= 10 && s.temperatureOff <= 49 &&
      s.temperatureOn - s.temperatureOff >= 1 &&
      s.humidityOn >= 40 && s.humidityOn <= 95 &&
      s.humidityOff >= 20 && s.humidityOff <= 94 &&
      s.humidityOn - s.humidityOff >= 2;
}

inline bool validPacket(const EnvPacket &p) {
  return p.version == 1 && p.alert <= 3 && std::isfinite(p.temperature) &&
      std::isfinite(p.humidity) && p.temperature >= -40 && p.temperature <= 80 &&
      p.humidity >= 0 && p.humidity <= 100;
}

// Pure state machine: hardware/network callbacks never write outputs themselves.
class Controller {
 public:
  explicit Controller(uint32_t bootTime = 0) : started_(bootTime) {}

  bool ingest(const EnvPacket &p, uint32_t receivedAt, uint32_t now) {
    if (!validPacket(p) || now - receivedAt > sensorTimeoutMs) return false;
    if (hasSample_) {
      const uint32_t delta = p.seq - packet_.seq;
      // Duplicate packets never refresh freshness. Lower seq is allowed after a
      // timeout to recover a rebooted v1 sender (v1 has no boot ID).
      if (delta == 0 || (now - receivedAt_ <= sensorTimeoutMs && delta >= 0x80000000u))
        return false;
    }
    packet_ = p;
    receivedAt_ = receivedAt;
    hasSample_ = true;
    tick(now);
    return true;
  }

  void tick(uint32_t now) {
    stale_ = now - (hasSample_ ? receivedAt_ : started_) >= sensorTimeoutMs;
    if (hasSample_ && !stale_) {
      if (packet_.temperature > settings_.temperatureOn) hot_ = true;
      else if (packet_.temperature < settings_.temperatureOff) hot_ = false;
      if (packet_.humidity > settings_.humidityOn) humid_ = true;
      else if (packet_.humidity < settings_.humidityOff) humid_ = false;
    }
    for (int i = 0; i < 4; ++i) output_[i] = requested_[i] || locked(i);
  }

  const char *setRelay(int channel, bool on, uint32_t now) {
    tick(now);  // never execute against an old safety decision
    if (channel < 1 || channel > 4) return "invalid_channel";
    if (!on && locked(channel - 1)) return reason(channel - 1);
    if (!on && !hasSample_ && (channel == 1 || channel == 3)) return "sensor_unknown";
    requested_[channel - 1] = on;
    tick(now);
    return "applied";
  }

  bool applySettings(const Settings &s, uint32_t now) {
    if (!validSettings(s)) return false;
    settings_ = s;
    tick(now);
    return true;
  }

  bool locked(int index) const {
    return (index == 0 && (stale_ || hot_)) || (index == 2 && (stale_ || humid_));
  }
  const char *reason(int index) const {
    if ((index == 0 || index == 2) && stale_) return "sensor_stale";
    if (index == 0 && hot_) return "temperature_protection";
    if (index == 2 && humid_) return "humidity_protection";
    return requested_[index] ? "requested_on" : "requested_off";
  }
  bool output(int index) const { return output_[index]; }
  bool hasSample() const { return hasSample_; }
  bool stale() const { return stale_; }
  uint32_t sampleAge(uint32_t now) const { return now - (hasSample_ ? receivedAt_ : started_); }
  const EnvPacket &packet() const { return packet_; }
  const Settings &settings() const { return settings_; }

 private:
  Settings settings_{};
  EnvPacket packet_{};
  uint32_t started_ = 0, receivedAt_ = 0;
  bool hasSample_ = false, stale_ = false, hot_ = false, humid_ = false;
  bool requested_[4]{}, output_[4]{};
};

// Device-issued freshness tokens avoid comparing clocks on different machines.
// A token is NOT an authentication credential; MQTT ACL / HTTP auth are separate.
class Leases {
 public:
  explicit Leases(uint32_t boot) : boot_(boot) {}
  void tick(uint32_t now) {
    if (!initialized_ || now - issued_[current_] >= 5000) {
      current_ = 1 - current_;
      issued_[current_] = now;
      std::snprintf(tokens_[current_], sizeof(tokens_[0]), "%08lx-%08lx",
                    (unsigned long)boot_, (unsigned long)++serial_);
      initialized_ = true;
    }
  }
  const char *current() const { return tokens_[current_]; }
  bool accepts(const char *token, uint32_t now) const {
    if (!token || !*token) return false;
    for (int i = 0; i < 2; ++i)
      if (*tokens_[i] && std::strcmp(token, tokens_[i]) == 0 && now - issued_[i] < leaseLifetimeMs)
        return true;
    return false;
  }
 private:
  uint32_t boot_, serial_ = 0, issued_[2]{};
  char tokens_[2][24]{};
  int current_ = 0;
  bool initialized_ = false;
};
}
