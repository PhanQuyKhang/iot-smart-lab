#pragma once
#include <Arduino.h>
#include "sample.h"

void beginSensor();
Sample readSensor(uint32_t sequence);
void beginIndicator();
void showSample(const Sample &sample);
bool beginEspNow();
esp_err_t sendEspNow(const EnvPacket &packet);
bool beginRadio();
void networkTask(void *latestQueue);
