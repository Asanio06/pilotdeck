# PilotDeck v0.5.1 — instance unique + réinitialisation des réglages

Correctif court après la 0.5.0.

## Télécharger
- **`PilotDeck-v0.5.1-windows-x64.zip`** — exécutable Windows (dézipper, `PilotDeck.exe`).
- `PilotDeck-v0.5.1-windows-x64-portable.zip` — variante Python embarqué (plan B).
- `SHA256SUMS.txt`, `selftest.json`.

## Nouveautés
- **Instance unique** : lancer un second PilotDeck ne casse plus le suivi — un message
  prévient et l'app s'arrête (évite deux écrivains dans la mémoire partagée TrackIR).
- **Réinitialiser les réglages** : lien dans « Réglages avancés… » → remet sensibilité,
  fluidité, zone morte, gains, expo et inversions aux valeurs d'usine (le profil de l'avion
  actif repart des défauts ; caméra, touches, Sim et profils des autres avions intacts).

## Pour mémoire (0.5.0)
Profils par avion (SimConnect), expo, boutons joystick (winmm), cadre visage, réglages
avancés dans une fenêtre dédiée.
