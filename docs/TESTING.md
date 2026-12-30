# Plan de test — PilotDeck

## Automatisé (à chaque push, CI GitHub Actions)

### Linux (`pytest`, 30 tests)
- `tests/test_core.py` : Pose, One-Euro, paramètres de fluidité, FSM de suivi,
  deadzone, limite douce, mapping, pipeline (auto-neutre, échelon, perte de visage,
  pause/reprise sans saut, recentrage).
- `tests/test_protocol.py` : layout `FTHeap` (108 octets, offsets exacts), conversion
  deg→rad/mm + clamps, `matrix_to_pose` (identité, signes lacet/tangage/roulis).
- `tests/test_integration.py` : config JSON (aller-retour, fichier corrompu, clés inconnues),
  normalisation du hook, MediaPipe sur l'image d'exemple (détection + stabilité à 33 ms
  d'intervalle), `run_selftest()` == 0.

### Windows (`windows-latest`)
1. Build PyInstaller (`packaging/PilotDeck.spec`).
2. `PilotDeck-tools.exe --self-test` sur l'exécutable **gelé** :
   - modèle MediaPipe présent dans le bundle et chargé ;
   - détection sur l'image d'exemple (pose plausible) ;
   - pipeline synthétique (auto-neutre, échelon, gel, pause, reprise) ;
   - `FreeTrackWriter` : écriture dans `FT_SharedMem` ;
   - `NPClient64.dll` chargée depuis le bundle → `NP_GetData` relit la pose écrite ;
   - hook registre : écriture vers le dossier bridge, vérification, restauration.
3. Archive `PilotDeck-windows-x64.zip` + `selftest.json` en artefacts.

## Manuel — recette MSFS 2024 (Windows + Brio 4K)

À cocher avant de déclarer la version « utilisable » :

- [ ] Décompresser le zip, lancer `PilotDeck.exe` (SmartScreen : exécuter quand même).
- [ ] L'assistant s'ouvre ; l'aperçu caméra s'affiche à l'étape 1 (720p @ ~60 ips).
- [ ] Étape 2 : la barre de luminance réagit ; « Éclairage : bon ✓ » avec une lampe de face.
- [ ] Étape 3 : « Calibrer et terminer » → retour à la fenêtre principale, cadran actif.
- [ ] Lancer MSFS (PilotDeck déjà ouvert) ; binder `EYE/HEAD TRACKING TOGGLE`.
- [ ] En cockpit : tourner la tête → la vue pivote dans le bon sens.
  - Si inversé : mode Avancé → cocher l'inverse de l'axe concerné (noter lequel !).
- [ ] `F9` recentre la vue ; `F10` met en pause (la vue revient au centre) et `F10` reprend.
- [ ] Fluidité jugée acceptable (pas de tremblement au repos, pas de latence gênante).
- [ ] Mesure : le compteur « Inférence x ms » et « ips » restent stables.
- [ ] Quitter PilotDeck : vérifier dans regedit que
      `HKCU\Software\NaturalPoint\NATURALPOINT\NPClient Location\Path` est restauré/supprimé.
- [ ] Capturer `Diagnostic` (bouton du pied de page) et le joindre en cas de problème.

## Mesures de référence (à relever sur la machine cible)

| Grandeur | Cible | Relevé |
|---|---|---|
| ips caméra | ≥ 55 | |
| Inférence MediaPipe | ≤ 10 ms | |
| Jitter au repos (UI) | ≤ 0,1° | |
| Latence ressentie | < 100 ms | |
| CPU PilotDeck | < 15 % d'un cœur | |
| Taille zip | < 400 Mo | |
