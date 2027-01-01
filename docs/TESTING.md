# Plan de test — PilotDeck

## Automatisé (à chaque push, CI GitHub Actions)

### Linux (`pytest`, 128 tests)
- `tests/test_core.py` : Pose, One-Euro, paramètres de fluidité, FSM de suivi,
  deadzone, limite douce, mapping, pipeline (auto-neutre, échelon, perte de visage,
  pause/reprise sans saut, recentrage, **vitesse estimée**, **extrapolation plafonnée**).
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

## Scripts de vérification UI (hors pytest, Qt offscreen)

- `scripts/render_ui.py` : rend la fenêtre + l'assistant en PNG (moteur factice) pour relire le design.
- Audits ponctuels : aucun texte tronqué (`sizeHint` vs largeur), ratios de contraste WCAG,
  géométrie des cartes, capture clavier (`KeyCaptureDialog` F8/Échap/invalide),
  interrupteurs d'inversion (clic → `settings.invert_*`), navigation de l'assistant.

## Ajouts 0.3.0 à la recette manuelle

- [ ] Mode Avancé : cocher « Inverser Yaw » → la vue part dans l'autre sens immédiatement
      (sans redémarrer). Idem Pitch/Roll/X/Y/Z.
- [ ] Carte Raccourcis : cliquer F9 → appuyer sur F8 → le libellé devient F8 et F8 recentre
      dans MSFS. Rebinder Pause sur une autre touche, vérifier l'échange si doublon.
- [ ] Fluidité 20 % vs 80 % : nette différence de réactivité ; à 40 % (défaut) pas de traînée.
- [ ] Caméra : lire « Caméra 1280×720 · 60 ips » dans le bandeau (sinon l'app est retombée
      sur 640×480@60 ou 720p@30 — le noter).
- [ ] Statistiques : Inférence < 15 ms et ips ≥ 50 sur le PC cible.

## 0.4.0

- `tests/test_simconnect.py` : parsing RECV_SIMOBJECT_DATA (int + string), RECV_EVENT,
  RECV_QUIT, buffers invalides, politique `should_auto_pause` (offs, déconnecté, cockpit,
  états hors cockpit 3/4/12/13/21/24, état inconnu, sim en pause).
- Auto-test gelé Windows : 19/19 (voir job « Release »).

## 0.5.0

- `tests/test_profiles.py` : expo (neutralité, dominance, borne), snapshot/apply/switch
  de profils (sauvegarde ancien avion, réapplique, titre identique/vide), format/parse
  des bindings joystick.
- Audit tailles colonne droite : `card.height() >= card.sizeHint().height()` sur 1180×820
  (aucune carte comprimée) + `QLabel` non tronqué + contrastes.
- Script interactif offscreen : bascule de profil → sliders/toggles réalignés ; clic toggle
  dans la fenêtre avancée → settings ; slider expo → setting.
- Recette manuelle : créer un vol avec avion A, modifier les réglages, changer d'avion (B),
  vérifier que les réglages de A reviennent en repassant sur A ; lier un bouton manette.

## 0.5.1
- `tests/test_instance.py` : verrou d'instance unique (acquisition, refus du second, libération).
- Script offscreen : `_reset_profile_fields` remet settings/sliders/toggles aux défauts et
  réécrit le profil de l'avion actif.

## 0.5.2
- `tests/test_camera.py` : seuil 60→48 / 30→24 / 15→12 (10 ips refusé pour un 30),
  `_measure_fps` sur caméra factice 100 ips (sortie anticipée), 12 ips, morte.
- Recette : bouton Diagnostic → section Caméra (format, annoncé, mesuré, essais) ;
  vérifier que le chip caméra affiche un débit mesuré cohérent (≈60 sur Brio en 720p60).

## 0.6.0
- `tests/test_log.py` : écriture + mode verbeux + rotation > 1 Mo.
- `tests/test_msfs_exe.py` : enable/disable/idempotence/backup, préservation des autres
  addons, refus d'un XML inconnu, `launch_command()` pythonw → `-m pilotdeck`.
- `tests/test_profiles.py` : export/import (enveloppe, carte brute, erreurs).
- Manuel Windows : cocher « Lancer avec MSFS (exe.xml) » → vérifier le bloc dans exe.xml et
  `exe.xml.pilotdeck.bak`; lancer MSFS → PilotDeck démarre avec lui.

## 0.6.1
- `tests/test_presets.py` : application d'un preset, préservation des inversions/gains non
  listés, nom inconnu sans effet, bornes de valeurs.

