# PilotDeck v0.9.0 — sortie UDP compatible opentrack (MotionDeck)

## Télécharger
- **`PilotDeck-v0.9.0-windows-x64.zip`** — exécutable Windows (dézipper, `PilotDeck.exe`).
- `PilotDeck-v0.9.0-windows-x64-portable.zip` — plan B Python embarqué.
- `SHA256SUMS.txt`, `selftest.json`.

## Nouveauté : sortie UDP opentrack-compatible
- Réglages avancés → **« Sortie : »** : `TrackIR (MSFS)` (défaut) · **`UDP opentrack (MotionDeck)`** · `Les deux`.
- Format émis : un datagramme de **48 octets = `double[6]`** dans l'ordre de l'API opentrack
  `[TX, TY, TZ, Yaw, Pitch, Roll]` — translations en **cm**, rotations en **radians** —
  envoyé à **127.0.0.1:4242** à chaque cycle (120 Hz). C'est exactement ce qu'émet le module
  `proto-udp` d'opentrack (« UDP over network ») et ce qu'écoute MotionDeck en mode
  `opentrack(any tracker)`.
- **Mode UDP seul** : PilotDeck n'écrit plus dans FT_SharedMem et **ne touche pas au registre
  NPClient** — MotionDeck (ou un autre outil) reste l'unique écrivain TrackIR → pas de conflit.
- `Les deux` : Mirroir UDP tout en restant l'écrivain TrackIR (debug, enregistrement).
- Le réglage est pris en compte au **prochain démarrage**.

## Tests
- 4 nouveaux tests (`tests/test_udp.py`) : ordre/unités du paquet, **envoi UDP réel en loopback**
  (socket récepteur → unpack des 6 doubles), tolérance sans récepteur, `MultiWriter`.
- 69 tests au total, auto-test gelé 19/19.
