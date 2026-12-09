#include <PubSubClient.h>
#include <WebServer.h>
#include <WiFi.h>
#include <esp_now.h>
#include <esp_wifi.h>
#include "config.h"
#include "runtime.h"

namespace {
WebServer web(80);
Response recent[16];
unsigned recentNext = 0;

Response failedResponse(const Command &c, const char *reason) {
  Response r; r.id = c.id;
  snprintf(r.commandId, sizeof(r.commandId), "%s", c.commandId);
  snprintf(r.reason, sizeof(r.reason), "%s", reason);
  Snapshot snapshot;
  if (xQueuePeek(snapshotQueue, &snapshot, 0) == pdTRUE) {
    for (int i = 0; i < 4; ++i) r.outputs[i] = snapshot.outputs[i];
    r.revision = snapshot.settings.revision;
  }
  return r;
}

class BoundedClient : public WiFiClient {
 public:
  int connect(IPAddress ip, uint16_t port) override { return WiFiClient::connect(ip, port, 1000); }
  int connect(const char *host, uint16_t port) override {
    IPAddress ip; return ip.fromString(host) ? connect(ip, port) : 0;
  }
};

// Callback only validates envelope/sender and copies to a bounded queue.
void onSensor(const uint8_t *mac, const uint8_t *data, int length) {
  if (length != sizeof(EnvPacket) || memcmp(mac, config::sensorMac, 6) != 0) return;
  SensorMessage message{};
  memcpy(&message.packet, data, sizeof(message.packet));
  message.receivedAt = millis();
  if (relay::validPacket(message.packet)) xQueueOverwrite(sensorQueue, &message);
}

void restoreChannel() {
  const auto result = esp_wifi_set_channel(WIFI_CHANNEL, WIFI_SECOND_CHAN_NONE);
  if (result != ESP_OK) Serial.printf("channel restore error %d\n", result);
}

bool keepWifi() {
  static bool connecting = false, attempted = false;
  static uint32_t started = 0, lastAttempt = 0;
  const uint32_t now = millis();
  if (WiFi.status() == WL_CONNECTED) {
    if (WiFi.channel() == WIFI_CHANNEL) { connecting = false; return true; }
    WiFi.disconnect(false, false);
    connecting = false; attempted = true; lastAttempt = now;
    restoreChannel(); return false;
  }
  if (connecting) {
    if (now - started < 8000) return false;
    WiFi.disconnect(false, false); esp_wifi_scan_stop(); restoreChannel();
    connecting = false; lastAttempt = now; return false;
  }
  restoreChannel();
  if (attempted && now - lastAttempt < 30000) return false;
  attempted = true; lastAttempt = now;
  const int found = WiFi.scanNetworks(false, true, false, 120, WIFI_CHANNEL, WIFI_SSID);
  if (found < 0) esp_wifi_scan_stop();
  uint8_t bssid[6]{};
  bool matched = false;
  for (int i = 0; i < found; ++i)
    if (WiFi.SSID(i) == WIFI_SSID && WiFi.channel(i) == WIFI_CHANNEL) {
      memcpy(bssid, WiFi.BSSID(i), 6); matched = true; break;
    }
  WiFi.scanDelete(); restoreChannel();
  if (matched) {
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD, WIFI_CHANNEL, bssid);
    connecting = true; started = millis();
  }
  return false;
}

