# Changelog

Le format suit [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/) et
[SemVer](https://semver.org/lang/fr/).

## [0.2.0] — 2026-12-30

Première version utilisable.

### Ajouté
- Moteur de head tracking webcam : MediaPipe Face Landmarker → pose 6DoF (yaw, pitch, roll, X, Y, Z).
- Lissage One-Euro adaptatif par axe (curseur Fluidité), zone morte, sensibilité, limite douce (tanh).
- Inversion par axe (lacet, tangage, roulis, X, Y, Z) dans le mode Avancé.
- Auto-neutre au démarrage, recentrage F9, pause/reprise F10 (raccourcis globaux Windows).
- Sortie TrackIR/FreeTrack : écriture de `FT_SharedMem` (layout 108 octets identique à opentrack)
  + pont `NPClient64.dll` (opentrack, licence ISC).
- Gestion propre du hook NPClient : sauvegarde, écriture, restauration à la fermeture.
- Interface PySide6 sombre : cadran de pose, lecture temps réel, aperçu caméra, réglages rapides,
  mode avancé, conseils, pied de page.
- Assistant de premier lancement en 3 étapes (caméra → éclairage → position de vol).
- Diagnostic intégré (auto-test + copie du rapport).
- Auto-test sans interface : `PilotDeck-tools.exe --self-test`.
- CI GitHub Actions (tests Linux, build Windows + auto-test de l'exe gelé, release sur tag).
- Packaging PyInstaller onedir (GUI + console tools), icône.

### Limites connues
- Pas d'auto-pause dans les menus, pas de profils par avion (voir roadmap 0.3.0).
- Pas de signature de code (avertissement SmartScreen).
- Testé en vol uniquement sur Windows avec une webcam réelle ; la CI valide le reste.

[0.2.0]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.2.0