## 0.7.0
- `tests/test_gaze.py` : neutralité (0,0), signes droite/gauche/haut/bas, cas dégénérés/None.
- `test_landmarker_detects_sample_image` vérifie aussi `last_box` ∈ [0,1] et `last_gaze` borné.
- Manuel : activer « Suivi du regard (yeux) », regarder à gauche/droite/ haut/bas sans bouger la
  tête ; F9 recentre (le repos des yeux est absorbé).

## 0.8.0
- `tests/test_curves.py` : identité, forme (y(25/50/75), symétrie, hors bornes), validité,
  application dans map_axis/map_pose, aller-retour profils avec copie.
- Script UI : ouverture éditeur, changement de courbe par axe, reset, relecture au changement d'axe.
- Manuel : Réglages avancés → Courbes par axe… → glisser un point → vérifier la réponse en
  jeu ; « Réinitialiser cet axe » → retour linéaire.

## 0.9.0
- `tests/test_udp.py` : conversion (ordre/unités), envoi loopback + unpack, absence de récepteur,
  MultiWriter (broadcast + close).
- Manuel Windows : Réglages avancés → Sortie = UDP opentrack, redémarrer, configurer MotionDeck
  sur « opentrack(any tracker) » → le suivi doit passer par MotionDeck.

## 0.10.0
- `tests/test_timing.py` : `wait_until` (échéance respectée, sleeper puis micro-attente,
  échéance passée = retour immédiat), helpers no-op hors Windows.
- Manuel Windows : Diagnostic → « Sortie : 120 Hz, gigue de cadence ±X ms » (attendu < 0,5 ms) ;
  aperçu net et régulier (25 Hz) ; comparer le ressenti en jeu (plus de paquets/saccades).

## 0.11.0
- `tests/test_fluidity.py` : plafond de coupure 1€, plage de `smoothing_params`, porte
  d'outliers (tenue puis resynchronisation), mouvement rapide plausible accepté, migration
  de la zone morte (1,5° → 0,4°, valeurs personnalisées intactes).
- `tests/test_camera.py` : 720p90 en premier choix seulement si `camera_fps ≥ 60`.
- Simulation chiffrée (revue passe 2, `docs/FLUIDITY-REVIEW.md`) : σ repos 0,036° pour
  σ_in 0,15° ; échelon t90 117 ms ; sinus 1 Hz : retard 33/50/67 ms ; 0 rejet à 300°/s.
- Manuel Windows : vérifier dans Diagnostic la gigue de cadence (< 0,5 ms) ; comparer
  `Fluidité` 40 / 60 ; vérifier que la caméra annonce 60 ou 90 ips (jamais 30) ;
  tester en jeu un pan rapide (plus de saut au retournement).

## 0.12.0
- `tests/test_metrics.py` : percentiles p50/p95/p99 (100 valeurs), anneau (wrap 10/25),
  valeurs invalides ignorées, formatage vide/partiel.
- `scripts/bench_pipeline.py` : banc reproductible (voir tableau RELEASE_NOTES 0.12.0).
- Manuel Windows : ouvrir Diagnostic → lire la ligne
  `Latences ms p50/p95/p99 — attente image … · inférence … · pipeline … · âge écriture …` ;
  après un vol, `%APPDATA%\PilotDeck\pilotdeck.log` contient des lignes `latences — …` / 60 s.

## 0.13.0
- `tests/test_infer.py` : `infer_gpu` désactivé par défaut ; backend `cpu` par défaut ; tentative
  GPU jamais fatale (repli CPU, `detect()` ne lève pas).
- Mesures ROI crop (aucun gain + translation cassée) : voir RELEASE_NOTES 0.13.0.
- Manuel Windows : `--bench-infer 120` puis `--bench-infer 120 --gpu` → comparer p50/p95 et le
  backend ; lancer l'app avec `--gpu` si le GPU est plus rapide et stable.

## 0.14.0
- `tests/test_physics.py` : gain 0 → zéro ; G latéral → x opposé + roulis ; G longitudinal →
  recul + tangage ; bornes ±30 mm / ±3° ; buffet seulement si `stall` ; décroissance sans données.
- `tests/test_simconnect.py` : `parse_accel` (3 doubles, NaN/trop court → None), `parse_stall`.
- Manuel Windows (dans le sim, avec SimConnect) : activer « Effets physiques (G, vibrations) » →
  en vol, un virage appuyé doit tirer la tête latéralement, une accélération franche la plaquer
  en arrière, un décrochage la faire vibrer ; sans SimConnect, rien ne bouge.

