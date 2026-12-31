# PilotDeck v0.16.0 — gyroscope USB optionnel : prédiction haute fréquence (issue #17)

## Principe (fusion simple, sans Kalman)
- **La caméra** donne la pose absolue (60–90 Hz, bruitée). **Le gyro** donne la vitesse
  angulaire à 100–1000 Hz. Le writer 120 Hz **intègre les °/s entre le timestamp de la pose
  caméra et l'instant d'écriture** (`GyroBuffer.delta_since(ts, now)`) et ajoute ce delta aux
  rotations : la dérive du gyro est effacée à chaque nouvelle pose caméra ; la translation garde
  l'extrapolation linéaire bornée habituelle. Sans gyro : comportement inchangé à l'identique.

## Ce qui est livré
- `pilotdeck/gyro.py` : `parse_gyro_line` (ligne `G <yaw> <pitch> <roll>` en °/s), `GyroBuffer`
  (anneau 512 échantillons horodatés `perf_counter`, intégration trapèzes, échantillons de plus
  de 0,5 s ignorés, `None` si pas de données → repli extrapolation), `GyroReader` (thread
  pyserial, lignes invalides ignorées, erreurs consignées).
- Engine : démarrage du lecteur si `gyro_enabled` + `gyro_port` ; le writer 120 Hz utilise le
  delta gyro pour yaw/pitch/roll quand disponible ; statut `gyro` (`enabled`, `count`, `age_ms`,
  `error`).
- Réglages (`settings.json`) : `"gyro_enabled": false`, `"gyro_port": "COM3"`,
  `"gyro_baud": 115200`. `pyserial>=3.5` ajouté aux dépendances (bundle portable inclus).
- **Firmware de référence** : `scripts/gyro_firmware_arduino.ino` (Arduino Uno/Nano + MPU-6050,
  I2C, ~200 Hz, réglage des axes/signes par constantes, convention PilotDeck documentée).

## Tests
- `tests/test_gyro.py` (5) → **108 tests** : parsing, intégration à débit constant (9,0° pour
  90°/s sur 0,1 s), trapèzes sur intervalle partiel (0,5 + 1,5 = 2,0°), données insuffisantes /
  périmées → `None`, âge et `clear()`.
- Auto-test 15/15 source, 19/19 gelé.

## Mise en route
1. Flasher `scripts/gyro_firmware_arduino.ino` (IDE Arduino, 115200 bauds), vérifier les axes
   (tête à gauche → yaw doit monter).
2. `settings.json` : `gyro_enabled: true`, `gyro_port: "COM3"`.
3. Relancer PilotDeck : `pilotdeck.log` affiche « gyro : lecture de COM3 à 115200 bauds ».
