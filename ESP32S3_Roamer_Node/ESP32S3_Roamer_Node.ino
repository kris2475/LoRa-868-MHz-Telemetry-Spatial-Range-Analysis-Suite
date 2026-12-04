#include <Arduino.h>
#include <FS.h>
#include <SD_MMC.h>
#include <TinyGPS++.h>
#include "esp_lcd_panel_io.h"
#include "esp_lcd_panel_vendor.h"
#include "esp_lcd_panel_ops.h"
#include "esp_lcd_sh8601.h"

#define LORA_RX     13
#define LORA_TX     14

#define GPS_RX      16
#define GPS_TX      38

#define SD_PIN_CLK  9
#define SD_PIN_CMD  42
#define SD_PIN_D0   8

#define LCD_HOST     SPI2_HOST
#define LCD_CS       (GPIO_NUM_6)
#define LCD_PCLK     (GPIO_NUM_47)
#define LCD_D0       (GPIO_NUM_18)
#define LCD_D1       (GPIO_NUM_7)
#define LCD_D2       (GPIO_NUM_48)
#define LCD_D3       (GPIO_NUM_5)
#define LCD_RST      (GPIO_NUM_17)
#define LCD_W        536
#define LCD_H        240

#define C_BLACK   0x0000
#define C_WHITE   0xFFFF
#define C_GREEN   0xE007
#define C_YELLOW  0xE0FF
#define C_CYAN    0xFF07
#define C_BLUE    0x1F00
#define C_ORANGE  0x20FD

esp_lcd_panel_handle_t panel = NULL;
uint16_t *fb = NULL;
HardwareSerial lora(2);
HardwareSerial gpsSerial(1);
TinyGPSPlus gps;

unsigned long lastPing = 0;
unsigned long lastSdFlush = 0;
uint32_t pingCount = 0, ackCount = 0;
bool sdOk = false;
const char* logPath = "/lora_gps_log.csv";
String sdBuffer = "";

String txStatus = "INIT LORA/GPS...";
String rxDisplayStatus = "ACK: WAITING... | RSSI: -- | SNR: --";
String gpsStatus = "GPS: NO FIX (SEARCHING)";
uint16_t txCol = C_CYAN, ackCol = C_YELLOW;

const uint8_t font5x7[] = {
  0x00,0x00,0x00,0x00,0x00, 0x00,0x00,0x5F,0x00,0x00, 0x00,0x07,0x00,0x07,0x00, 0x14,0x7F,0x14,0x7F,0x14,
  0x24,0x2A,0x7F,0x2A,0x12, 0x23,0x13,0x08,0x64,0x62, 0x36,0x49,0x55,0x22,0x50, 0x00,0x05,0x03,0x00,0x00,
  0x00,0x1C,0x22,0x41,0x00, 0x00,0x41,0x22,0x1C,0x00, 0x14,0x08,0x3E,0x08,0x14, 0x08,0x08,0x3E,0x08,0x08,
  0x00,0x50,0x30,0x00,0x00, 0x08,0x08,0x08,0x08,0x08, 0x00,0x60,0x60,0x00,0x00, 0x20,0x10,0x08,0x04,0x02,
  0x3E,0x51,0x49,0x45,0x3E, 0x00,0x42,0x7F,0x40,0x00, 0x42,0x61,0x51,0x49,0x46, 0x21,0x41,0x45,0x4B,0x31,
  0x18,0x14,0x12,0x7F,0x10, 0x27,0x45,0x45,0x45,0x39, 0x3C,0x4A,0x49,0x49,0x30, 0x01,0x71,0x09,0x05,0x03,
  0x36,0x49,0x49,0x49,0x36, 0x06,0x49,0x49,0x29,0x1E, 0x00,0x36,0x36,0x00,0x00, 0x00,0x56,0x36,0x00,0x00,
  0x08,0x14,0x22,0x41,0x00, 0x14,0x14,0x14,0x14,0x14, 0x00,0x41,0x22,0x14,0x08, 0x02,0x01,0x51,0x09,0x06,
  0x32,0x49,0x79,0x41,0x3E, 0x7E,0x11,0x11,0x11,0x7E, 0x7F,0x49,0x49,0x49,0x36, 0x3E,0x41,0x41,0x41,0x22,
  0x7F,0x41,0x41,0x22,0x1C, 0x7F,0x49,0x49,0x49,0x41, 0x7F,0x09,0x09,0x09,0x01, 0x3E,0x41,0x49,0x49,0x7A,
  0x7F,0x08,0x08,0x08,0x7F, 0x00,0x41,0x7F,0x41,0x00, 0x20,0x40,0x41,0x3F,0x01, 0x7F,0x08,0x14,0x22,0x41,
  0x7F,0x40,0x40,0x40,0x40, 0x7F,0x02,0x0C,0x02,0x7F, 0x7F,0x04,0x08,0x10,0x7F, 0x3E,0x41,0x41,0x41,0x3E,
  0x7F,0x09,0x09,0x09,0x06, 0x3E,0x41,0x51,0x21,0x5E, 0x7F,0x09,0x19,0x29,0x46, 0x46,0x49,0x49,0x49,0x31,
  0x01,0x01,0x7F,0x01,0x01, 0x3F,0x40,0x40,0x40,0x3F, 0x1F,0x20,0x40,0x20,0x1F, 0x3F,0x40,0x38,0x40,0x3F,
  0x63,0x14,0x08,0x14,0x63, 0x07,0x08,0x70,0x08,0x07, 0x61,0x51,0x49,0x45,0x43
};

