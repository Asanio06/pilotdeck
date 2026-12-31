# PilotDeck v0.11.0 — fluidité : l'horloge Windows qui faussait tout + filtres recalibrés

Analyse approfondie (4 études : perception/latence, filtres, capture Windows, côté MSFS).
La découverte principale : **en Python 3.12 sous Windows, `time.monotonic()` est quantifié à
~15,6 ms** (GetTickCount64) — tous nos horodatages (images, dt du filtre, âge d'extrapolation)
sautaient par pas de 15,6 ms. Le One-Euro recevait des dt de 0/15,6/31 ms et l'extrapolation
un âge faux : d'où le mouvement « saccadé » même après les correctifs de cadence.

## 1) Horloge haute résolution partout (cause principale)
- `time.monotonic()` → **`time.perf_counter()`** (QueryPerformanceCounter, ~100 ns) dans la
  capture caméra (horodatage des images, fps mesurés), l'engine (t0/t1, âge), le writer 120 Hz.

## 2) Extrapolation bornée à une trame
- Horizon 50 ms → **16,7 ms** (1 image à 60 ips) : l'erreur ½·a·τ² passe de 1–4° à ~0,4° et le
  « saut de ré-ancrage » de 3 trames disparaît. Âge max 50 ms ; pas d'extrapolation sous 15°/s
  (bruit). Vitesse de sortie lissée (EMA 0,15) et bornée à ±500°/s.

## 3) One-Euro recalibrée selon la littérature (1€ filter, Casiez 2012)
- Nouveau barème du curseur Fluidité : 0 → 3,0 Hz / β 0,10 ; 100 → 0,55 Hz / β 0,015 ; 40 →
  **1,52 Hz / β 0,047** (τ ≈ 18 ms à 200°/s au lieu de ~5 ms : le filtre filtrait trop peu en
  mouvement rapide).
- **Plafond de coupure** : 14 Hz (rotations), 10 (roll), 8/8/6 (translations) → ~11 ms de
  filtrage minimal garanti même à grande vitesse.
- Dérivée filtrée à 1 Hz (`d_cutoff`, déjà présent) utilisée partout.

## 4) Porte d'outliers (anti-glitch)
- Un saut > max(12°, 400°/s·dt + 8°) en une trame (reflet de lunettes, fausse détection) est
  ignoré : la dernière pose est tenue. 3 rejets consécutifs → resynchronisation propre.
- Reset de la porte à la perte du visage / pause / reprise (pas de faux rejet à la ré-acquisition).

## 5) Windows 11 : plus de throttling derrière le jeu
- `SetProcessInformation(ProcessPowerThrottling)` avec `EXECUTION_SPEED | IGNORE_TIMER_RESOLUTION`
  → coupe l'EcoQoS et force le respect de `timeBeginPeriod(1)` quand la fenêtre est occluse.
- Writer sous **MMCSS « Pro Audio »** (AvSetMmThreadCharacteristics, AVRT_PRIORITY_HIGH), avec
  repli sur la priorité HIGHEST.

## 6) Zone morte recentrée
- Défaut 1,5° → **0,4°** (≈ 1° de vue à gain 2,6) ; presets 0,3–0,6° ; migration automatique
  des réglages existants à 1,5° (les valeurs choisies à la main ne sont pas touchées).

## 7) Capture 720p90 + UI silencieuse
- La Brio 4K sait faire **720p@90** : tentative en premier choix (repli 60/30 si refusé ou si
  < 80 % du débit cible mesuré).
- `QTimer` en `PreciseTimer` ; le tick UI s'arrête quand la fenêtre est cachée/minimisée
  (zéro CPU d'aperçu derrière MSFS).

## Côté MSFS (ce que le logiciel ne peut pas corriger)
- MSFS lit la pose **une fois par image rendue** : la fluidité perçue dépend d'abord du
  frame pacing du sim (60/120 fps stables ; 59/61 = pire). La Frame Generation n'échantillonne
  pas de nouvelle pose entre les images rendues.
- Vérifier : V-Sync/G-Sync + cap 60, Off-Screen Pre-Caching Ultra, Motion Blur OFF, un seul
  écrivain NPClient.

## Tests
- 6 nouveaux (`tests/test_fluidity.py` + réglage 720p90 dans `tests/test_camera.py`) → **79 tests**.
  Auto-test 15/15 source, 19/19 gelé. Détail de la revue (5 passes) : `docs/FLUIDITY-REVIEW.md`.
