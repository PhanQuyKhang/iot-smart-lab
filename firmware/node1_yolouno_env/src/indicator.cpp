#include <Adafruit_NeoPixel.h>
#include "config.h"
#include "node.h"

namespace { Adafruit_NeoPixel pixel(1, config::rgb, NEO_GRB + NEO_KHZ800); }

void beginIndicator() {
  pixel.begin();
  pixel.clear();
  pixel.show();
}

void showSample(const Sample &sample) {
  uint32_t color;
  if (!sample.valid) color = pixel.Color(30, 20, 0);
  else if (!sample.packet.alert) color = pixel.Color(0, 30, 0);
  else color = pixel.Color((sample.packet.alert & 1) ? 30 : 0, 0,
                           (sample.packet.alert & 2) ? 30 : 0);
  pixel.setPixelColor(0, color);
  pixel.show();
}
