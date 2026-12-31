# PilotDeck v0.12.0 — latences par étage (p50/p95/p99) + banc d'essai A/B

## 1) Instrumentation par étage
- Nouveau module `pilotdeck/metrics.py` : `StageStats` (fenêtre glissante de 240 mesures,
  percentiles p50/p95/p99, moyenne exponentielle, `format_line()`).
- L'engine mesure désormais en continu :
  - **attente image** : âge de l'image au moment où le traitement commence (`t0 − frame.ts`) ;
  - **inférence** : durée MediaPipe ;
  - **pipeline** : filtres One-Euro + mapping + vitesse ;
  - **âge écriture** : âge de la pose quand le writer 120 Hz l'écrit dans FT_SharedMem ;
  - **gigue cadence** : |Δt − 8,33 ms| de la boucle de sortie.
- **Diagnostic** : nouvelle ligne
  `Latences ms p50/p95/p99 — attente image … · inférence … · pipeline … · âge écriture …`
  au-dessus de la ligne « Sortie : 120 Hz, gigue ±…, latence … ».
- **Journal** : `pilotdeck.log` consigne `latences — attente image p50 … p95 … p99 … | inférence …`
  toutes les 60 s (analyse après vol sans instrumenter à la main).

## 2) Banc d'essai reproductible
- `scripts/bench_pipeline.py` (sans caméra ni MediaPipe) : bruit au repos, échelon 10°
  (t50/t90), sinus 1 Hz ±20° (amplitude, corrélation, retard par corrélation croisée), rampe
  300°/s (rejets d'outliers attendus 0), glitch isolé 45° (sortie tenue). Options
  `--smoothing N` et `--json`.
- Valeurs de référence (60 ips, gain 1, zone morte 0) :

| Fluidité | σ repos (°) pour σ_in 0,15° | échelon t50 / t90 (ms) | sinus 1 Hz : amplitude / corr / retard |
|---|---|---|---|
| 20 | 0,044 | 17 / 83 | 19,5° / 0,984 / +33 ms |
| 40 | 0,036 | 17 / 117 | 19,3° / 0,971 / +50 ms |
| 60 | 0,030 | 33 / 167 | 18,8° / 0,946 / +67 ms |
| 80 | 0,024 | 50 / 267 | 17,9° / 0,906 / +83 ms |

0 rejet sur rampe 300°/s et glitch 45° tenu à tous les réglages.

## Tests
- 4 nouveaux (`tests/test_metrics.py`) → **85 tests**. Auto-test 15/15 source, 19/19 gelé.
