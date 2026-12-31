# PilotDeck v0.10.0 — fluidité : cadence 120 Hz régulière, aperçu net

Retour terrain : « preview floue » et « dans le jeu c'était super saccadé ».
Trois causes réelles corrigées.

## 1) La boucle de sortie 120 Hz sautait sous Windows (cause principale des saccades)
- Sous Windows, `sleep`/`Event.wait` ont une granularité de **~15,6 ms** par défaut :
  demander 8,33 ms (120 Hz) donnait des tours tantôt à 0 ms, tantôt à 15,6 ms → la pose
  partait dans le sim **par paquets irréguliers (~64 Hz irréguliers)** → saccadé.
- Correctifs :
  - **`timeBeginPeriod(1)`** (winmm) au démarrage de l'engine → granularité 1 ms ;
  - **échéance absolue** (`next += période`, horloge `perf_counter`) au lieu de « travail puis
    sleep(reste) » → pas de dérive ;
  - **attente hybride** : `Event.wait` jusqu'à ~1,2 ms avant l'échéance puis micro-attente
    active → cadence à ±0,3 ms ;
  - **priorités** : thread de sortie `HIGHEST`, threads caméra/engine `ABOVE_NORMAL`.

## 2) Aperçu flou et lourd
- L'aperçu était mis à jour **1 tick sur 2** (12,5 Hz) et réduit à **480 px** puis étiré
  dans une zone ~600 px → flou + mouvement haché, et deux passes de redimensionnement.
- Correctifs : mise à jour **à chaque tick (25 Hz)**, largeur **720 px** (pixels réels de la
  caméra, pas d'étirement inutile), **lissage** du scaling Qt (`SmoothPixmapTransform`),
  aperçus de l'assistant agrandis (640 px / 560 px).

## 3) Attente d'image par polling
- L'engine attendait la nouvelle image en bouclant toutes les 2 ms (latence + CPU).
- Remplacé par un **évènement** : réveil immédiat à la publication de l'image
  (`CameraStream.wait_new`).

## 4) Extrapolation moins agressive
- Horizon de prédiction **75 → 50 ms** (âge max 75 ms) : à 30–60 ips, 75 ms de prédiction
  produisaient un léger sur-élan corrigé brutalement à l'image suivante (effet « ressort »).

## Mesure de la fluidité
- Nouveau compteur dans **Diagnostic** : « Sortie : 120 Hz, **gigue de cadence ±0,2 ms**,
  latence X ms » (EMA de l'écart à la période) — permet de vérifier sur ta machine.
- Tests : 73 (4 nouveaux sur l'attente haute précision). Auto-test gelé 19/19.
