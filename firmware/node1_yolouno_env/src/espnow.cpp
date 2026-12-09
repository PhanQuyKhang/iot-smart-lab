#include <esp_now.h>
#include <esp_wifi.h>
#include "config.h"
#include "node.h"

namespace { constexpr uint8_t broadcast[6] = {0xff, 0xff, 0xff, 0xff, 0xff, 0xff}; }

bool beginEspNow() {
  if (esp_now_init() != ESP_OK) return false;
  esp_now_peer_info_t peer{};
  memcpy(peer.peer_addr, broadcast, sizeof(broadcast));
  peer.channel = WIFI_CHANNEL;
  peer.ifidx = WIFI_IF_STA;
  peer.encrypt = false;
  return esp_now_add_peer(&peer) == ESP_OK;
}

esp_err_t sendEspNow(const EnvPacket &packet) {
  uint8_t channel;
  wifi_second_chan_t secondary;
  if (esp_wifi_get_channel(&channel, &secondary) != ESP_OK || channel != WIFI_CHANNEL)
    return ESP_ERR_INVALID_STATE;
  // ESP_OK means queued, not delivered/processed by Node 2.
  return esp_now_send(broadcast, reinterpret_cast<const uint8_t *>(&packet), sizeof(packet));
}
