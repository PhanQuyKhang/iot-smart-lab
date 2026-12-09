#include <Preferences.h>
#include <driver/gpio.h>
#include <esp_system.h>
#include "config.h"
#include "runtime.h"

QueueHandle_t sensorQueue, commandQueue, responseQueue, snapshotQueue;

namespace {
relay::Controller controller;
relay::Leases leases(0);  // seeded after the radio is started
Preferences preferences;
bool storageOk = false;
bool outputsReady = false;
void applyOutputs();
struct Stored { uint32_t magic, version; relay::Settings settings; };
constexpr uint32_t storageMagic = 0x524c5931;
struct Cached { bool used = false; Command command; Response response; };
Cached history[16];
unsigned historyNext = 0;
char lastCommandIds[4][64]{}, lastSources[4][24]{};

void fatal(const char *reason) {
  Serial.println(reason);
  if (outputsReady) {
    controller.tick(millis() + relay::sensorTimeoutMs);
    applyOutputs();
  }
  for (;;) delay(1000);
}

void beginOutputs() {
#ifndef COMPILE_CHECK
  unsigned macSum = 0;
  for (auto b : config::sensorMac) macSum |= b;
  if (!macSum || (config::sensorMac[0] & 1)) fatal("fatal: configure Node 1 unicast MAC");
  if (!*WEB_USERNAME || strlen(WEB_PASSWORD) < 8 || strcmp(WEB_PASSWORD, "CHANGE_ME") == 0)
    fatal("fatal: configure web credentials");
  // Conservative exclusions for S3 USB, strapping and flash/PSRAM pins.
  for (int i = 0; i < 4; ++i) {
    const int pin = config::pins[i];
    if (!GPIO_IS_VALID_OUTPUT_GPIO(pin) || pin == 0 || pin == 3 || pin == 19 ||
        pin == 20 || pin == 45 || pin == 46 || (pin >= 26 && pin <= 37))
      fatal("fatal: invalid/reserved relay GPIO; verify board schematic");
    for (int j = 0; j < i; ++j)
      if (pin == config::pins[j]) fatal("fatal: duplicate relay GPIO");
  }
  for (int i = 0; i < 4; ++i) {
    digitalWrite(config::pins[i], config::activeLow[i] ? HIGH : LOW);
    pinMode(config::pins[i], OUTPUT);
  }
#else
  Serial.println("COMPILE_CHECK: ALL RELAY GPIO WRITES DISABLED");
#endif
  outputsReady = true;
}

// Sole GPIO writer after initialization. Called only by the control loop.
void applyOutputs() {
  static bool previous[4]{};
  for (int i = 0; i < 4; ++i) {
    const bool on = controller.output(i);
    if (on == previous[i]) continue;
#ifndef COMPILE_CHECK
    digitalWrite(config::pins[i], (on != config::activeLow[i]) ? HIGH : LOW);
#endif
    previous[i] = on;
    Serial.printf("CH%d=%s reason=%s\n", i + 1, on ? "ON" : "OFF", controller.reason(i));
  }
}

void loadSettings() {
  storageOk = preferences.begin("relay-safety", false);
  if (!storageOk) { Serial.println("NVS unavailable; defaults active, edits disabled"); return; }
  if (!preferences.isKey("settings")) return;
  Stored saved{};
  if (preferences.getBytesLength("settings") != sizeof(saved) ||
      preferences.getBytes("settings", &saved, sizeof(saved)) != sizeof(saved) ||
      saved.magic != storageMagic || saved.version != 1 || !relay::validSettings(saved.settings)) {
    storageOk = false;
    Serial.println("NVS settings invalid; defaults active, edits disabled");
    return;
  }
  controller.applySettings(saved.settings, millis());
}

bool samePayload(const Command &a, const Command &b) {
  if (a.operation != b.operation || strcmp(a.source, b.source) != 0) return false;
  if (a.operation == Operation::SetRelay) return a.channel == b.channel && a.state == b.state;
  return a.settings.revision == b.settings.revision &&
      a.settings.temperatureOn == b.settings.temperatureOn &&
      a.settings.temperatureOff == b.settings.temperatureOff &&
      a.settings.humidityOn == b.settings.humidityOn &&
      a.settings.humidityOff == b.settings.humidityOff;
}

Response execute(const Command &c, uint32_t now) {
  Response r;
  r.id = c.id;
  snprintf(r.commandId, sizeof(r.commandId), "%s", c.commandId);
  const char *reason = "expired_or_unknown_lease";
  if (leases.accepts(c.lease, now)) {
    for (auto &entry : history) {
      if (entry.used && strcmp(entry.command.commandId, c.commandId) == 0) {
        if (samePayload(entry.command, c)) {
          r = entry.response;
          r.id = c.id;
          r.replayed = true;
          return r;  // already processed; never reapply a previous command
        }
        snprintf(r.reason, sizeof(r.reason), "command_id_conflict");
        return r;
      }
    }
    if (c.operation == Operation::SetRelay) {
      reason = controller.setRelay(c.channel, c.state, now);
    } else if (!relay::validSettings(c.settings)) reason = "invalid_thresholds";
    else if (c.settings.revision != controller.settings().revision) reason = "revision_conflict";
    else if (c.settings.revision == UINT32_MAX) reason = "revision_exhausted";
    else if (!storageOk) reason = "storage_unavailable";
    else {
      Stored saved{storageMagic, 1, c.settings};
      ++saved.settings.revision;
      // One atomic NVS value; no partial application of individual thresholds.
      if (preferences.putBytes("settings", &saved, sizeof(saved)) != sizeof(saved))
        reason = "storage_write_failed";
      else {
        controller.applySettings(saved.settings, millis());
        reason = "applied";
      }
    }
    r.success = strcmp(reason, "applied") == 0;
    if (r.success && c.operation == Operation::SetRelay) {
      snprintf(lastCommandIds[c.channel - 1], sizeof(lastCommandIds[0]), "%s", c.commandId);
      snprintf(lastSources[c.channel - 1], sizeof(lastSources[0]), "%s", c.source);
    }
  }
  controller.tick(millis());
  applyOutputs();
  for (int i = 0; i < 4; ++i) r.outputs[i] = controller.output(i);
  r.revision = controller.settings().revision;
  snprintf(r.reason, sizeof(r.reason), "%s", reason);
  if (leases.accepts(c.lease, now)) {
    history[historyNext].used = true;
    history[historyNext].command = c;
    history[historyNext].response = r;
    historyNext = (historyNext + 1) % 16;
  }
  return r;
}

void publishSnapshot(uint32_t now) {
  Snapshot s;
  for (int i = 0; i < 4; ++i) {
    s.outputs[i] = controller.output(i);
    s.locked[i] = controller.locked(i);
    snprintf(s.reasons[i], sizeof(s.reasons[i]), "%s", controller.reason(i));
    snprintf(s.commandIds[i], sizeof(s.commandIds[i]), "%s", lastCommandIds[i]);
    snprintf(s.sources[i], sizeof(s.sources[i]), "%s", lastSources[i]);
  }
  s.hasSample = controller.hasSample();
  s.stale = controller.stale();
  s.storageOk = storageOk;
  s.temperature = controller.packet().temperature;
  s.humidity = controller.packet().humidity;
  s.sequence = controller.packet().seq;
  s.age = controller.sampleAge(now);
  s.uptime = now;
  s.settings = controller.settings();
  snprintf(s.lease, sizeof(s.lease), "%s", leases.current());
  xQueueOverwrite(snapshotQueue, &s);
}
}

