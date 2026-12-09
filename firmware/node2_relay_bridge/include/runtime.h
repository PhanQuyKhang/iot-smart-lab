#pragma once
#ifdef ARDUINO
#include <Arduino.h>
#else
#include <stdint.h>
using QueueHandle_t = void *;
#endif
#include <ArduinoJson.h>
#include "controller.h"

enum class Operation : uint8_t { SetRelay, Configure };
struct Command {
  int id = 0;
  char commandId[64]{}, lease[24]{}, source[24]{};
  Operation operation = Operation::SetRelay;
  int channel = 0;
  bool state = false;
  relay::Settings settings{};
};
struct Response {
  int id = 0;
  char commandId[64]{}, reason[48]{};
  bool success = false;
  bool replayed = false;
  bool outputs[4]{};
  uint32_t revision = 0;
};
struct SensorMessage { EnvPacket packet; uint32_t receivedAt; };
struct Snapshot {
  bool outputs[4]{}, locked[4]{}, hasSample = false, stale = false, storageOk = false;
  float temperature = 0, humidity = 0;
  uint32_t age = 0, sequence = 0, uptime = 0;
  relay::Settings settings{};
  char reasons[4][32]{}, lease[24]{};
  char commandIds[4][64]{}, sources[4][24]{};
};

extern QueueHandle_t sensorQueue, commandQueue, responseQueue, snapshotQueue;
bool parseCommand(JsonVariantConst root, Command &out);
void snapshotJson(const Snapshot &s, JsonDocument &doc);
void responseJson(const Response &r, JsonDocument &doc);
void communicationTask(void *);
bool beginRadioAndReceiver();