const char page[] PROGMEM = R"HTML(<!doctype html><html lang="vi"><meta charset="utf-8">
<meta name="viewport" content="width=device-width"><title>Relay local</title>
<style>body{font:16px system-ui;max-width:780px;margin:30px auto;padding:16px}button,input{padding:9px;margin:4px}td{padding:8px}pre{white-space:pre-wrap}#message{background:#eef;padding:12px}</style>
<h1>Điều khiển relay tại chỗ</h1><p>Bảo vệ nhiệt/ẩm luôn ưu tiên. RuleChain CoreIOT có thể đổi lại yêu cầu quạt; không có Manual override lâu dài.</p>
<p id="sensor">Đang tải…</p><table id="relays"></table>
<h2>Ngưỡng bảo vệ tại relay</h2><p>Thay đổi này không sửa ngưỡng LED YoloUNO hoặc RuleChain CoreIOT.</p>
<form id="settings"><label>Quạt bật trên <input id="ton" type="number" min="20" max="50" step="0.5" required></label><br>
<label>Nhả bảo vệ dưới <input id="toff" type="number" min="10" max="49" step="0.5" required></label><br>
<label>Hút ẩm bật trên <input id="hon" type="number" min="40" max="95" step="0.5" required></label><br>
<label>Nhả bảo vệ dưới <input id="hoff" type="number" min="20" max="94" step="0.5" required></label><br>
<button>Lưu ngưỡng</button></form><p id="revision"></p><pre id="message">Chưa có lệnh.</pre>
<script>
let state=null, loaded=false;
const names=['Quạt','Đèn phòng','Hút ẩm','Đèn báo động'];
async function refresh(){const r=await fetch('/api/state',{cache:'no-store'});if(!r.ok)throw Error('Mất kết nối hoặc chưa đăng nhập');state=await r.json();
 document.getElementById('sensor').textContent=state.sensor_available?`Nhiệt: ${state.temperature}°C; ẩm: ${state.humidity}%; tuổi mẫu: ${state.sensor_age_ms}ms${state.sensor_stale?' — MẤT SỐ ĐO':''}`:'Chưa nhận số đo hợp lệ';
 document.getElementById('relays').innerHTML=names.map((n,i)=>`<tr><td>${n}</td><td>${state['ch'+(i+1)]?'ON':'OFF'} — ${state['ch'+(i+1)+'_reason']}</td><td><button onclick="control(${i+1},true)">ON</button><button onclick="control(${i+1},false)">OFF</button></td></tr>`).join('');
 document.getElementById('revision').textContent=`Phiên bản ${state.config_revision}; lưu trữ: ${state.storage_ok?'OK':'LỖI, không lưu được thay đổi'}`;
 if(!loaded){for(const [id,k]of [['ton','temperature_on'],['toff','temperature_off'],['hon','humidity_on'],['hoff','humidity_off']])document.getElementById(id).value=state[k];loaded=true;}}
async function send(method,params){try{await refresh();const cid=Date.now().toString(16)+'-'+Math.random().toString(16).slice(2);const r=await fetch('/api/command',{method:'POST',headers:{'Content-Type':'application/json','X-Relay-Lease':state.lease},body:JSON.stringify({id:Date.now()%2147483647,command_id:cid,lease:state.lease,method,params})});if(!r.ok)throw Error(await r.text());
 for(let i=0;i<20;i++){await new Promise(r=>setTimeout(r,250));const answer=await fetch('/api/result?command_id='+encodeURIComponent(cid),{cache:'no-store'});if(answer.status===200){document.getElementById('message').textContent=JSON.stringify(await answer.json(),null,2);loaded=false;await refresh();return;}}throw Error('Chưa nhận xác nhận. Kiểm tra trạng thái trước khi thử lại.');
 }catch(e){document.getElementById('message').textContent=e.message;}}
function control(channel,state){send('setRelay',{channel,state});}
document.getElementById('settings').onsubmit=async e=>{e.preventDefault();try{await refresh();await send('setSafetyConfig',{revision:state.config_revision,temperature_on:Number(document.getElementById('ton').value),temperature_off:Number(document.getElementById('toff').value),humidity_on:Number(document.getElementById('hon').value),humidity_off:Number(document.getElementById('hoff').value)});}catch(error){document.getElementById('message').textContent=error.message;}};
refresh().catch(e=>document.getElementById('message').textContent=e.message);setInterval(()=>refresh().catch(e=>document.getElementById('sensor').textContent=e.message),2000);
</script></html>)HTML";

bool authorized() {
  if (web.authenticate(WEB_USERNAME, WEB_PASSWORD)) return true;
  web.requestAuthentication(); return false;
}
void sendDocument(int status, const JsonDocument &d) {
  String body; serializeJson(d, body);
  web.sendHeader("Cache-Control", "no-store");
  web.send(status, "application/json", body);
}
void beginWeb() {
  const char *headers[] = {"X-Relay-Lease"}; web.collectHeaders(headers, 1);
  web.on("/", HTTP_GET, [] { if (authorized()) web.send_P(200, "text/html; charset=utf-8", page); });
  web.on("/api/state", HTTP_GET, [] {
    if (!authorized()) return;
    Snapshot snapshot;
    if (xQueuePeek(snapshotQueue, &snapshot, 0) != pdTRUE) { web.send(503); return; }
    StaticJsonDocument<3072> d; snapshotJson(snapshot, d); sendDocument(200, d);
  });
  web.on("/api/result", HTTP_GET, [] {
    if (!authorized()) return;
    const String id = web.arg("command_id");
    for (const auto &r : recent) if (*r.commandId && id == r.commandId) {
      StaticJsonDocument<768> d; responseJson(r, d); sendDocument(200, d); return;
    }
    web.send(404, "application/json", "{\"reason\":\"not_ready_or_evicted\"}");
  });
  web.on("/api/command", HTTP_POST, [] {
    if (!authorized()) return;
    if (!web.hasArg("plain") || web.arg("plain").length() > 1024) { web.send(413); return; }
    StaticJsonDocument<1536> d;
    Command c;
    if (deserializeJson(d, web.arg("plain")) || !parseCommand(d.as<JsonVariantConst>(), c) ||
        web.header("X-Relay-Lease") != c.lease) { web.send(400, "text/plain", "invalid command"); return; }
    if (xQueueSend(commandQueue, &c, 0) != pdTRUE) { web.send(503, "text/plain", "queue full"); return; }
    web.send(202, "application/json", "{\"queued\":true}");
  });
  web.begin();
}
}

