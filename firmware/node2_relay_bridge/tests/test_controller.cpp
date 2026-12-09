#include <cassert>
#include <cstring>
#include <limits>
#include "controller.h"

EnvPacket packet(uint32_t seq, float t = 25, float h = 60) { return {1, seq, t, h, 0}; }

int main() {
  relay::Controller c;
  c.tick(0);
  assert(!c.output(0) && !c.output(2));
  assert(strcmp(c.setRelay(1, false, 1), "sensor_unknown") == 0);
  c.tick(9999); assert(!c.stale());
  c.tick(10000);
  assert(c.stale() && c.output(0) && c.output(2));
  assert(!c.output(1) && !c.output(3));
  assert(strcmp(c.setRelay(1, false, 10000), "sensor_stale") == 0);
  assert(c.ingest(packet(1), 10001, 10001));
  assert(!c.stale() && !c.output(0) && !c.output(2));

  assert(c.ingest(packet(2, 33, 81), 12000, 12000));
  assert(c.output(0) && c.output(2));
  assert(strcmp(c.setRelay(1, false, 12001), "temperature_protection") == 0);
  assert(strcmp(c.setRelay(3, false, 12001), "humidity_protection") == 0);
  assert(strcmp(c.setRelay(2, true, 12002), "applied") == 0);
  assert(c.output(1));
  // Threshold equality holds the previous lock; release is strictly below OFF.
  assert(c.ingest(packet(3, 30, 75), 14000, 14000));
  assert(c.output(0) && c.output(2));
  assert(c.ingest(packet(4, 29, 74), 16000, 16000));
  assert(!c.output(0) && !c.output(2) && c.output(1));

  // A requested ON is retained when a safety lock is released.
  c.setRelay(1, true, 16001);
  assert(c.ingest(packet(5, 33), 18000, 18000));
  assert(c.ingest(packet(6, 29), 20000, 20000));
  assert(c.output(0));
  c.setRelay(1, false, 20001); assert(!c.output(0));
  assert(strcmp(c.setRelay(0, true, 20001), "invalid_channel") == 0);

  // Duplicates/reordering/invalid packets never refresh the last-good timer.
  assert(!c.ingest(packet(6), 22000, 22000));
  assert(!c.ingest(packet(5), 22000, 22000));
  auto bad = packet(7); bad.version = 2;
  assert(!c.ingest(bad, 22000, 22000));
  bad = packet(7); bad.temperature = std::numeric_limits<float>::quiet_NaN();
  assert(!c.ingest(bad, 22000, 22000));
  bad = packet(7); bad.humidity = 101;
  assert(!c.ingest(bad, 22000, 22000));
  bad = packet(7); bad.alert = 4;
  assert(!c.ingest(bad, 22000, 22000));
  assert(!c.ingest(packet(7), 1, 22000));
  c.tick(30000); assert(c.stale() && c.output(0) && c.output(2));
  assert(!c.ingest(packet(6), 30001, 30001));
  assert(c.ingest(packet(1), 30002, 30002));  // reboot recovery only after timeout
  assert(!c.stale());

  relay::Settings s;
  assert(relay::validSettings(s));
  s.temperatureOn = 40; s.temperatureOff = 35; s.humidityOn = 90; s.humidityOff = 85;
  s.revision = 1;
  assert(c.applySettings(s, 30003));
  c.setRelay(1, false, 30003);
  assert(c.ingest(packet(2, 36, 86), 32000, 32000));
  assert(!c.output(0) && !c.output(2));
  assert(c.ingest(packet(3, 41, 91), 34000, 34000));
  assert(c.output(0) && c.output(2));
  s.temperatureOff = 41; assert(!c.applySettings(s, 34000));
  assert(c.settings().temperatureOff == 35);
  s = {}; s.temperatureOn = std::numeric_limits<float>::infinity();
  assert(!relay::validSettings(s));
  s = {}; s.humidityOff = 79; assert(!relay::validSettings(s));

  // Uptime and sensor sequence rollover.
  relay::Controller wrapped(0xfffffff0u);
  assert(wrapped.ingest(packet(0xfffffffeu, 33), 0xfffffff0u, 0xfffffff0u));
  assert(wrapped.ingest(packet(0xffffffffu, 31), 0xfffffff8u, 0xfffffff8u));
  assert(wrapped.ingest(packet(0, 29), 0x10u, 0x10u));
  assert(!wrapped.output(0));
  wrapped.tick(0x10u + 9999); assert(!wrapped.stale());
  wrapped.tick(0x10u + 10000); assert(wrapped.stale());

  relay::Leases leases(0x12345678);
  leases.tick(0);
  char token[24]; snprintf(token, sizeof(token), "%s", leases.current());
  assert(leases.accepts(token, 0));
  leases.tick(5000); assert(leases.accepts(token, 9999));
  assert(!leases.accepts(token, 10000));
  assert(!leases.accepts("wrong", 5001));
  assert(!leases.accepts("", 5001));
  relay::Leases restarted(0x87654321); restarted.tick(0);
  assert(!restarted.accepts(token, 1));
  relay::Leases wrapLease(1); wrapLease.tick(0xfffffff0u);
  snprintf(token, sizeof(token), "%s", wrapLease.current());
  assert(wrapLease.accepts(token, 0x10u));
  puts("Controller tests passed: priority, timeout, hysteresis, packets, config, leases and rollover.");
}
