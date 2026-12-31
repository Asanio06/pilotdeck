/*
 * PilotDeck — firmware gyroscope USB (Arduino Uno/Nano + MPU-6050 sur I2C).
 *
 * Envoie sur le port série (115200 bauds) une ligne par échantillon (~200 Hz) :
 *
 *     G <yaw> <pitch> <roll>
 *
 * vitesses angulaires en °/s, convention PilotDeck :
 *     yaw   positif = tête tournée à GAUCHE
 *     pitch positif = tête LEVÉE
 *     roll  positif = tête PENCHÉE à GAUCHE
 *
 * Câblage : VCC → 5V (module 3.3V toléré), GND → GND, SDA → A4, SCL → A5 (Uno/Nano).
 * Réglage des axes : modifiez AXE_* / SIGN_* ci-dessous puis vérifiez en tournant la tête :
 *     tête à gauche  → yaw doit AUGMENTER ;
 *     tête levée     → pitch doit AUGMENTER ;
 *     tête penchée à gauche → roll doit AUGMENTER.
 *
 * Dépendance : bibliothèque Wire uniquement (lecture directe des registres du MPU-6050).
 * Côté PilotDeck : settings.json → "gyro_enabled": true, "gyro_port": "COM3",
 * "gyro_baud": 115200 ; installer pyserial (déjà inclus dans le bundle portable).
 */
#include <Wire.h>

static const uint8_t MPU = 0x68;              // adresse I2C (AD0 → GND)

// Correspondance des axes : index 0 = X, 1 = Y, 2 = Z (registres du MPU-6050)
static const uint8_t AXE_YAW = 2;             // essayer 0, 1 ou 2 selon l'orientation du module
static const uint8_t AXE_PITCH = 0;
static const uint8_t AXE_ROLL = 1;
static const float SIGN_YAW = 1.0;            // inverser (+/-1) si l'axe tourne à l'envers
static const float SIGN_PITCH = 1.0;
static const float SIGN_ROLL = 1.0;

static const float LSB_PER_DPS = 131.0;       // ±250 °/s → 131 LSB/(°/s)

static void writeReg(uint8_t reg, uint8_t val) {
  Wire.beginTransmission(MPU);
  Wire.write(reg);
  Wire.write(val);
  Wire.endTransmission(true);
}

void setup() {
  Serial.begin(115200);
  Wire.begin();
  writeReg(0x6B, 0x00);      // PWR_MGMT_1 : réveil
  writeReg(0x1B, 0x00);      // GYRO_CONFIG : ±250 °/s
  writeReg(0x1A, 0x01);      // CONFIG : filtre passe-bas ~184 Hz (bruit)
  delay(100);
}

void loop() {
  static uint32_t last_us = 0;
  if (micros() - last_us < 5000UL) {   // ~200 Hz
    return;
  }
  last_us = micros();

  Wire.beginTransmission(MPU);
  Wire.write(0x43);                    // GYRO_XOUT_H (X, Y, Z sur 6 octets)
  Wire.endTransmission(false);
  Wire.requestFrom(MPU, (uint8_t)6, (uint8_t)true);
  int16_t gx = (Wire.read() << 8) | Wire.read();
  int16_t gy = (Wire.read() << 8) | Wire.read();
  int16_t gz = (Wire.read() << 8) | Wire.read();

  float g[3] = { gx / LSB_PER_DPS, gy / LSB_PER_DPS, gz / LSB_PER_DPS };
  float yaw = g[AXE_YAW] * SIGN_YAW;
  float pitch = g[AXE_PITCH] * SIGN_PITCH;
  float roll = g[AXE_ROLL] * SIGN_ROLL;

  Serial.print("G ");
  Serial.print(yaw, 1);
  Serial.print(' ');
  Serial.print(pitch, 1);
  Serial.print(' ');
  Serial.println(roll, 1);
}
