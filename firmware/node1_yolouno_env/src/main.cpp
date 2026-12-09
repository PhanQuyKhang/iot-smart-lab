// Node 1 measures and distributes data; Node 2 owns relay protection.
#include "config.h"
#include "node.h"

namespace {
QueueHandle_t latest = nullptr;
void fatal(const char *reason) {
  Serial.println(reason);
  for (;;) delay(1000);
}
}

void setup() {
  Serial.begin(115200);  // do not wait for a USB monitor
  beginIndicator();
  beginSensor();
  if (!beginRadio()) fatal("fatal: radio/channel setup failed");
  if (!beginEspNow()) fatal("fatal: ESP-NOW setup failed");
  latest = xQueueCreate(1, sizeof(Sample));
  if (!latest) fatal("fatal: queue allocation failed");
  if (xTaskCreate(networkTask, "network", 6144, latest, 1, nullptr) != pdPASS)
    fatal("fatal: network task creation failed");
}

void loop() {
  static uint32_t sequence = 0;
  static TickType_t wake = xTaskGetTickCount();
  const Sample sample = readSensor(++sequence);
  showSample(sample);
  if (sample.valid) {
    const esp_err_t result = sendEspNow(sample.packet);
    Serial.printf("sample %lu: %.2f C, %.2f %%RH, esp-now queued=%s (%d)\n",
        (unsigned long)sequence, sample.packet.temperature, sample.packet.humidity,
        result == ESP_OK ? "yes" : "no", result);
  } else {
    // Do not refresh the relay's last-good timestamp with invalid readings.
    Serial.printf("sample %lu: sensor error %d; no ESP-NOW reading sent\n",
                  (unsigned long)sequence, sample.sensorError);
  }
  xQueueOverwrite(latest, &sample);
  vTaskDelayUntil(&wake, pdMS_TO_TICKS(config::sampleMs));
}
