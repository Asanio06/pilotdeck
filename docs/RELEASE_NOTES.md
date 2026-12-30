# PilotDeck v0.2.0 — première version utilisable

Head tracking webcam pour Microsoft Flight Simulator 2020 / 2024. Gratuit, local, sans
TrackIR ni opentrack.

## Télécharger

- **`PilotDeck-v0.2.0-windows-x64-portable.zip`** (224 Mo) — version portable avec Python
  embarqué : décompresser, double-cliquer **`PilotDeck.bat`**. Rien à installer.
  Diagnostic : `PilotDeck-tools.bat --self-test`.
- `PilotDeck-v0.2.0-windows-x64.zip` — build PyInstaller (`PilotDeck.exe`), attaché par la CI
  dès que le runner Windows l'a produit.
- `selftest.json` — rapport de l'auto-test (exécutable gelé, CI).

> Premier build : la file GitHub Actions était saturée au moment de la publication ;
> la version portable (strictement le même code, Python 3.12 + wheels officielles win_amd64)
> est donc fournie immédiatement, et l'exe la rejoint dès que le runner passe.

## Démarrage rapide

1. Décompressez l'archive où vous voulez, lancez **PilotDeck.exe**.
   (SmartScreen → « Informations complémentaires » → « Exécuter quand même ».)
2. L'assistant s'ouvre : caméra → éclairage → position de vol.
3. Lancez **PilotDeck avant MSFS**.
4. Dans MSFS : `Settings → Controls` → cherchez **Head Tracking** → bindez
   `EYE/HEAD TRACKING TOGGLE` sur une touche libre ; vérifiez la bascule TrackIR du menu caméra.
5. `F9` = recentrer, `F10` = pause/reprise.

## Contenu

- Suivi 6DoF à 60 ips (MediaPipe Face Landmarker, 100 % local).
- Sensibilité, Fluidité (One-Euro adaptatif), Zone morte + mode Avancé (inversion par axe, gain translation).
- Pont TrackIR/NPClient propre : la clé registre est restaurée à la fermeture.
- Diagnostic intégré + `PilotDeck-tools.exe --self-test`.
- Windows 10/11 x64, webcam UVC (réglé pour Logitech Brio 4K : 720p@60 en MJPG).

## Limites connues

- Pas d'auto-pause dans les menus ni de profils par avion (prévu en 0.3.0).
- Exécutable non signé (avertissement SmartScreen).
- Un seul logiciel de head tracking à la fois (fermez opentrack / MSFS-HeadTrack / TrackIR).

## Vérifications faites en CI

- Tests unitaires du cœur (30 tests, Linux).
- Build Windows PyInstaller + auto-test de l'exécutable gelé : modèle MediaPipe chargé,
  pipeline validé, `FT_SharedMem` écrite, relecture par `NPClient64.dll` (`NP_GetData`),
  hook registre écrit puis restauré.

Signaler un problème : ouvrir une issue sur https://github.com/Asanio06/pilotdeck/issues
avec le rapport du bouton **Diagnostic**.
