# Revue « fluidité » — 5 passes (v0.11.0, 2026-12-31)

Contexte : retour terrain « super saccadé » + demande d'analyse approfondie (4 études :
perception/latence, filtres, capture Windows, côté MSFS). Cette note consigne les 5 passes de
revue faites avant publication et leurs résultats.

## Passe 1 — Horloge & horodatages
- `time.monotonic()` reste dans le code : uniquement `simconnect.py` (timeouts internes,
  cohérents entre eux) et un faux capteur de test. Aucun mélange perf_counter/monotonic.
- Chaîne vérifiée : `camera.run()` (ts perf_counter) → `frame.ts` → `t_sample = min(frame.ts,
  t1)` → `pipeline.process(pose, t_sample)` (`dt` perf_counter) → slot `ts` → writer
  (`age = perf_counter − ts`). `_update_auto_pause`/profil reçoivent aussi perf_counter.
- Docstrings/`ARCHITECTURE.md` mis à jour (perf_counter, QPC).

## Passe 2 — Maths du filtre & de la prédiction (simulation numérique)
Script `review_fluid.py` (Pipeline réel, 60 ips, 8 s) :
| Mesure | Fluidité 20 % | 40 % | 60 % | 80 % |
|---|---|---|---|---|
| σ sortie au repos (σ_in 0,15°) | 0,044° | **0,036°** | 0,030° | 0,024° |
| Sinus 1 Hz ±20° : amplitude | 19,5° | 19,3° | 18,8° | — |
| Sinus 1 Hz : corrélation | 0,984 | 0,971 | 0,946 | — |
| Sinus 1 Hz : retard | 33 ms | 50 ms | 67 ms | — |
- Échelon 10° à 40 % : t50 = 17 ms, **t90 = 117 ms** (cible NFR-03 < 130 ms) ✔.
- Rampe 300°/s (gain 2,6) : **0 rejet** de la porte d'outliers ; glitch isolé 45° : sortie tenue
  (écart 0,0000°).
- Extrapolation : ½·a·τ² = 0,42° max à 16,7 ms pour 3000°/s² (vs 3,75° à 50 ms) ; bruit
  amplifié ×1,4 (vs ×4,2).

## Passe 3 — Robustesse du pipeline
- Porte d'outliers : `_reject_n` remis à 0 à l'acceptation, resynchronisation au 3e rejet
  consécutif, `_last_raw` remis à None sur perte (UNCERTAIN/LOST), pause et `resume()` → pas
  de rejet fantôme à la ré-acquisition ; le blend de reprise (`_blend`, ~300 ms) reste actif.
- État « tracking » maintenu pendant les rejets (l'UI ne clignote pas) ; `meter.tick` et
  l'historique de jitter continuent.
- `PipelineOutput.vel` toujours borné (±500°/s, ±1500 mm/s) même après rejets.

## Passe 4 — API Windows (ctypes)
- **Bug trouvé et corrigé** : `mmcss_begin` faisait `ctypes.cast(handle, c_void_p)` sur un
  entier déjà converti par `restype=HANDLE` → TypeError avalée → MMCSS jamais activé.
  Remplacé par `int(getattr(handle, "value", handle) or 0)`.
- `SetProcessInformation(ProcessPowerThrottling)`: structure `{Version=1, ControlMask=0x1|0x4,
  StateMask=0}`, repli masque 0x1 ; échec silencieux si OS ancien.
- `AvSetMmThreadCharacteristicsW`/`AvSetMmThreadPriority(HIGH)`/`AvRevert…` : argtypes posés,
  handle rendu à `mmcss_end` en fin de boucle writer ; repli priorité HIGHEST déjà posée.
- `wait_until` : wait jusqu'à 1,2 ms avant l'échéance puis micro-attente ; sur arrêt, sortie
  immédiate (event) ; jamais de blocage au-delà de la deadline + 1,2 ms.

## Passe 5 — Cohérence docs / tests / release
- 79 tests collectés (`--collect-only`), `pytest` exit 0 ; auto-test 15/15 source.
- `docs/TESTING.md` : compte 79 + section 0.11.0 ; `SPEC.md` FR-78..85, FR-25/NFR-01..03
  alignés ; `ARCHITECTURE.md` §5/§8 ; `CHANGELOG.md`, `docs/RELEASE_NOTES.md` ; `schema: 1`
  migration testée (1,5° → 0,4°, valeurs personnalisées intactes).
- 720p90 tenté **seulement si `camera_fps ≥ 60`** (un test le vérifie) ; ladder 60/30 conservée.
- Release : CI + Release v0.11.0 vertes, exe 182 933 573 o + portable 224 863 280 o
  (sha256 `cfeb7f74…`), `selftest.json` 19/19.

## Reste à faire (backlog, non bloquant pour 0.11.0)
1. Instrumentation par étage (p50/p95/p99 capture→inférence→filtre→écriture) + A/B sinusoïdal.
2. ROI crop + delegate GPU pour viser ≤ 10 ms d'inférence (débloque le 90 Hz à pleine cadence).
3. Fusion gyroscope USB (MPU-6050 / ICM-42688, 200–1000 Hz) — seule voie vers « zéro saccade »
   à 300–500°/s.
4. Option exposition verrouillée (1/120 s, via Logi Tune/Options+).
5. Côté MSFS : cap 60 fps stable, V-Sync/G-Sync, pre-caching terrain Ultra, Motion Blur off,
   un seul écrivain NPClient.

## Revue n°2 (« review encore », v0.11.1)
- **Curseur Fluidité en vol** : `set_smoothing` recréait les filtres à zéro → la trame suivante
  repartait de la mesure brute (saut). État `x`/`dx`/`y` conservé ; test dédié.
- **Profils avion** : la migration 1,5° → 0,4° ne visait que le réglage global ; les profils
  enregistrés avec 1,5° ré-appliquaient l'ancienne valeur au changement d'avion → migrés aussi.
- Relecture complète du diff `v0.10.0..v0.11.0` (19 fichiers, +412/−109) : RAS sur le reste ;
  simulation et self-test rejoués (mêmes chiffres).
- Tests : 81.