## 0.15.0
- `tests/test_ground.py` : ordre de rugosité des surfaces, silence à l'arrêt / en vol, gravier >
  asphalte, vitesse ↑ ⇒ vibration ↑, gain 0 ⇒ zéro, toucher avec impulsion puis retombée.
- `tests/test_simconnect.py` : `parse_ground` (4 champs, NaN/trop court → None).
- Manuel Windows : activer « Roulement piste & toucher » → au roulage la tête vibre d'autant
  plus que la surface est rugueuse (herbe/gravier vs béton), et un toucher franc donne une
  impulsion amortie ~0,3 s.

## 0.16.0
- `tests/test_gyro.py` : parsing `G yaw pitch roll` (invalides/NaN/absurde → None) ; intégration
  à débit constant (90°/s × 0,1 s = 9,0°) ; trapèzes sur intervalle partiel (2,0°) ; données
  insuffisantes ou périmées → None ; âge / clear.
- Manuel Windows (avec un MPU-6050 flashé via `scripts/gyro_firmware_arduino.ino`) :
  `settings.json` → `gyro_enabled: true`, `gyro_port: "COM3"` ; vérifier dans `pilotdeck.log`
  « gyro : lecture de COM3 à 115200 bauds » et dans le statut `gyro.count` qui monte.

## 0.17.0
- `tests/test_camera.py` : 720p@90 non sondé sauf `camera_fps >= 90` ; rejet anticipé d'un
  format 30 ips visé 90 en < 0,65 s.
- Manuel Windows : lancer PilotDeck avec la Brio → la caméra doit être prête en ~1–2 s ;
  `camera.log` montre « DSHOW : ouverture en … ms » puis un seul essai « 1280×720@60 → …, mesuré
  60 ips (… ms) ».

## 0.18.0
- `tests/test_camera.py` : chauffe tolérante (grab False transitoires) ; cache
  `camera_choice.json` (aller-retour).
- Manuel Windows : premier lancement → ouverture en ~1 s puis un seul essai mesuré ~60 ips ;
  deuxième lancement → `camera_choice.json` réessayé d'abord (même une seule ligne de note).

## 0.19.0
- `tests/test_hold.py` (7) : bruit gelé après le dwell, mouvement rapide sans latence,
  verrouillage après arrêt, dérive lente sous le seuil puis libération, petit mouvement
  volontaire libéré, désactivé = passthrough, translations jamais gelées.
- `scripts/bench_pipeline.py` : σ repos 0,000° aux 4 niveaux (avant 0,044/0,036/0,030/0,024°).
- Manuel Windows : s'arrêter après un mouvement → la vue se fige (zéro tremblement) ; bouger
  à nouveau → reprise immédiate. Amplitude 1,5–1,8 en A320 → atteindre le panel en haut à droite.

## 0.20.0
- `tests/test_curves.py` : la courbe yaw s'applique sur la plage tête ±50° (pas ±160° de limite) ;
  continuité linéaire au-delà de la plage (25°/50°/70°/±70°).
- Manuel Windows : éditeur de courbes → un point à 25 % correspond à 12,5° de lacet de tête
  (50 % à 25°, 75 % à 37,5°).

## 0.21.0
- `tests/test_curves.py` +2 : identité 5 points (1/6…5/6), points de grille, interpolation,
  symétrie, 4 valeurs refusées ; courbe 3 points legacy inchangée sur 25/50/75 %.
- Hors écran : 5 points par défaut, glisser stocke 5 valeurs, identité arrondie retirée,
  legacy 3 pts rééchantillonnée, capture `/tmp/curves5.png` relue (5 pastilles + étiquettes).
- Manuel Windows : ouvrir l'éditeur → 5 pastilles à 17/33/50/67/83 % ; glisser un point →
  recharger l'éditeur → la forme est conservée.

## 0.22.0
- `tests/test_hold.py` réécrit (veille douce, 7 tests) ; `tests/test_fluidity.py` : schema 2 et
  migration `still_hold` → 122 tests ; bench σ repos = chiffres 0.17.
- Manuel Windows : lancer sans toucher aux options → sentir identique à la 0.17 ; activer
  « Lissage renforcé au repos (doux) » → repos plus calme sans gel ni à-coup.

## 0.23.0
- `tests/test_camera.py` +3 (faux `cv2.VideoCapture`) : ouverture constructeur seule (1 seule
  ouverture, `_apply` non appelée, cache écrit) ; FPS ignoré au constructeur → 2e format réglé
  par `set()` sur le même handle (640×480@60 accepté, cache mis à jour) ; params refusés →
  ouverture simple + `_apply` (4 réglages).
