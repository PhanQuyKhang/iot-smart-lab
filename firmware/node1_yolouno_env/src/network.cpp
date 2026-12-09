#include <PubSubClient.h>
#include <WiFi.h>
#include <esp_system.h>
#include <esp_wifi.h>
#include "config.h"
#include "node.h"

namespace {
// Only the networking task accesses Wi-Fi connection state and this socket.
// Numeric LAN IP avoids a potentially long DNS lookup when Internet is absent.
class BoundedClient : public WiFiClient {
 public:
  int connect(IPAddress ip, uint16_t port) override {
    return WiFiClient::connect(ip, port, 1000);
  }
  int connect(const char *host, uint16_t port) override {
    IPAddress ip;
    return ip.fromString(host) ? connect(ip, port) : 0;
  }
};

void restoreChannel() {
  const esp_err_t result = esp_wifi_set_channel(WIFI_CHANNEL, WIFI_SECOND_CHAN_NONE);
  if (result != ESP_OK) Serial.printf("wifi: restore channel failed (%d)\n", result);
}

bool keepWifi() {
  static bool connecting = false;
  static uint32_t attemptStarted = 0;
  static uint32_t lastAttempt = 0;
  static bool attempted = false;
  const uint32_t now = millis();

  if (WiFi.status() == WL_CONNECTED) {
    if (WiFi.channel() == WIFI_CHANNEL) {
      if (connecting) Serial.printf("wifi: connected on channel %d\n", WIFI_CHANNEL);
      connecting = false;
      return true;
    }
    Serial.println("wifi: wrong channel; refusing connection to protect ESP-NOW");
    WiFi.disconnect(false, false);  // leave radio on
    connecting = false;
    lastAttempt = now;
    attempted = true;
    restoreChannel();
    return false;
  }

  if (connecting) {
    if (now - attemptStarted < config::wifiAttemptMs) return false;
    WiFi.disconnect(false, false);
    esp_wifi_scan_stop();
    restoreChannel();
    connecting = false;
    lastAttempt = now;
    Serial.println("wifi: connection timed out; ESP-NOW only until next retry");
    return false;
  }
  restoreChannel();
  if (attempted && now - lastAttempt < config::wifiRetryMs) return false;
  attempted = true;
  lastAttempt = now;

  // Probe only the configured channel, not an all-channel reconnect scan.
  const int found = WiFi.scanNetworks(false, true, false, 120, WIFI_CHANNEL, WIFI_SSID);
  if (found < 0) esp_wifi_scan_stop();
  uint8_t bssid[6]{};
  bool matched = false;
  for (int i = 0; i < found; ++i) {
    if (WiFi.SSID(i) == WIFI_SSID && WiFi.channel(i) == WIFI_CHANNEL) {
      memcpy(bssid, WiFi.BSSID(i), sizeof(bssid));
      matched = true;
      break;
    }
  }
  WiFi.scanDelete();
  restoreChannel();
  if (!matched) {
    Serial.println("wifi: router not found on fixed channel; ESP-NOW only");
    return false;
  }
  // A fixed BSSID/channel limits association search; AP must not auto-change channel.
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD, WIFI_CHANNEL, bssid);
  connecting = true;
  attemptStarted = millis();
  return false;
}
}

bool beginRadio() {
  WiFi.persistent(false);
  if (!WiFi.mode(WIFI_STA)) return false;
  WiFi.setAutoReconnect(false);
  WiFi.setSleep(false);
  Serial.printf("node1 MAC: %s; fixed channel: %d\n", WiFi.macAddress().c_str(), WIFI_CHANNEL);
  return esp_wifi_set_channel(WIFI_CHANNEL, WIFI_SECOND_CHAN_NONE) == ESP_OK;
}

void networkTask(void *latestQueue) {
  const auto latest = static_cast<QueueHandle_t>(latestQueue);
  BoundedClient socket;
  PubSubClient mqtt(socket);
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setSocketTimeout(1);
  mqtt.setKeepAlive(15);
  if (!mqtt.setBufferSize(512)) {
    Serial.println("mqtt: buffer allocation failed; sensor/ESP-NOW will continue");
    vTaskDelete(nullptr);
    return;
  }
  const uint32_t bootId = esp_random();
  const String clientId = "env_sensor-" + WiFi.macAddress();
  uint32_t lastMqttAttempt = 0;
  uint32_t publishedSequence = 0;
  bool attemptedMqtt = false;
  bool published = false;

  for (;;) {
    if (!keepWifi()) {
      socket.stop();  // invalidate dead TCP connection, without waiting for MQTT
      attemptedMqtt = false;
      vTaskDelay(pdMS_TO_TICKS(50));
      continue;
    }
    if (!mqtt.connected()) {
      if (!attemptedMqtt || millis() - lastMqttAttempt >= config::mqttRetryMs) {
        attemptedMqtt = true;
        lastMqttAttempt = millis();
        const bool connected = mqtt.connect(clientId.c_str(),
            MQTT_USERNAME[0] ? MQTT_USERNAME : nullptr,
            MQTT_USERNAME[0] ? MQTT_PASSWORD : nullptr,
            config::statusTopic, 1, true, "offline");
        if (connected) {
          mqtt.publish(config::statusTopic, "online", true);
          published = false;  // republish latest fresh sample once on reconnect
          Serial.println("mqtt: connected");
        } else Serial.printf("mqtt: connect failed, state=%d\n", mqtt.state());
      }
    }
    if (mqtt.connected()) {
      mqtt.loop();
      Sample sample;
      if (xQueuePeek(latest, &sample, 0) == pdTRUE &&
          (!published || sample.packet.seq != publishedSequence) &&
          isFresh(sample, millis(), config::maxPublishAgeMs)) {
        char json[320];
        if (encodeTelemetry(sample, bootId, millis(), json, sizeof(json)) &&
            mqtt.publish(config::telemetryTopic, json, false)) {
          publishedSequence = sample.packet.seq;
          published = true;
        }
      }
    }
    vTaskDelay(pdMS_TO_TICKS(50));
  }
}
