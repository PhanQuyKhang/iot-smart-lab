#include <DHT20.h>
#include <Wire.h>
#include "config.h"
#include "node.h"

namespace { DHT20 sensor(&Wire); }

void beginSensor() {
  Wire.begin(config::sda, config::scl);
  Wire.setTimeOut(50);
  delay(100);
  if (!sensor.begin()) Serial.println("sensor: DHT20 absent; will retry each sample");
}

Sample readSensor(uint32_t sequence) {
  Sample sample;
  sample.packet.version = 1;
  sample.packet.seq = sequence;
  // Library handles calibration recovery, conversion timeout and CRC-8.
  sample.sensorError = sensor.read();
  sample.sampledAtMs = millis();
  if (sample.sensorError != DHT20_OK) return sample;
  const float t = sensor.getTemperature();
  const float h = sensor.getHumidity();
  if (!validReading(t, h) || (sensor.internalStatus() & 0x88) != 0x08) {
    sample.sensorError = -100;  // invalid range or uncalibrated/busy status
    return sample;
  }
  sample.valid = true;
  sample.packet.temperature = t;
  sample.packet.humidity = h;
  sample.packet.alert = (t > config::temperatureLimit ? 1 : 0) |
                        (h > config::humidityLimit ? 2 : 0);
  return sample;
}