bool beginRadioAndReceiver() {
  WiFi.persistent(false);
  if (!WiFi.mode(WIFI_STA)) return false;
  WiFi.setAutoReconnect(false); WiFi.setSleep(false);
  Serial.printf("Node 2 MAC: %s; channel %d\n", WiFi.macAddress().c_str(), WIFI_CHANNEL);
  if (esp_wifi_set_channel(WIFI_CHANNEL, WIFI_SECOND_CHAN_NONE) != ESP_OK) return false;
  return esp_now_init() == ESP_OK && esp_now_register_recv_cb(onSensor) == ESP_OK;
}

void communicationTask(void *) {
  BoundedClient socket;
  PubSubClient mqtt(socket);
  mqtt.setServer(MQTT_HOST, MQTT_PORT); mqtt.setSocketTimeout(1); mqtt.setKeepAlive(15);
  if (!mqtt.setBufferSize(3072)) { Serial.println("MQTT buffer unavailable; safety remains active"); vTaskDelete(nullptr); return; }
  mqtt.setCallback([&](char *topic, uint8_t *payload, unsigned length) {
    if (strcmp(topic, config::command) != 0) return;
    StaticJsonDocument<1536> d;
    Command c;
    if (length > 1024 || deserializeJson(d, payload, length) || !parseCommand(d.as<JsonVariantConst>(), c)) {
      const Response r = failedResponse(c, "invalid_command");
      StaticJsonDocument<768> answer; responseJson(r, answer);
      char body[768]; serializeJson(answer, body, sizeof(body)); mqtt.publish(config::response, body);
      return;
    }
    if (xQueueSend(commandQueue, &c, 0) != pdTRUE) {
      const Response r = failedResponse(c, "queue_full");
      StaticJsonDocument<768> answer; responseJson(r, answer);
      char body[768]; serializeJson(answer, body, sizeof(body)); mqtt.publish(config::response, body);
    }
  });
  beginWeb();
  const String client = "relay_controller-" + WiFi.macAddress();
  uint32_t lastAttempt = 0, lastPublish = 0;
  bool attempted = false;
  for (;;) {
    const bool wifi = keepWifi();
    if (!wifi) { socket.stop(); attempted = false; }
    else if (!mqtt.connected() && (!attempted || millis() - lastAttempt >= 5000)) {
      attempted = true; lastAttempt = millis();
      if (mqtt.connect(client.c_str(), *MQTT_USERNAME ? MQTT_USERNAME : nullptr,
          *MQTT_USERNAME ? MQTT_PASSWORD : nullptr, config::status, 1, true, "offline")) {
        mqtt.subscribe(config::command, 1); mqtt.publish(config::status, "online", true);
        lastPublish = millis() - 2000;
      }
    }
    if (wifi) web.handleClient();
    if (mqtt.connected()) mqtt.loop();
    Response r;
    while (xQueueReceive(responseQueue, &r, 0) == pdTRUE) {
      recent[recentNext] = r; recentNext = (recentNext + 1) % 16;
      if (mqtt.connected()) {
        StaticJsonDocument<768> d; responseJson(r, d);
        char body[768]; serializeJson(d, body, sizeof(body)); mqtt.publish(config::response, body);
      }
      lastPublish = millis() - 2000;
    }
    if (mqtt.connected() && millis() - lastPublish >= 2000) {
      Snapshot snapshot;
      if (xQueuePeek(snapshotQueue, &snapshot, 0) == pdTRUE) {
        StaticJsonDocument<3072> d; snapshotJson(snapshot, d);
        char body[2400]; serializeJson(d, body, sizeof(body));
        mqtt.publish(config::telemetry, body, false); lastPublish = millis();
      }
    }
    vTaskDelay(pdMS_TO_TICKS(10));
  }
}
