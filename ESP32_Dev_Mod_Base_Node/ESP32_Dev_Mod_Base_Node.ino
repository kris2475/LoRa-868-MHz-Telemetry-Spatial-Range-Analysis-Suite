#include <Arduino.h>

// Define UART pins for the LoRa module on the Base node
// (Adjust these pin numbers if your Base node uses a different ESP32 board layout)
#define LORA_RX 16
#define LORA_TX 17

HardwareSerial lora(2);

void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.println("\n[BASE] Initializing LoRa Base Station...");

  // Initialize LoRa serial communication
  lora.begin(115200, SERIAL_8N1, LORA_RX, LORA_TX);
  delay(500);

  // Configure LoRa module settings (must match Roamer node parameters)
  sendAT("AT", 400);
  sendAT("AT+ADDRESS=2", 400);        // Base node address is 2
  sendAT("AT+NETWORKID=5", 400);      // Shared network ID
  sendAT("AT+BAND=868000000", 400);   // Frequency band
  sendAT("AT+CRFOP=14", 400);         // RF output power
  sendAT("AT+PARAMETER=12,7,1,4", 400); // Spreading factor, bandwidth, etc.
  
  Serial.println("[BASE] Ready and listening for incoming Roamer packets...");
}

void loop() {
  // Check for incoming packets from the Roamer node
  if (lora.available()) {
    String rx = lora.readStringUntil('\n');
    rx.trim();

    // RYLR896 format: +RCV=Address,Length,Data,RSSI,SNR
    if (rx.startsWith("+RCV=")) {
      // Print raw packet to Serial monitor (captured by your Python GUI logger)
      Serial.println("<-- RX: " + rx);

      // Parse out fields dynamically to extract the payload
      int firstComma = rx.indexOf(',');
      int secondComma = rx.indexOf(',', firstComma + 1);
      int thirdComma = rx.lastIndexOf(',', rx.lastIndexOf(',') - 1); // comma right before RSSI

      if (firstComma != -1 && secondComma != -1 && thirdComma != -1) {
        String address = rx.substring(5, firstComma);
        String lengthStr = rx.substring(firstComma + 1, secondComma);
        String payload = rx.substring(secondComma + 1, thirdComma);
        String rssi = rx.substring(thirdComma + 1, rx.lastIndexOf(','));
        String snr = rx.substring(rx.lastIndexOf(',') + 1);

        // Print clean breakdown to serial monitor
        Serial.println("     -> From Addr: " + address + " | Payload: " + payload + " | RSSI: " + rssi + " dBm | SNR: " + snr + " dB");

        // Prepare the acknowledgment message echoing the exact payload back
        String ackMsg = "ACK_" + payload;
        
        // Send ACK back to the roamer node (Address 1)
        String sendCmd = "AT+SEND=1," + String(ackMsg.length()) + "," + ackMsg;
        sendAT(sendCmd, 1500);
        Serial.println("     --> Sent ACK: " + ackMsg);
      }
    }
  }
}

// Helper function to send AT commands to the LoRa module and read responses
String sendAT(String cmd, int timeoutMs) {
  while (lora.available()) lora.read(); // Clear buffer
  lora.print(cmd + "\r\n");
  
  unsigned long start = millis();
  String reply = "";
  while (millis() - start < timeoutMs) {
    while (lora.available()) {
      char c = (char)lora.read();
      reply += c;
      if (c == '\n') {
        reply.trim();
        return reply;
      }
    }
  }
  reply.trim();
  return reply;
}





