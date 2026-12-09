// Hardware-free contract tests. Build with a host C++ compiler, not into firmware.
#include <cassert>
#include <cstring>
#include <limits>
#include "sample.h"

int main() {
  assert(validReading(-40, 0));
  assert(validReading(80, 100));
  assert(!validReading(-40.01f, 50));
  assert(!validReading(80.01f, 50));
  assert(!validReading(25, -0.01f));
  assert(!validReading(25, 100.01f));
  assert(!validReading(std::numeric_limits<float>::quiet_NaN(), 50));
  assert(!validReading(25, std::numeric_limits<float>::infinity()));

  Sample sample;
  sample.packet = {1, 12, 29.5f, 70.0f, 0};
  sample.sampledAtMs = 24000;
  sample.valid = true;
  assert(isFresh(sample, 28000, 4000));
  assert(!isFresh(sample, 28001, 4000));
  sample.sampledAtMs = 0xfffffff0;
  assert(isFresh(sample, 0x10, 32));
  assert(!isFresh(sample, 0x11, 32));
  sample.sampledAtMs = 24000;

  // Both host and ESP32 must produce the documented little-endian 14-byte layout.
  const unsigned char expected[] = {
      1, 12, 0, 0, 0, 0, 0, 0xec, 0x41, 0, 0, 0x8c, 0x42, 0};
  assert(sizeof(expected) == sizeof(sample.packet));
  assert(std::memcmp(&sample.packet, expected, sizeof(expected)) == 0);

  char json[320];
  assert(encodeTelemetry(sample, 0xa1b2c3d4, 24050, json, sizeof(json)));
  assert(std::strstr(json, "a1b2c3d4-12"));
  assert(std::strstr(json, "\"sensor_ok\":true"));
  puts(json);
  char small[8];
  assert(!encodeTelemetry(sample, 0xa1b2c3d4, 24050, small, sizeof(small)));

  sample.valid = false;
  sample.sensorError = -100;
  sample.packet.temperature = std::numeric_limits<float>::quiet_NaN();
  assert(encodeTelemetry(sample, 0xa1b2c3d4, 24050, json, sizeof(json)));
  assert(!std::strstr(json, "temperature"));
  assert(!std::strstr(json, "humidity"));
  assert(!std::strstr(json, "alert"));
  puts(json);
  puts("Sample validation, wire layout, freshness/rollover and serialization passed.");
}