- `tests/test_hold.py` : reprise après veille = rattrapage doux par offset (pas max 4,6°,
  convergence < 0,2° en 0,5 s).
- `ruff check --select F821,F811,E9` : propre.

## 0.24.0
- `tests/test_hold.py` : `test_hysteresis_no_flapping_with_moderate_noise` (bruit ±0,12° :
  veille en 9 trames, 0 sortie sur 300, p2p sortie 0,046° pour 0,24° en entrée) ; seuils des
  autres tests = entrée 8 °/s, sortie 18 °/s, dwell 0,15 s, EMA 0,20.
- Mesure pipeline (15° de lacet, 12 s) : veille 100 % pour σ_in 0,15/0,3/0,5/0,8° ; σ sortie
  0,030/0,062/0,105/0,174° (contre 0,089/0,182/0,314/0,527° sans l'option).
- Manuel Windows : activer « Lissage renforcé au repos (doux) », poser la tête → la vue ne doit
  plus trembler par rafales ; un mouvement franc repart immédiatement.

## 0.25.0
- Aucun nouveau test (126) ; `test_open_uses_constructor_format_single_open` couvre toujours
  les params du constructeur (désormais avec `CAP_PROP_BUFFERSIZE=1`).
- Manuel Windows : jouer avec la fenêtre PilotDeck RECOUVERTE par MSFS → plus de conversion
  d'aperçu ; vérifier `pilotdeck.log` (résumé minute : « latences — … » + alerte éventuelle
  « ⚠ cadence de suivi < 50 ips »).

## 0.25.1
- Aucun nouveau test (126) ; garde d'aperçu : fenêtre active → aperçu jamais sauté.
- Vérifications faites : `pytest` 126, `ruff` F821/F811/E9 propre, banc pipeline = chiffres
  0.17, `render_ui.py` hors écran OK, exe de la release `sha256sum -c` OK (`E301D058…`),
  portable : `__version__ = "0.25.0"` dans le zip (avant rebuild 0.25.1).

## 0.26.0
- `tests/test_engine_loop.py` (+2) : `_writer_loop` cadencé 120 Hz avec flux vivant (240 écritures
  en 2 s, période médiane 8,33 ms, p95 8,37, max 16,69, `_st_pace` p50 0,01 / p95 0,05 /
  p99 0,13 ms, pause → neutre) ; `_run` complet avec caméra/landmarker factices (tracking,
  has_face, fps_proc, inference_ms, _st_infer.count, slot horodaté). → 128 tests.

## 0.27.0
- `tests/test_hold.py` : gel après fixation (`frozen` en < 1,5 s, sortie strictement constante),
  dégel à 1,5° avec reprise douce, pas de gel en mouvement continu, gel ≤ 0,6 s après un arrêt
  depuis 200 °/s, bruit amorti puis figé → **131 tests**.
- Simulation : arrêt → gel 0,40–0,52 s (30–400 °/s) ; panoramique 3 °/s jamais gelé.
- Manuel Windows : activer « Lissage renforcé au repos (doux) », regarder la tablette Fenix,
  ne plus bouger ~0,5 s → la vue s'arrête net et on clique le bouton ; rebouger → ça repart.

## 0.28.0
- `tests/test_hold.py` réécrit (8 tests) : panoramiques 1,5 et 2 °/s jamais gelés et sortie =
  pose exacte ; mouvement 300 °/s exact ; repos bruité → gel ≤ 0,5 s puis sortie strictement
  constante ; arrêt 200 °/s → gel ≤ 0,65 s ; écart 0,4° reste gelé, rupture à 1,0° → reprise
  douce (0 < pas < 1,0°), regel après 0,30 s ; translations intactes → **128 tests**.
- Simulation pipeline : gel à 0,32 s pour σ_in 0,15/0,3/0,5° (sortie σ 0,000°) ; panoramique
  2 °/s → 0 trame gelée.
- Manuel Windows : option « Gel au repos (viser/cliquer) » → bouger lentement (2–3 °/s) : aucun
  freeze ; s'arrêter sur la tablette ~0,4 s → vue figée, clic ; rebouger → reprise sans saut.

## 0.28.1
- Aucun nouveau test (128) ; revue d'artefacts : exe et portable de la release 0.28.0 téléchargés
  et vérifiés (`sha256sum -c` OK), `__version__` dans le zip = 0.28.0, selftest 19/19, CI/Release
  success ; `ruff` propre ; banc = chiffres 0.17 (σ 0,044/0,036/0,030/0,024°) ; rendu hors écran OK.
- Tooltip « Gel au repos (viser/cliquer) » : `**` retirés (affichage clair en infobulle Qt).