void setup() {
  Serial.begin(115200);
  beginOutputs();
  loadSettings();
  sensorQueue = xQueueCreate(1, sizeof(SensorMessage));
  commandQueue = xQueueCreate(8, sizeof(Command));
  responseQueue = xQueueCreate(8, sizeof(Response));
  snapshotQueue = xQueueCreate(1, sizeof(Snapshot));
  if (!sensorQueue || !commandQueue || !responseQueue || !snapshotQueue) fatal("fatal: queue allocation");
  controller.tick(millis());
  const bool radioOk = beginRadioAndReceiver();
  leases = relay::Leases(esp_random());
  leases.tick(millis());
  publishSnapshot(millis());
  if (!radioOk) {
    Serial.println("radio / ESP-NOW setup failed; control loop enforces sensor timeout; restart to retry");
  } else if (xTaskCreate(communicationTask, "communication", 12288, nullptr, 1, nullptr) != pdPASS) {
    Serial.println("communication task unavailable; local ESP-NOW protection continues");
  }
}

void loop() {
  SensorMessage sensor;
  if (xQueueReceive(sensorQueue, &sensor, 0) == pdTRUE)
    controller.ingest(sensor.packet, sensor.receivedAt, millis());
  const uint32_t now = millis();
  controller.tick(now);
  leases.tick(now);
  applyOutputs();
  Command command;
  if (uxQueueSpacesAvailable(responseQueue) && xQueueReceive(commandQueue, &command, 0) == pdTRUE) {
    Response result = execute(command, millis());
    controller.tick(millis());
    applyOutputs();
    for (int i = 0; i < 4; ++i) result.outputs[i] = controller.output(i);
    result.revision = controller.settings().revision;
    xQueueSend(responseQueue, &result, 0);
  }
  publishSnapshot(millis());
  delay(5);
}
