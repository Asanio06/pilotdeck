# Licences tierces

PilotDeck est publié sous licence MIT (voir `LICENSE`). Il embarque ou utilise des
composants tiers :

## opentrack — pont NPClient (`pilotdeck/bridge/NPClient64.dll`, `NPClient.dll`)

- Source : https://github.com/opentrack/opentrack (`contrib/npclient/npclient.c`, binaires `bin/`).
- Licence : **ISC** (voir `OPENTRACK-LICENSING.txt`).
- Copyright (c) opentrack contributors.
- Usage : ces DLL implémentent l'interface NPClient (TrackIR) et lisent la mémoire partagée
  `FT_SharedMem` que PilotDeck écrit. Copiées telles quelles, sans modification.

## MediaPipe (Python) et modèle Face Landmarker

- Source : https://github.com/google-ai-edge/mediapipe — licence **Apache License 2.0**.
- Modèle `face_landmarker.task` : Google MediaPipe, Apache 2.0.
  https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task

## Image d'exemple (`assets/sample/portrait.jpg`)

- Image de test publique des assets MediaPipe (portrait.jpg), utilisée uniquement par
  l'auto-test (`--self-test`) et l'aperçu de développement.

## Bibliothèques Python

- PySide6 (Qt for Python) — LGPLv3 / GPLv3 (usage dynamique).
- OpenCV — Apache 2.0 (via mediapipe → opencv-contrib-python).
- NumPy — BSD-3-Clause.

## Marques

Microsoft Flight Simulator, TrackIR et NaturalPoint sont des marques de leurs
propriétaires respectifs. PilotDeck est un projet indépendant, non affilié.