void fillRect(int x, int y, int w, int h, uint16_t col) {
  for (int j = y; j < y + h && j < LCD_H; j++)
    for (int i = x; i < x + w && i < LCD_W; i++) fb[j * LCD_W + i] = col;
}

void drawText(int x, int y, const char *s, uint16_t col, int sc) {
  while (*s) {
    char c = toupper(*s++);
    if (c >= 32 && c <= 90) {
      for (int i = 0; i < 5; i++) {
        uint8_t line = font5x7[(c - 32) * 5 + i];
        for (int j = 0; j < 7; j++)
          if (line & (1 << j)) fillRect(x + i * sc, y + j * sc, sc, sc, col);
      }
    }
    x += 6 * sc;
  }
}

String getTimestamp() {
  unsigned long sec = millis() / 1000;
  unsigned long h = sec / 3600;
  unsigned long m = (sec % 3600) / 60;
  unsigned long s = sec % 60;
  return (h < 10 ? "0" : "") + String(h) + ":" + (m < 10 ? "0" : "") + String(m) + ":" + (s < 10 ? "0" : "") + String(s);
}

void initSDCard() {
  SD_MMC.setPins(SD_PIN_CLK, SD_PIN_CMD, SD_PIN_D0);
  if (!SD_MMC.begin("/sdcard", true)) {
    Serial.println("[SD] Mount failed or no SD card.");
    sdOk = false;
    return;
  }
  sdOk = true;
  if (!SD_MMC.exists(logPath)) {
    File f = SD_MMC.open(logPath, FILE_WRITE);
    if (f) { f.println("Timestamp,Direction,Payload,RSSI,SNR"); f.close(); }
  }
}

void logToSD(String dir, String payload, String ex1, String ex2) {
  if (!sdOk) return;
  String row = getTimestamp() + "," + dir + "," + payload + "," + ex1 + "," + ex2;
  sdBuffer += row + "\n";
  Serial.println("[BUFFERED] " + row);
}

void checkSdFlush() {
  if (!sdOk) return;
  if (millis() - lastSdFlush >= 60000 && sdBuffer.length() > 0) {
    lastSdFlush = millis();
    File f = SD_MMC.open(logPath, FILE_APPEND);
    if (f) {
      f.print(sdBuffer);
      f.close();
      Serial.println("[SD] Flushed buffer batch to card successfully.");
      sdBuffer = "";
    } else {
      Serial.println("[SD] Error opening file for buffer flush!");
    }
  }
}

