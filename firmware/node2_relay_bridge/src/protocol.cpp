#include "runtime.h"

bool parseCommand(JsonVariantConst root, Command &out) {
  if (!root.is<JsonObjectConst>() || !root["id"].is<int>() || root["id"].as<int>() < 0 ||
      !root["command_id"].is<const char *>() || !root["lease"].is<const char *>()) return false;
  const char *id = root["command_id"], *lease = root["lease"];
  if (!*id || strlen(id) >= sizeof(out.commandId) || !*lease || strlen(lease) >= sizeof(out.lease)) return false;
  const char *method = root["method"] | "";
  const auto params = root["params"];
  out.id = root["id"];
  snprintf(out.commandId, sizeof(out.commandId), "%s", id);
  snprintf(out.lease, sizeof(out.lease), "%s", lease);
  const char *source = root["source"] | "mqtt_manual";
  if (root.containsKey("source") && !root["source"].is<const char *>()) return false;
  if (!*source || strlen(source) >= sizeof(out.source)) return false;
  snprintf(out.source, sizeof(out.source), "%s", source);
  if (!params.is<JsonObjectConst>()) return false;
  if (strcmp(method, "setRelay") == 0) {
    if (!params["channel"].is<int>() || !params["state"].is<bool>()) return false;
    out.operation = Operation::SetRelay;
    out.channel = params["channel"];
    out.state = params["state"];
    return out.channel >= 1 && out.channel <= 4;
  }
  if (strcmp(method, "setSafetyConfig") != 0 || !params["revision"].is<uint32_t>()) return false;
  for (const char *key : {"temperature_on", "temperature_off", "humidity_on", "humidity_off"})
    if (params[key].is<bool>() || !params[key].is<float>()) return false;
  out.operation = Operation::Configure;
  out.settings.revision = params["revision"];
  out.settings.temperatureOn = params["temperature_on"];
  out.settings.temperatureOff = params["temperature_off"];
  out.settings.humidityOn = params["humidity_on"];
  out.settings.humidityOff = params["humidity_off"];
  return relay::validSettings(out.settings);
}

void snapshotJson(const Snapshot &s, JsonDocument &d) {
  d.clear();
  for (int i = 0; i < 4; ++i) {
    char key[24];
    snprintf(key, sizeof(key), "ch%d", i + 1); d[key] = s.outputs[i];
    snprintf(key, sizeof(key), "ch%d_locked", i + 1); d[key] = s.locked[i];
    snprintf(key, sizeof(key), "ch%d_reason", i + 1); d[key] = s.reasons[i];
    snprintf(key, sizeof(key), "ch%d_command_id", i + 1); d[key] = s.commandIds[i];
    snprintf(key, sizeof(key), "ch%d_source", i + 1); d[key] = s.sources[i];
  }
  d["sensor_available"] = s.hasSample;
  d["sensor_stale"] = s.stale;
  d["sensor_age_ms"] = s.age;
  d["sensor_seq"] = s.sequence;
  if (s.hasSample) { d["temperature"] = s.temperature; d["humidity"] = s.humidity; }
  d["uptime_ms"] = s.uptime;
  d["lease"] = s.lease;
  d["config_revision"] = s.settings.revision;
  d["temperature_on"] = s.settings.temperatureOn;
  d["temperature_off"] = s.settings.temperatureOff;
  d["humidity_on"] = s.settings.humidityOn;
  d["humidity_off"] = s.settings.humidityOff;
  d["storage_ok"] = s.storageOk;
#ifdef COMPILE_CHECK
  d["gpio_enabled"] = false;
#else
  d["gpio_enabled"] = true;
#endif
}

void responseJson(const Response &r, JsonDocument &d) {
  d.clear();
  d["id"] = r.id; d["command_id"] = r.commandId;
  d["success"] = r.success; d["reason"] = r.reason;
  d["replayed"] = r.replayed;
  d["config_revision"] = r.revision;
  for (int i = 0; i < 4; ++i) {
    char key[8]; snprintf(key, sizeof(key), "ch%d", i + 1); d[key] = r.outputs[i];
  }
}
