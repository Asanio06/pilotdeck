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

## Audit n°3 (« vérifie ce qui manque pour 100 % fluide », v0.25.0)

### Budget de latence restant (chemin complet, valeurs mesurées ou bornées)
| Étage | Coût | État |
|---|---|---|
| Capture caméra (Brio 720p60, exposition + lecture + USB) | ~1 trame : 16,7 ms en moyenne (non réductible en code ; verrouiller l'exposition 1/120 s si possible) | hors code |
| Attente image (âge au réveil du moteur) | mesuré `attente image` p50/p95/p99 dans le Diagnostic | instrumenté |
| Inférence MediaPipe | 9,6 ms/image mesuré au self-test de sa machine | dans le budget 16,7 ms |
| Pipeline (mapping/One-Euro/veille) | < 1 ms | instrumenté |
| Attente writer 120 Hz | 0–8,3 ms (âge mesuré p50 ~4 ms) | instrumenté |
| Extrapolation bornée | ≤ 16,7 ms (compense ~1 trame) | en place |
| Rendu MSFS (pose lue 1×/frame) | 16,7 ms à 60 fps ; plus si le sim tombe sous 60 | hors code |
| **Total typique** | **≈ 50 ms motion-to-photon** (dominé par caméra + rendu) | — |

Conclusion : aucun maillon Python ne dépasse ~10 ms ; le reste est caméra + frame du sim.
Sans gyroscope USB (0.16) ou caméra à 90+ ips, on ne descend pas plus bas par code.

### Points manquants identifiés et corrigés en 0.25.0
1. **Quantum GIL 5 ms par défaut** → `sys.setswitchinterval(0.001)` au démarrage : le writer
   120 Hz et la caméra ne patientent plus derrière une longue boucle Python (inférence, UI).
2. **Pauses du GC cyclique** → `gc.collect(); gc.freeze(); gc.set_threshold(20000, 50, 50)` :
   objets de démarrage hors collecte, collectes gen0 bien plus rares.
3. **Aperçu 25 Hz actif même fenêtre entièrement recouverte par le sim** (visibleRegion vide
   non testé) → garde `visibleRegion().isEmpty()` : plus de resize 1280→720 + conversion QImage
   quand on est derrière MSFS.
4. **`CAP_PROP_BUFFERSIZE=1`** ajouté aux paramètres passés au constructeur (certains backends
   l'honorent seulement à l'ouverture).
5. **Alerte de cadence** : si `fps_proc < 50` au résumé minute, le journal dit que l'inférence
   est le facteur limitant (pistes : `--gpu`, format caméra plus bas).

### Ce qui reste hors code (rappel pour être 100 % fluide en vol)
- MSFS ≥ 60 fps stables (Frame Generation n'aide pas : la pose est lue 1×/frame), V-Sync/G-Sync.
- Un seul écrivain TrackIR (pas d'opentrack/MotionDeck en parallèle en mode trackir).
- Exposition caméra fixe si possible (sinon l'auto-exposition ramène du flou au mouvement).
- Gyro USB optionnel (0.16) si besoin de précision à 300–500 °/s.
- Le lissage au repos « doux » reste OFF par défaut (défaut = 0.17, validé terrain).