void renderScreen() {
  memset(fb, 0, LCD_W * LCD_H * 2);
  
  fillRect(0, 0, LCD_W, 36, C_BLUE);
  drawText(12, 10, ("ROAMER | ACKS:" + String(ackCount) + "/" + String(pingCount)).c_str(), C_WHITE, 2);
  drawText(410, 10, sdOk ? "SD: OK" : "SD: ERR", sdOk ? C_GREEN : C_ORANGE, 2);

  drawText(12, 50, ("TX: " + txStatus).c_str(), txCol, 2);
  drawText(12, 92, ("RX: " + rxDisplayStatus).c_str(), ackCol, 2);
  drawText(12, 134, gpsStatus.c_str(), C_YELLOW, 2);

  drawText(12, 195, ("UPTIME: " + getTimestamp()).c_str(), C_WHITE, 2);

  esp_lcd_panel_draw_bitmap(panel, 0, 0, LCD_W, LCD_H, fb);
}

String sendAT(String cmd, int timeoutMs) {
  while (lora.available()) lora.read();
  lora.print(cmd + "\r\n");
  unsigned long start = millis();
  String reply = "";
  while (millis() - start < timeoutMs) {
    while (lora.available()) {
      char c = (char)lora.read();
      reply += c;
      if (c == '\n') { reply.trim(); return reply; }
    }
  }
  reply.trim();
  return reply;
}

void sendTelemetry() {
  pingCount++;
  
  String gpsData = "";
  if (gps.location.isValid() && gps.location.isUpdated()) {
    float lat = gps.location.lat();
    float lon = gps.location.lng();
    uint32_t sats = gps.satellites.value();
    float hdop = gps.hdop.hdop();
    
    gpsData = String(lat, 6) + "_" + String(lon, 6) + "_Sats" + String(sats) + "_HDOP" + String(hdop, 1) + "_N" + String(pingCount);
    gpsStatus = "GPS: FIX | Sats: " + String(sats) + " | HDOP: " + String(hdop, 1);
    txCol = C_GREEN;
  } else {
    uint32_t satsFound = gps.satellites.value();
    
    gpsData = "NO_FIX_Sats" + String(satsFound) + "_N" + String(pingCount);
    
    if (satsFound > 0) {
      gpsStatus = "GPS: SEARCHING (" + String(satsFound) + " sats visible)";
    } else {
      gpsStatus = "GPS: NO LOCK / NO SATELLITES";
    }
    txCol = C_ORANGE;
  }

  String msg = "AUT_" + gpsData;
  String reply = sendAT("AT+SEND=2," + String(msg.length()) + "," + msg, 3000);
  String st = reply.length() ? reply : "TIMEOUT";

  txStatus = msg + " [" + st + "]";
  Serial.println("--> TX: " + txStatus);
  logToSD("TX", msg, st, "-");
  renderScreen();
}

static const sh8601_lcd_init_cmd_t init_cmds[] = {
  {0x11, (uint8_t[]){0x00}, 0, 120}, {0x36, (uint8_t[]){0xF0}, 1, 0},
  {0x3A, (uint8_t[]){0x55}, 1, 0},   {0x2A, (uint8_t[]){0x00,0x00,0x02,0x17}, 4, 0},
  {0x2B, (uint8_t[]){0x00,0x00,0x00,0xEF}, 4, 0}, {0x51, (uint8_t[]){0x00}, 1, 10},
  {0x29, (uint8_t[]){0x00}, 0, 10},  {0x51, (uint8_t[]){0xFF}, 1, 0},
};

