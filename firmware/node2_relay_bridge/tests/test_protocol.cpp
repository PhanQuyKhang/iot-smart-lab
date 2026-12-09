#include <cassert>
#include <cstring>
#include "runtime.h"

bool parse(const char *json, Command &c) {
  StaticJsonDocument<1536> d;
  return !deserializeJson(d, json) && parseCommand(d.as<JsonVariantConst>(), c);
}
int main() {
  Command c;
  assert(parse(R"({"id":1,"command_id":"abc","lease":"token","method":"setRelay","params":{"channel":1,"state":false}})", c));
  assert(c.channel == 1 && !c.state && c.operation == Operation::SetRelay);
  assert(strcmp(c.source, "mqtt_manual") == 0);
  assert(parse(R"({"id":1,"command_id":"abc","lease":"token","source":"gateway_auto","method":"setRelay","params":{"channel":1,"state":true}})", c));
  assert(strcmp(c.source, "gateway_auto") == 0);
  assert(!parse(R"({"id":1,"command_id":"abc","lease":"token","source":true,"method":"setRelay","params":{"channel":1,"state":true}})", c));
  assert(!parse(R"({"id":1,"command_id":"abc","lease":"token","method":"setRelay","params":{"channel":1,"state":"false"}})", c));
  assert(!parse(R"({"id":true,"command_id":"abc","lease":"token","method":"setRelay","params":{"channel":1,"state":false}})", c));
  assert(!parse(R"({"id":1,"method":"setRelay","params":{"channel":1,"state":false}})", c));
  assert(!parse(R"({"id":1,"command_id":"abc","lease":"token","method":"setRelay","params":{"channel":5,"state":false}})", c));
  assert(!parse(R"({"id":1,"command_id":"abc","lease":"token","method":"setRelay","params":{"channel":1.5,"state":false}})", c));
  assert(!parse(R"({"id":1,"command_id":"abc","lease":"token","method":"toggle","params":{}})", c));
  assert(parse(R"({"id":1,"command_id":"abc","lease":"token","method":"setSafetyConfig","params":{"revision":0,"temperature_on":34,"temperature_off":31,"humidity_on":82,"humidity_off":76}})", c));
  assert(c.operation == Operation::Configure && c.settings.temperatureOn == 34);
  assert(!parse(R"({"id":1,"command_id":"abc","lease":"token","method":"setSafetyConfig","params":{"revision":0,"temperature_on":30,"temperature_off":31,"humidity_on":82,"humidity_off":76}})", c));
  assert(!parse(R"({"id":1,"command_id":"abc","lease":"token","method":"setSafetyConfig","params":{"revision":0,"temperature_on":"34","temperature_off":31,"humidity_on":82,"humidity_off":76}})", c));
  assert(!parse(R"({"id":1,"command_id":"abc","lease":"token","method":"setSafetyConfig","params":{"revision":0,"temperature_on":34,"temperature_off":31,"humidity_on":82}})", c));
  Snapshot s; s.outputs[0] = true; s.locked[0] = true; s.stale = true;
  snprintf(s.reasons[0], sizeof(s.reasons[0]), "sensor_stale");
  StaticJsonDocument<2048> d; snapshotJson(s, d);
  assert(!d.overflowed() && d["ch1"].as<bool>() && d["sensor_stale"].as<bool>());
  assert(!d.containsKey("temperature"));
  for (int i = 0; i < 4; ++i) {
    memset(s.commandIds[i], 'a', 63); s.commandIds[i][63] = 0;
    memset(s.sources[i], 'b', 23); s.sources[i][23] = 0;
  }
  StaticJsonDocument<3072> full; snapshotJson(s, full);
  assert(!full.overflowed() && measureJson(full) < 2400);
  assert(strlen(full["ch1_command_id"].as<const char *>()) == 63);
  Response r; r.outputs[0] = true; r.replayed = true;
  snprintf(r.reason, sizeof(r.reason), "temperature_protection");
  responseJson(r, d);
  assert(!d["success"].as<bool>() && d["ch1"].as<bool>() && d["replayed"].as<bool>());
  puts("Protocol tests passed: types, ranges, required fields and actual-state serialization.");
}
