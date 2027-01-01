# Changelog

Le format suit [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/) et
[SemVer](https://semver.org/lang/fr/).

## [0.28.1] — 2027-01-01

### Corrigé / complété
- Release v0.28.0 complétée : portable + SHA256SUMS-0.28.0.txt ajoutés après réparation du jeton
  GitHub ; exe et portable téléchargés depuis la release et **sha256sum -c OK** ; zip portable
  contrôlé (`__version__ = "0.28.0"` à l'intérieur) ; selftest 19/19 ; CI/Release success.
- Revue 0.28.0 : 128 tests, ruff propre, auto-test 15/15, banc = chiffres 0.17, rendu hors
  écran OK ; `hold.reset()` aux 4 transitions ; `hold.locked` = gel seul.
- Tooltip « Gel au repos (viser/cliquer) » : `**` markdown retirés (s'affichaient en clair).

## [0.28.0] — 2026-12-31

### Corrigé — gel au repos : plus de freeze en mouvement lent
- « Le lissage est nul… quand je bouge la tête doucement ça freeze régulièrement » : la 0.27
  gelait jusqu'à ~2 °/s et la veille douce (τ 0,30 s dès < 8 °/s) retardait les panoramiques.
- **Veille douce supprimée** : en mouvement, sortie = pose exacte (comportement 0.17).
- **Gel** : pose stable dans **0,35°** pendant **0,30 s** (⇒ < ~1,2 °/s) → sortie figée ;
  dégel à **0,6°** avec offset doux τ 0,06 s ; panoramique 2 °/s : 0 trame gelée (simulation
  pipeline) ; 1,5 °/s : jamais gelé, sortie exacte.
- Mesures : gel à **0,32 s** pour σ_in 0,15/0,3/0,5° ; sortie constante ensuite.
- Libellé « Gel au repos (viser/cliquer) » (OFF par défaut) ; journal `gel au repos : …`.
- `tests/test_hold.py` réécrit (8 tests) → **128 tests**.

## [0.27.0] — 2026-12-31

### Ajouté — gel de précision dans la veille douce (viser/cliquer un bouton)
- « Le mouvement ne s'arrête jamais sur la tablette Fenix / impossible de cliquer un bouton » :
  la veille douce amortissait mais suivait encore la pose en continu.
- Boule de stabilité : pose d'entrée dans **0,6° tête** pendant **0,30 s** → **sortie gelée
  exactement** (p2p 0,000°) ; dégel à **1,0°** d'écart ou > 18 °/s, offset doux τ 0,06 s ;
  panoramique > 2 °/s jamais gelé.
- Mesures : arrêt → gel en **0,40–0,52 s** (vitesses 30–400 °/s) ; gel ≤ 0,6 s après 200 °/s.
- `tests/test_hold.py` : 3 nouveaux + 7 adaptés → **131 tests**. Option toujours OFF par défaut.

## [0.26.0] — 2026-12-31

### Ajouté (vérification des boucles temps réel)
- `tests/test_engine_loop.py` (+2, aucun matériel) :
  - `_writer_loop` avec flux vivant : 240 écritures/2 s = **120,0 Hz**, période médiane
    **8,33 ms** (p95 8,37, max 16,69), écart `_st_pace` p50 0,01 / p95 0,05 / p99 0,13 ms,
    âges mesurés, pose suivant le flux, pause → neutre.
  - `_run` caméra+landmarker factices : état `tracking`, `has_face`, `fps_proc` > 10,
    `inference_ms` > 0, `_st_infer.count ≥ 5`, slot horodaté, pose bornée.
- Aucun défaut trouvé dans les boucles ; 128 tests.

## [0.25.1] — 2026-12-31

### Revue finale (« vérifie encore »)
- Garde d'aperçu sécurisée : `covered = (not isActiveWindow()) and visibleRegion().isEmpty()`
  — fenêtre active jamais sautée ; fenêtre inactive recouverte → aperçu sauté.
- Vérifs : 126 tests, ruff propre, banc = chiffres 0.17, rendu UI hors écran OK, exe de la
  release téléchargé + `sha256sum -c` **OK** (`E301D058…`), portable contrôlé (0.25.0 à
  l'intérieur), docs cohérentes.

## [0.25.0] — 2026-12-31

### Audit « 100 % fluide »
- Budget de latence documenté (`docs/FLUIDITY-REVIEW.md`, audit n°3) : ~50 ms typique,
  dominé par capture caméra + rendu MSFS ; aucun étage Python > 10 ms.
- `sys.setswitchinterval(0.001)` au démarrage (GIL : le writer 120 Hz ne patiente plus 5 ms).
- GC : `gc.collect(); gc.freeze(); gc.set_threshold(20000, 50, 50)` (moins de pauses).
- Aperçu 25 Hz sauté quand la fenêtre est entièrement recouverte (`visibleRegion` vide).
- `CAP_PROP_BUFFERSIZE=1` dans les paramètres du constructeur caméra.
- Journal : alerte si `fps_proc < 50` (inférence facteur limitant → `--gpu` ou format bas).

## [0.24.0] — 2026-12-31

### Corrigé (lissage au repos : tremblement par rafales)
- Seuil unique 4 °/s (EMA 0,35) → la veille battait dès que le bruit de repos dépassait ~0,3°
  (8,8 % des trames > 4 °/s à σ_in 0,3° ; 77,5 % à σ_in 0,5°).
- Hystérésis : entrée en veille sous **8 °/s** (EMA **0,20**) pendant 0,15 s cumulés (compteur
  à fuite), sortie seulement au-delà de **18 °/s**. Mesuré : veille 100 % du temps pour σ_in
  0,15–0,8°, σ de sortie ÷3 (0,089→0,030 ; 0,182→0,062 ; 0,314→0,105 ; 0,527→0,174°).
- `test_hysteresis_no_flapping_with_moderate_noise` ; tests passés aux nouveaux seuils →
  126 tests.

## [0.23.0] — 2026-12-31

### Corrigé (revue 0.17 → 0.22)
- `_open_capture` : suppression de la vérification de résolution immédiate (certains drivers
  DSHOW ne la rapportent qu'après la 1re image → double ouverture) ; 3 tests unitaires avec
  faux `cv2.VideoCapture` (constructeur seul, repli même handle, repli ouverture simple).
- Veille douce : sortie de veille par **offset décroissant** (τ 0,06 s) au lieu de `out = pose`
  → plus de marche jusqu'à ~1,2° en dérive lente ; tooltip/commentaires alignés.
- `ruff` F821/F811/E9 : propre (aucun nom indéfini).
- `tests/test_camera.py` +3 → 125 tests.

## [0.22.0] — 2026-12-31

### Corrigé (fluidité : le gel au repos était activé par défaut)
- `Settings.still_hold` **désactivé par défaut** → pipeline = One-Euro seul (0.17) : bench
  σ repos 0,044/0,036/0,030/0,024°, échelon 17/117 ms, sinus +50 ms.
- Migration `schema` 2 : un `still_hold: true` hérité des défauts 0.19–0.21 est remis à `false`
  une fois ; choix explicite en schema 2 conservé.
- `StillHold` réécrit en **veille douce** (opt-in) : suivi τ 0,30 s au repos (σ 0,089 → 0,035°
  à 15°, p2p 0,51 → 0,18°), convergence continue, reprise immédiate sans saut, translations
  intactes ; libellé « Lissage renforcé au repos (doux) ».
- `tests/test_hold.py` réécrit + test migration → 122 tests.

## [0.21.0] — 2026-12-31

### Ajouté (courbes par axe : 5 points)
- `CurveCanvas` : 5 points de contrôle (x = 1/6 … 5/6, soit 17/33/50/67/83 % de la plage),
  grille et étiquettes alignées ; glisser → 5 valeurs stockées ; identité (tolérance 0,01) retire
  la courbe.
- `mapping.py` : `CURVE_X5`, `IDENTITY5`, `IDENTITY3` ; `normalize_curve` accepte 3 (legacy,
  grille 25/50/75 %, évaluation inchangée) ou 5 valeurs (grille 1/6…5/6) ; 4 → refusé.
- Éditeur : courbe 3 points rééchantillonnée à l'affichage, enregistrée en 5 points au prochain
  glisser. `tests/test_curves.py` +2 → 121 tests.

## [0.20.0] — 2026-12-31

### Corrigé (courbes par axe inutilisables au-delà de ~20 % de la course)
- La courbe était normalisée par `limit` (±160° / ±85° / ±45° / ±250 mm) : un mouvement réel de
  30° de lacet n'explorait que 19 % du canvas, points 50/75 % inatteignables.
- `MapParams.curve_{yaw,pitch,roll,trans}_span` = 50° / 35° / 30° / 80 mm (unités de tête) ;
  `map_axis(..., curve_span=)` applique la courbe sur cette plage ; au-delà, **continuité
  linéaire** (pente 1, pas de plafond). Libellé de l'éditeur mis à jour.
- `tests/test_curves.py` mis à jour + test plage/continuité → 119 tests.

## [0.19.0] — 2026-12-31

### Ajouté
- **Verrouillage au repos (anti-tremble)** : `core/hold.py` (`StillHold`) sur la pose relative —
  gel des rotations (yaw/pitch/roll) dès que la vitesse < 4 °/s pendant 0,12 s ; libération
  immédiate au-delà de 0,5° d'écart ; aucune latence en mouvement ; translations non gelées ;
  vitesse writer mise à 0 quand verrouillé. Interrupteur « Verrouillage au repos (anti-tremble) »
  (défaut ON) ; `Settings.still_hold` ; σ repos du banc : 0,036 → **0,000°**.
- **Amplitude** : `Settings.amplitude` (défaut 1,0) × tous les gains ; curseur « Amplitude (×) »
  dans Réglages avancés (0,5–3,0).
- **Auto-pause** : journalisation des bascules (`auto-pause : suivi suspendu / repris`).
- `tests/test_hold.py` (7) → 118 tests.

## [0.18.0] — 2026-12-31

### Corrigé (négociation caméra lente : 4,7 s par candidat, « mesuré 0 ips »)
- `_open_capture()` : format passé au constructeur `cv2.VideoCapture(index, api, [FOURCC, W, H, FPS])`
  → une seule négociation DirectShow au lieu de 4 `cap.set()` (~4,7 s par candidat).
- `_measure_fps` : chauffe tolérante (1,2 s pour 2 images ; grab False transitoires ignorés,
  jusqu'à 8 échecs consécutifs) au lieu de rendre 0 au premier grab raté.
- Cache `camera_choice.json` (backend + format acceptés) réessayé en premier au lancement.
- `tests/test_camera.py` +2 → 111 tests.

## [0.17.0] — 2026-12-31

### Corrigé (détection caméra au lancement)
- 720p@90 n'est plus sondé qu'à la demande (`camera_fps >= 90`) — il coûtait ~0,9 s + un
  aller-retour de négociation à chaque lancement sur une caméra 60.
- `_open()` : une seule ouverture `VideoCapture` par backend, formats appliqués sur le même
  handle (au lieu d'une réouverture DSHOW par candidat) ; notes avec durées (ouverture, essai).
- `_measure_fps` : rejet anticipé à 8 images si débit < 72 % de la cible.
- `wait_ready` 8 → 6 s, message « négociation encore en cours » au lieu d'une erreur.
- `tests/test_camera.py` mis à jour (109 tests).

## [0.16.0] — 2026-12-31

### Ajouté (issue #17 — gyroscope USB)
- `pilotdeck/gyro.py` : `parse_gyro_line` (`G yaw pitch roll` en °/s), `GyroBuffer`
  (anneau 512, intégration trapèzes entre `ts` caméra et `now`, péremption 0,5 s),
  `GyroReader` (thread pyserial, erreurs consignées).
- Writer 120 Hz : delta gyro pour yaw/pitch/roll quand disponible (sinon extrapolation
  linéaire inchangée) ; statut `gyro` ; `Settings.gyro_enabled/gyro_port/gyro_baud`.
- `pyserial>=3.5` dans les dépendances ; firmware Arduino + MPU-6050 :
  `scripts/gyro_firmware_arduino.ino`.
- `tests/test_gyro.py` (5) → 108 tests.

## [0.15.0] — 2026-12-31

### Ajouté (issue #6 — roulement piste & toucher)
- SimConnect : `GROUND VELOCITY`, `VERTICAL SPEED` (FLOAT64), `SIM ON GROUND`,
  `SURFACE TYPE` (INT32) — définition `DEF_GROUND` sans padding (`<ddii>`) ; `parse_ground`.
- `core/ground.py` : `GroundEffects` — bruit de roulement (35 Hz) ∝ vitesse^1,3 × rugosité de
  surface (table `SURFACE_ROUGHNESS` : béton 0,25 → gravier 0,90, glace 0,10, eau 0) + roulis ;
  impulsion amortie (6 Hz / 0,25 s) au toucher ∝ |VS|/300 ft/min.
- `Settings.ground_gain` (0 = off) + interrupteur « Roulement piste & toucher » ;
  injection dans la pose finale (Engine).
- `tests/test_ground.py` (7) + `parse_ground` → 103 tests.

## [0.14.0] — 2026-12-31

### Ajouté (issue #5 — effets physiques)
- SimConnect : lecture de `ACCELERATION BODY X/Y/Z` (FLOAT64, G, PERIOD_SIM_FRAME) et
  `STALL WARNING` (INT32) ; `parse_accel` / `parse_stall` ; état `accel` / `stall`.
- `core/physics.py` : `PhysicsEffects` / `PhysicsParams` — inertie G latérale/longitudinale/
  verticale, turbulence (composante rapide), buffet de décrochage ; clamp ±30 mm / ±3°.
- `Settings.physics_gain` (0 = off) + interrupteur « Effets physiques (G, vibrations) » dans
  Réglages avancés ; injection dans la pose finale (Engine) avant slot/écriture.
- `tests/test_physics.py` (6) + parse accel/stall → 95 tests.

## [0.13.0] — 2026-12-31

### Ajouté (issue #19 — inférence)
- `HeadLandmarker(..., prefer_gpu=)` : tentative **delegate GPU** MediaPipe + **repli CPU**
  (création et en vol) ; attribut `backend` ; réglage `infer_gpu` (off par défaut), CLI `--gpu`.
- Diagnostic : `inférence [cpu|gpu] p50/p95/p99` ; statut `infer_backend`.
- `pilotdeck/bench.py` + CLI **`--bench-infer [N]`** (p50/p95/p99, visage détecté, débit,
  âge image au départ).
- Mesures publiées (ROI crop : aucun gain + translation cassée ; 480 vs 640 : aucun effet).
- `tests/test_infer.py` (3) → 88 tests.

## [0.12.0] — 2026-12-31

### Ajouté (issue #18 — instrumentation)
- `pilotdeck/metrics.py` : `StageStats` (ring 240, p50/p95/p99, avg, `summary()`),
  `format_stages()` pour le journal.
- `Engine` : `StageStats` par étage — `age` (t0 − frame.ts), `infer`, `pipe`, `write_age`,
  `pace` — exposés dans `snapshot()["stages"]` ; ligne de latences dans le **Diagnostic** ;
  résumé `latences — …` dans `pilotdeck.log` toutes les 60 s.
- `scripts/bench_pipeline.py` : banc d'essai A/B reproductible (bruit repos, échelon t50/t90,
  sinus 1 Hz amplitude/corrélation/retard, rampe 300°/s, glitch 45°) ; `--smoothing`, `--json`.
- `tests/test_metrics.py` (4) → 85 tests.

## [0.11.1] — 2026-12-31

### Corrigé (revue n°2 de la fluidité)
- **Curseur Fluidité en vol** : `PoseSmoother.set_smoothing` conserve l'état interne des filtres
  (`x`, `dx`, `y`) — déplacer le curseur ne provoque plus de saut sur la mesure brute.
- **Migration des profils avion** : la migration zone morte 1,5° → 0,4° s'applique aussi aux
  `profiles` par avion (valeurs personnalisées intactes).
- Tests : +2 → 81.

## [0.11.0] — 2026-12-31

### Corrigé (fluidité — analyse approfondie)
- **Horloge** : `time.monotonic()` (quantifié à 15,6 ms en Python 3.12/Windows) remplacé par
  `time.perf_counter()` dans camera/app (horodatage images, fps, dt du filtre, âge du writer).
- **Extrapolation** : horizon 50 → 16,7 ms, âge max 50 ms, seuil de vitesse 15°/s ; vitesse de
  sortie : EMA 0,15, bornes ±500°/s (rot) / ±1500 mm/s.
- **One-Euro** : nouveau barème du curseur (0 → 3,0 Hz/0,10 ; 100 → 0,55 Hz/0,015), plafond de
  coupure par axe (`max_cutoff` : 14/14/10 rot, 8/8/6 trans), d_cutoff 1 Hz.
- **Porte d'outliers** dans le pipeline (rejet > max(12°, 400°/s·dt+8°), 3 rejets → resync,
  reset sur perte/pause/resume).
- **Windows** : `SetProcessInformation(ProcessPowerThrottling: EXECUTION_SPEED|IGNORE_TIMER_RESOLUTION)`,
  writer en MMCSS « Pro Audio » (`mmcss_begin/end`).
- **Zone morte** : défaut 1,5° → 0,4°, presets 0,3–0,6°, migration `schema` 1 des réglages.
- **Caméra** : 1280×720@90 tenté en premier (repli 60/30) ; **UI** : `QTimer.PreciseTimer`, tick
  ignoré si fenêtre cachée/minimisée.
- `tests/test_fluidity.py` (5) + test 720p90 conditionnel (`test_camera.py`) → 79 tests.

## [0.10.0] — 2026-12-31

### Corrigé (fluidité)
- **Windows** : `win_timer.py` — `timeBeginPeriod(1)` au démarrage / `timeEndPeriod` à l'arrêt,
  échéance absolue 120 Hz (`perf_counter`), attente hybride (`wait_until`, spin 1,2 ms),
  `boost_current_thread` (writer HIGHEST, engine/caméra ABOVE_NORMAL).
- **Aperçu** : 25 Hz (chaque tick) au lieu de 12,5 Hz, 720 px au lieu de 480, scaling lissé,
  aperçus de l'assistant 640/560 px.
- **Réveil sur nouvelle image** (`CameraStream.wait_new`) au lieu du polling 2 ms.
- **Extrapolation** : horizon 75 → 50 ms, âge max 100 → 75 ms.
- **Mesure** : gigue de cadence de sortie (`pace_jitter_ms`) dans le statut et le Diagnostic.
- `tests/test_timing.py` (4) → 73 tests.

## [0.9.0] — 2026-12-31

### Ajouté
- `output/udp.py` : `pose_to_opentrack` (mm→cm, deg→rad), `pack_pose`/`unpack_pose`
  (double[6] little-endian, ordre API opentrack TX,TY,TZ,Yaw,Pitch,Roll), `UdpPoseWriter`
  (socket UDP non bloquant vers 127.0.0.1:4242), `MultiWriter`.
- Réglages `output_mode` ("trackir" | "udp" | "both"), `udp_host`, `udp_port`.
- `Engine._build_writer` selon le mode ; en mode « udp » : pas d'écriture FT_SharedMem,
  pas d'installation du hook NPClient (MotionDeck reste l'écrivain).
- Combo « Sortie » + aide dans Réglages avancés.
- 4 tests (loopback réel) → 69 tests. Issue #9 fermée.

## [0.8.0] — 2026-12-31

### Ajouté
- **Courbes de réponse par axe** : `core.mapping.apply_curve/normalize_curve` (3 points,
  f(0)=0, f(1)=1, interpolation linéaire par morceaux), paramètre `curve` de `map_axis`,
  `MapParams.curves`, `Settings.curves`, champ `curves` des profils.
- **Éditeur graphique** : `widgets.CurveCanvas` (canvas 3 points draggables, grille,
  diagonale de référence, graduations) + `CurveEditorDialog` (sélecteur d'axe, reset par axe),
  bouton « Courbes par axe… » dans Réglages avancés.
- Tests `tests/test_curves.py` (6) → 65 tests.

## [0.7.0] — 2026-12-31

### Ajouté
- `pose.landmarker.gaze_from_landmarks` : regard (gx, gy) depuis les iris (indices 468/473,
  coins 33/133/362/263, paupières 159/145/386/374), borné [-1.5, 1.5] ; `HeadLandmarker.last_gaze`.
- Réglage `eye_gain` (0 = off, 12° quand activé) + toggle « Suivi du regard (yeux) » dans
  Réglages avancés ; injection du regard dans la pose avant le pipeline (le neutre absorbe le repos).
- `eye_gain` ajouté aux `PROFILE_FIELDS` (mémorisé par avion).
- Tests : `tests/test_gaze.py` + assertions boîte/regard dans test d'intégration → 59 tests.

## [0.6.1] — 2026-12-31

### Ajouté
- `presets.py` : 4 presets (« Avion léger », « Liner », « Hélico », « Réactif ») appliquant
  seulement les champs de feeling ; ligne de boutons dans Réglages avancés.
- `README.en.md` (documentation utilisateur anglaise).
- Tests presets (application, champs préservés, bornes).

## [0.6.0] — 2026-12-31

### Ajouté
- `log.py` : journal fichier `pilotdeck.log` (rotation 1 Mo), `--verbose` / `PILOTDECK_VERBOSE`,
  journal dans le Diagnostic (`tail`), évènements loggés (démarrage, caméra, SimConnect, profils).
- `msfs_exe.py` : bloc `<Launch.Addon>` PilotDeck dans exe.xml (Store/Steam) — activation
  idempotente avec sauvegarde `.bak`, validation XML, conservation de l'encodage ; toggle
  « Lancer avec MSFS (exe.xml) » dans Réglages avancés.
- `profiles.export_profiles/import_profiles` + boutons Exporter/Importer dans Réglages avancés.
- Latence mesurée (âge capture→écriture, EMA) affichée dans la ligne stats (« Lat X ms »).
- Confirmation avant « Réinitialiser les réglages ».

### Tests
- `tests/test_log.py`, `tests/test_msfs_exe.py`, import/export profils → 53 tests.

## [0.5.2] — 2026-12-31

### Corrigé
- **Caméra « 10 ips »** : sonde ips exécutée pendant l'import MediaPipe (GIL) → faux 10 ips
  → formats 60 rejetés → repli sur la règle `fps ≤ 30 → accepté sans mesure`. Désormais :
  probe caméra seule avant le chargement MediaPipe (`wait_ready`), mesure après 2 images de
  chauffe (timing 1re→Nème, `grab()` sans décodage, sortie anticipée), seuil `fps_threshold`
  = 80 % de la cible pour TOUS les formats, repli sur le meilleur mesuré, watchdog de
  renégociation si le débit réel < 60 % de l'annoncé après 5 s.
- **Journal caméra** : `camera.log` + section « Caméra » dans le Diagnostic (essais détaillés).
- **Sliders** : `FlatSlider` peint main (poignet rond complet, halo, piste contrastée, clic
  direct, molette), virgule décimale française.

### Ajouté
- `tests/test_camera.py` : `fps_threshold`, `_measure_fps` sur caméras factices (100 ips, 12 ips, morte).

## [0.5.1] — 2026-12-31

### Ajouté
- **Instance unique** (`instance.py`) : mutex nommé Windows / `flock` POSIX — un deuxième
  PilotDeck affiche un message et s'arrête au lieu d'écrire dans le même `FT_SharedMem`.
- **« Réinitialiser les réglages »** (lien dans Réglages avancés) : remet les champs de suivi
  aux valeurs d'usine (caméra, touches, Sim, profils des autres avions inchangés).
- Test du verrou d'instance (`tests/test_instance.py`), 43 tests au total.

## [0.5.0] — 2026-12-31

### Ajouté
- **Profils par avion** (`profiles.py`) : mémorisation/restauration automatique des réglages
  sous le `TITLE` SimConnect ; sauvegarde de l'ancien avion au changement ; rafraîchissement
  des widgets ; autosave ~1 Hz ; libellé « Profil avion : … ».
- **Expo** : `apply_expo` (courbe (1−k)x + kx³), réglage 0–80 %, intégré à `map_axis`/`MapParams`.
- **Boutons joystick** (`joystick.py`, winmm `joyGetPosEx`) : liaisons Recentrer/Pause,
  capture interactive (ButtonWatcher + dialogue), `JoystickBinder` à front montant.
- **Cadre visage** dans l'aperçu caméra (landmarks MediaPipe → `last_box` dans le snapshot).
- **Fenêtre Réglages avancés** dédiée (lien en pied) : la colonne droite respire, plus rien
  d'écrasé ; dialogues de capture joystick.

### Corrigé
- Surcharge de la colonne droite (cartes RÉGLAGES/AVANCÉ/RACCOURCIS compressées sous leur
  `sizeHint` en 0.4.0) : best fixed → audit de tailles automatisé (`height < sizeHint`).

## [0.4.0] — 2026-12-31

### Ajouté
- **SimConnect (optionnel, ctypes maison)** — `pilotdeck/simconnect.py` : lecture de
  `CAMERA STATE`, `TITLE` et de l'évènement système `Pause` (client SimConnect minimal,
  reconnexion auto, aucune écriture dans le sim).
- **Auto-pause hors cockpit** : suivi suspendu dans les menus / world map / vues externes /
  drone / hangar et quand le sim est en pause ; reprise automatique dans le cockpit
  (anti-rebond 0,4 s, recalage neutre). Nouveau réglage `autopause` (défaut activé) et
  toggle « Pause auto hors cockpit » dans la carte Avancé.
- **Chip d'état « Sim »** dans l'en-tête (`cockpit` / `hors cockpit` / `hors ligne`,
  infobulle = titre de l'avion).
- Découverte de `SimConnect.dll` (SDK MSFS, `%MSFS_SDK%`, Steam, dossier de l'app,
  `%LOCALAPPDATA%\PilotDeck`, variable `PILOTDECK_SIMCONNECT` ou réglage `simconnect_dll`).
- 5 tests SimConnect (parsing des paquets RECV_SIMOBJECT_DATA / RECV_EVENT / QUIT,
  état caméra, titre, politique d'auto-pause).

### Corrigé (CI / exécutable Windows)
- `pytest` en CI : `pythonpath = ["."]` + `python -m pytest` ; installation de `libegl1`
  et `libgl1` pour MediaPipe sur Ubuntu.
- Auto-test du binaire gelé sous Windows :
  - `≈` provoquait `UnicodeEncodeError` (console cp1252) → stdio forcé UTF-8 + remplacement ;
  - le contrôle NPClient64 attendait `rc == 1` alors que `NP_GetData` renvoie `0`
    (`NPCLIENT_STATUS_OK`) → corrigé ; un contrôle `data.status == 0` en plus.
- Le job Windows produit maintenant l'exécutable et l'attache à la release.

## [0.3.0] — 2026-12-31

Retour du premier test Windows (Brio 4K + MSFS 2024) : l'app se lançait, mais les
« inverser » ne faisaient rien, la vue avait de la latence et le look ressemblait
trop aux autres trackers. Cette version corrige les trois.

### Corrigé
- **Inversion par axe** : les interrupteurs du mode Avancé ne mettaient jamais à jour les
  réglages (`clicked(bool)` → `Signal.emit()` sans argument → `TypeError` avalé par Qt) ;
  correction de la connexion de signal + clic sur le libellé. Testé par script.
- **Assistant** : l'étape affichée et les boutons Retour/« Calibrer et terminer » ne se
  mettaient pas à jour au changement de page (`_update_nav` manquant dans `_next`/`_back`).
- **Latence** : voir « Performances ».

### Performances (latence & fluidité)
- **Sortie 120 Hz** découplée de la caméra : thread dédié qui extrapole la pose publiée
  (vitesse estimée, plafond 75 ms) et écrit `FT_SharedMem` à cadence fixe — plus de
  micro-saccades quand la caméra tourne à 30/60 ips, et compensation d'une partie du retard.
- **Horodatage capture** : le pipeline raisonne à `frame.ts` (et non à la fin de l'inférence)
  → l'âge extrapolé couvre l'inférence, les vitesses sont justes même à 30 ips.
- **One-Euro retuné** (moins de retard par défaut) : Fluidité 0 → 8 Hz/β 0.40, 100 → 0.45 Hz/β 0.03 ;
  défaut 40 % au lieu de 55 %. Les valeurs sont réparties de façon plus linéaire.
- **Caméra** : négociation MJPG 1280×720@60 puis essais successifs (640×480@60, 720p@30…)
  avec mesure réelle des ips, garde du meilleur format ; réduction à 640 px avant MediaPipe.
- **Extrapolation** dans `core/pose.extrapolate()` (testée).

### Interface
- **Nouveau thème clair « papier & encre »** (fond papier chaud, cartes blanches, encre,
  accent orange signal, typographie tabulaire) — volontairement distinct des UIs sombres néon.
- Contraste retravaillé (WCAG) : encre 15:1, textes secondaires ≥ 4.5:1, accents foncés
  pour le texte, bouton primaire #B9420A / blanc.
- **Cadran** : légende d'axes (YAW ←→ · PITCH ↑↓), anneau de zone morte, repère de roulis.
- Nouvelle ligne « Écart au neutre » (lacet/tangage) pour distinguer le capteur du rendu.
- **Raccourcis rebindables** : carte « Raccourcis » — cliquer sur F9/F10 ouvre une capture
  de touche (F1–F12, Inser, Suppr, Début, Fin, Page↑↓, Pause) ; gestion des doublons par
  échange ; `HotkeyManager` relance le listener global à chaud ; réglage persisté.
- Interrupteurs plus grands et contrastés, état actif visible.

### Qualité
- 33 tests (extrapolation, vitesse, non-régression pipeline), auto-test 15/15.
- Docs mises à jour (SPEC, ARCHITECTURE, TESTING, README, captures).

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
[0.3.0]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.3.0
[0.4.0]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.4.0
[0.5.0]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.5.0
[0.5.1]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.5.1
[0.5.2]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.5.2
[0.6.0]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.6.0
[0.6.1]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.6.1
[0.7.0]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.7.0
[0.8.0]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.8.0
[0.9.0]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.9.0
[0.10.0]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.10.0
[0.11.0]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.11.0
[0.11.1]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.11.1
[0.12.0]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.12.0
[0.13.0]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.13.0
[0.14.0]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.14.0
[0.15.0]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.15.0
[0.16.0]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.16.0
[0.17.0]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.17.0
[0.18.0]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.18.0
[0.19.0]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.19.0
[0.20.0]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.20.0
[0.21.0]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.21.0
[0.22.0]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.22.0
[0.23.0]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.23.0
[0.24.0]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.24.0
[0.25.0]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.25.0
[0.25.1]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.25.1
[0.26.0]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.26.0
[0.27.0]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.27.0
[0.28.0]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.28.0
[0.28.1]: https://github.com/Asanio06/pilotdeck/releases/tag/v0.28.1