void setup() {
  Serial.begin(115200);
  fb = (uint16_t *)heap_caps_malloc(LCD_W * LCD_H * 2, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);

  spi_bus_config_t buscfg = {};
  buscfg.sclk_io_num = LCD_PCLK; buscfg.data0_io_num = LCD_D0; buscfg.data1_io_num = LCD_D1;
  buscfg.data2_io_num = LCD_D2;  buscfg.data3_io_num = LCD_D3;
  buscfg.max_transfer_sz = LCD_W * LCD_H * 2;
  ESP_ERROR_CHECK(spi_bus_initialize(LCD_HOST, &buscfg, SPI_DMA_CH_AUTO));

  esp_lcd_panel_io_handle_t io = NULL;
  esp_lcd_panel_io_spi_config_t iocfg = {};
  iocfg.cs_gpio_num = LCD_CS; iocfg.dc_gpio_num = -1; iocfg.pclk_hz = 40000000;
  iocfg.trans_queue_depth = 10; iocfg.lcd_cmd_bits = 32; iocfg.lcd_param_bits = 8;
  iocfg.flags.quad_mode = true;
  ESP_ERROR_CHECK(esp_lcd_new_panel_io_spi((esp_lcd_spi_bus_handle_t)LCD_HOST, &iocfg, &io));

  sh8601_vendor_config_t vcfg = { .init_cmds = init_cmds, .init_cmds_size = sizeof(init_cmds)/sizeof(init_cmds[0]), .flags = { .use_qspi_interface = 1 } };
  esp_lcd_panel_dev_config_t pcfg = {};
  pcfg.reset_gpio_num = LCD_RST; pcfg.rgb_ele_order = LCD_RGB_ELEMENT_ORDER_RGB;
  pcfg.bits_per_pixel = 16; pcfg.vendor_config = &vcfg;
  ESP_ERROR_CHECK(esp_lcd_new_panel_sh8601(io, &pcfg, &panel));
  ESP_ERROR_CHECK(esp_lcd_panel_reset(panel));
  ESP_ERROR_CHECK(esp_lcd_panel_init(panel));
  ESP_ERROR_CHECK(esp_lcd_panel_disp_on_off(panel, true));

  initSDCard();
  renderScreen();

  lora.begin(115200, SERIAL_8N1, LORA_RX, LORA_TX);
  gpsSerial.begin(9600, SERIAL_8N1, GPS_RX, GPS_TX);
  
  delay(200);
  sendAT("AT", 400);
  sendAT("AT+ADDRESS=1", 400);
  sendAT("AT+NETWORKID=5", 400);
  sendAT("AT+BAND=868000000", 400);
  sendAT("AT+CRFOP=14", 400);
  sendAT("AT+PARAMETER=12,7,1,4", 400);
  txStatus = "LORA READY";
  renderScreen();
}

void loop() {
  while (gpsSerial.available()) {
    char c = gpsSerial.read();
    gps.encode(c);
  }

  checkSdFlush();

  if (lora.available()) {
    String rx = lora.readStringUntil('\n');
    rx.trim();
    if (rx.startsWith("+RCV=")) {
      ackCount++;
      int firstComma = rx.indexOf(',');
      int secondComma = rx.indexOf(',', firstComma + 1);
      int lastComma   = rx.lastIndexOf(',');
      int secondLast  = rx.lastIndexOf(',', lastComma - 1);

      String fullPayload = rx.substring(secondComma + 1, secondLast);
      String rssi = rx.substring(secondLast + 1, lastComma);
      String snr  = rx.lastIndexOf(',') != -1 ? rx.substring(lastComma + 1) : "";
      
      int nIndex = fullPayload.lastIndexOf("_N");
      String packetId = (nIndex != -1) ? fullPayload.substring(nIndex + 1) : "OK";

      rxDisplayStatus = packetId + " | RSSI: " + rssi + " dBm | SNR: " + snr + " dB";
      ackCol = C_GREEN;

      Serial.println("  <-- RX ACK: " + rx);
      logToSD("RX", fullPayload, rssi + "dBm", snr + "dB");
      renderScreen();
    }
  }

  if (millis() - lastPing >= 10000) {
    lastPing = millis();
    sendTelemetry();
  }
}
















