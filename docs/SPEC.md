# Spécification — PilotDeck 0.28.1

> Head tracking webcam pour Microsoft Flight Simulator 2020 / 2024.
> Ce document fixe le périmètre de la version 0.2.0 (« première version utilisable »),
> ses exigences vérifiables et la feuille de route au-delà.

## 1. Contexte et objectif

Un pilote de MSFS 2024 sans TrackIR veut regarder autour de lui en tournant la tête,
avec sa webcam (Logitech Brio 4K). Les solutions existantes sont soit complexes
(opentrack : courbes, réglages, deux logiciels), soit incomplètes (pas d'inversion par axe,
pas de hotkeys joystick, pas de wizard, projets abandonnés), soit payantes.

**Objectif** : une application Windows unique, jolie, simple (trois réglages + deux
raccourcis), qui écrit la pose dans le protocole que MSFS lit nativement — sans opentrack,
sans laisser de trace dans le registre à la fermeture.

## 2. Périmètre

### Dans la version 0.2.0
- Capture webcam (Windows : DirectShow puis Media Foundation ; Linux : V4L2 pour les tests).
- Estimation de pose 6DoF via MediaPipe Face Landmarker (local, CPU).
- Filtrage One-Euro adaptatif par axe.
- Mapping : sensibilité, zone morte, inversion par axe, gain de translation.
- Neutralisation automatique au démarrage + recentrage manuel (F9).
- Pause / reprise (F10) avec retour au neutre.
- Sortie TrackIR/FreeTrack via `NPClient64.dll` d'opentrack (ISC) + shared memory.
- Gestion propre du hook registre NPClient (sauvegarde, restauration).
- Interface graphique sombre (PySide6) : cadran, lecture de pose, aperçu caméra,
  réglages rapides, mode avancé, assistant 3 étapes, bouton Diagnostic.
- Auto-test sans interface (`--self-test`).
- Packaging Windows (PyInstaller onedir), CI GitHub Actions (Linux tests + Windows build + auto-test),
  release automatique par tag.

### Hors périmètre (roadmap, § 9)
- Auto-pause via SimConnect (menus, hors cockpit), profils par avion.
- Physique de tête (G, turbulence, roulement piste).
- Téléphone comme capteur, eye tracking, autres jeux (la sortie TrackIR les couvre déjà).
- Installeur signé, auto-update.

## 3. Exigences fonctionnelles

| ID | Exigence | Vérification |
|---|---|---|
| FR-01 | L'application capture la webcam à la résolution/fps configurés (défaut 1280×720@60, MJPG) | statut caméra UI + `--self-test` (Windows) |
| FR-02 | Chaque image est horodatée et seule la dernière image est traitée (pas de file) | revue de `camera.py` / `camera.latest()` |
| FR-03 | La pose est estimée en 6DoF (yaw, pitch, roll, x, y, z) par image | `test_landmarker_detects_sample_image`, `--self-test` |
| FR-04 | La pose est exprimée dans la convention FreeTrack : yaw+ gauche, pitch+ haut, roll+ gauche, mm | `test_matrix_to_pose_signs`, `test_pose_to_freetrack_units_and_clamps` |
| FR-05 | La pose est lissée par un One-Euro par axe ajusté par le curseur Fluidité (0–100) | `test_one_euro_*`, `test_smoothing_params_monotonic` |
| FR-06 | Un neutre est capturé automatiquement (8 premières images) ou via F9 ; la sortie est relative au neutre | `test_pipeline_autoneutral_and_step`, `test_pipeline_recenter` |
| FR-07 | Chaîne de mapping par axe : inversion → zone morte → gain → limite douce (tanh) | `test_mapping` |
| FR-08 | Sensibilité (1.0–4.0×) règle yaw ; pitch = 0.8 × sensibilité ; gain translation 0.2–2.5× | `test_map_params_from_settings` |
| FR-09 | En cas de perte de visage, la dernière pose est gelée (pas de saut) ; état uncertain ≤ 0,3 s puis lost | `test_fsm_lifecycle`, `test_pipeline_hold_on_loss_and_regain` |
| FR-10 | À la reprise après perte, la sortie raccorde sans saut (offset décroissant ~0,3 s) | `test_pipeline_hold_on_loss_and_regain` |
| FR-11 | La pause met la sortie à zéro ; la reprise recapture un neutre sans saut | `test_pipeline_pause_resume_no_jump` |
| FR-12 | La pose finale est écrite dans `FT_SharedMem` au layout exact de 108 octets (offset et types) | `test_heap_layout_size_and_offsets` + `--self-test` Windows |
| FR-13 | La pose écrite est relue correctement par `NPClient64.dll` (`NP_GetData`) | `--self-test` Windows (CI) |
| FR-14 | Au démarrage, la clé `HKCU\Software\NaturalPoint\NATURALPOINT\NPClient Location\Path` est sauvegardée puis réécrite vers le dossier bridge | `--self-test` Windows (aller/retour) |
| FR-15 | À la fermeture propre, la valeur précédente est restaurée (ou la valeur supprimée s'il n'y en avait pas) | `--self-test` Windows, `HookManager.restore()` |
| FR-16 | Les raccourcis globaux F9 (recentrer) et F10 (pause) fonctionnent même quand MSFS a le focus | manuel Windows |
| FR-17 | L'UI affiche : état du visage, bridge, caméra, pose courante (°/mm), jitter, temps d'inférence, ips | revue `main_window._tick` + captures `docs/screenshot.png` |
| FR-18 | Au premier lancement, un assistant 3 étapes (caméra, éclairage, position) s'affiche et persiste `wizard_done` | revue `SetupWizard` + capture |
| FR-19 | L'éclairage est évalué (luminance moyenne) avec conseils : trop sombre < 62, trop clair > 215 | revue `_update_light` |
| FR-20 | Un auto-test sans interface vérifie modèle, pipeline, mapping, écriture FT, lecture NPClient, hook | `pytest` (`test_selftest_passes`) + CI Windows |
| FR-21 | Le diagnostic est accessible depuis l'UI et copiable | revue `DiagnosticsDialog` |
| FR-22 | Les réglages sont persistés en JSON (`%APPDATA%\PilotDeck\settings.json` ; `~/.config/pilotdeck` ailleurs) | `test_settings_roundtrip` |
| FR-23 | Un fichier de réglages corrompu ou inconnu ne bloque pas le démarrage (retour aux défauts) | `test_settings_load_corrupt`, `test_settings_unknown_keys_ignored` |

## 4. Exigences non fonctionnelles

| ID | Cible | Mesure |
|---|---|---|
| NFR-01 | Latence de bout en bout < 45 ms à 60 ips (capture 16,7 + conversion ~2 + inférence ≤ 10 + filtre/mapping < 1 + écriture) | journal d'inférence UI, mesure manuelle |
| NFR-02 | Jitter au repos < 0,1° RMS (avec défauts Fluidité 55 / zone morte 1,5°) | champ `jitter` de l'UI / banc |
| NFR-03 | Réponse à un échelon : 90 % en < 120 ms (Fluidité 55) | `test_pipeline_autoneutral_and_step` + banc |
| NFR-04 | Consommation CPU raisonnable sans GPU (inférence 5–25 ms/image sur CPU) | mesure `inference_ms` |
| NFR-05 | Aucun fichier ni clé de registre résiduel après arrêt propre | `--self-test` + inspection registre |
| NFR-06 | Aucune donnée ne quitte la machine | revue de code (pas de réseau) |
| NFR-07 | Un seul écrivain de pose : PilotDeck ne cohabite pas avec opentrack/MotionDeck/TrackIR (message d'aide) | README, conseil UI |
| NFR-08 | L'app démarre et affiche l'UI en < 2 s (hors chargement modèle ~0,5 s) | manuel |
| NFR-09 | Un crash ou une fermeture brutale ne laisse pas MSFS sans pont de façon permanente (clé réécrite au lancement suivant) | logique `HookManager.install()` |
| NFR-10 | L'archive Windows fait < 400 Mo (idéalement < 250 Mo) | artefact CI |

## 5. Critères d'acceptation de la release 0.2.0

1. Tous les tests `pytest` passent sur Linux (CI).
2. Le build Windows passe sur `windows-latest` et `PilotDeck-tools.exe --self-test`
   sort en code 0 (modèle détecté, pipeline OK, `FT_SharedMem` écrite, `NP_GetData` lue,
   hook registre écrit/restauré).
3. L'archive `PilotDeck-v0.2.0-windows-x64.zip` est attachée à la Release GitHub.
4. Test manuel utilisateur (Asane, Brio 4K, MSFS 2024) : l'assistant se termine, la vue bouge
   dans le bon sens (sinon inversion par axe disponible), F9 et F10 fonctionnent, la
   fermeture de PilotDeck restaure le registre.

## 6. Plan de test

| Niveau | Quoi | Où |
|---|---|---|
| Unitaire | pose, filtres, FSM, mapping, config, struct FreeTrack | `tests/test_core.py`, `tests/test_protocol.py`, `tests/test_integration.py` |
| Intégration Linux | MediaPipe sur l'image d'exemple (2 images successives) | `test_landmarker_detects_sample_image` |
| Auto-test processus | pipeline synthétique (neutre, échelon, perte, pause, reprise) | `pilotdeck/selftest.py` — `--self-test` |
| CI Windows | exe gelé + `FT_SharedMem` + `NPClient64.dll` + registre | `.github/workflows/ci.yml` |
| Manuel | MSFS 2024, caméra réelle, hotkeys, ressenti de fluidité | checklist §5.4 |

## 7. Risques et parades

| Risque | Impact | Parade |
|---|---|---|
| Signes d'axes inversés dans MSFS (convention TrackIR) | vue à l'envers | 6 toggles d'inversion dans l'UI + défauts tirés de `fttypes.h` (« pitch positif = haut », etc.) |
| `NPClient64.dll` incompatible avec une version future de MSFS | pas de mouvement | DLL ISC remplaçable (dossier `bridge/`), chemin documenté |
| Webcam qui ne délivre pas 60 ips (auto-exposition) | latence | fallback résolution/fps, affichage des ips mesurés dans l'UI |
| Conflit avec opentrack / MSFS-HeadTrack | jitter | un seul écrivain ; README + conseils |
| PyInstaller + MediaPipe (dépendances natives) | build cassé | auto-test de l'exe gelé en CI à chaque build |
| SmartScreen (exe non signé) | friction | README (« Informations complémentaires ») ; signature en roadmap |

## 8. Feuille de route

| Version | Contenu |
|---|---|
| **0.2.0** (cette release) | moteur webcam + mapping + UI + wizard + bridge NPClient propre + auto-test + CI/release |
| 0.3.0 | auto-pause via SimConnect (menus / hors cockpit), profils par avion (titre SimConnect), hotkeys rebindables + boutons joystick |
| 0.4.0 | module physique (G, turbulence, roulement, touché), presets par type d'appareil |
| 0.5.0 | téléphone comme capteur (Wi-Fi/USB), sortie UDP (opentrack/MotionDeck), import/export profils |
| 1.0.0 | eye tracking optionnel, installeur signé, auto-update, autres jeux compatibles TrackIR |


---

## 9. Ajouts de la version 0.3.0 (retour du premier test Windows)

| ID | Exigence | Vérification |
|---|---|---|
| FR-24 | Les interrupteurs d'inversion (Yaw, Pitch, Roll, X, Y, Z) mettent à jour les réglages immédiatement, au clic sur l'interrupteur comme sur le libellé | test UI scripté (offscreen) ; `test_map_axis_invert_gain_limit` |
| FR-25 | La sortie FreeTrack est écrite à cadence fixe 120 Hz, indépendante de la fréquence caméra, avec extrapolation bornée de la pose (voir FR-79 : 1 trame max) | revue `app._writer_loop` ; `test_extrapolate_linear_and_clamped` |
| FR-26 | La pose est horodatée au temps de capture (`frame.ts`) pour que l'âge extrapolé couvre l'inférence | revue `app._run` |
| FR-27 | La caméra négocie MJPG 1280×720@60, mesure les ips réels, et retombe sur 640×480@60 / 720p@30 si besoin | revue `camera._open` ; statut UI |
| FR-28 | L'image envoyée à MediaPipe est réduite à 640 px de large quand la capture est plus grande | revue `app._run` |
| FR-29 | Deux raccourcis globaux rebindables (Recentrer, Pause) : capture de touche dans l'UI (F1–F12, Inser, Suppr, Début, Fin, Page↑↓, Pause), doublons échangés, réglages persistés, listener relancé à chaud | script KeyCaptureDialog + `HotkeyManager.update` ; manuel Windows |
| FR-30 | L'assistant met à jour l'étape affichée et les boutons (Retour / Calibrer et terminer) à chaque changement de page | script offscreen |
| FR-31 | L'interface utilise le thème clair « papier & encre » (distinct des UIs sombres), contrastes WCAG vérifiés (texte ≥ 4.5:1), aucun texte tronqué | audit contraste + captures `docs/screenshot*.png` |
| FR-32 | Le cadran affiche la légende d'axes (YAW ←→ · PITCH ↑↓), un anneau de zone morte et le trait de roulis | capture |

### NFR mis à jour (0.3.0)

| ID | Cible |
|---|---|
| NFR-01 | Latence de bout en bout < 45 ms visée ; l'extrapolation 120 Hz compense jusqu'à une trame (16,7 ms, depuis 0.11.0) |
| NFR-02 | Jitter au repos < 0,1° RMS avec Fluidité 40 % par défaut (mesuré 0,036° pour σ_in 0,15°) |
| NFR-03 | Réponse à un échelon : 90 % en < 130 ms à Fluidité 40 % (One-Euro retuné : mesuré 117 ms) |
| NFR-11 | Sortie 120 Hz avec gigue de cadence < 2 ms (période 8,33 ms) |


---

## 10. Ajouts de la version 0.4.0 — intégration simulateur

| ID | Exigence | Vérification |
|---|---|---|
| FR-33 | Client SimConnect en lecture seule (ctypes) : `CAMERA STATE`, `TITLE`, évènement `Pause` ; reconnexion automatique ; inactif sans `SimConnect.dll` sans jamais planter | `tests/test_simconnect.py` (parsing/politique) ; `simconnect.py` |
| FR-34 | Auto-pause : le suivi est suspendu quand le sim est en pause ou que l'état caméra est connu et ≠ cockpit (2) ; reprise automatique ; anti-rebond 0,4 s ; recalage neutre à la reprise | `test_should_auto_pause_policy` ; `Engine._update_auto_pause` ; recette manuelle |
| FR-35 | Réglage `autopause` (défaut vrai) + toggle « Pause auto hors cockpit » (infobulle explicative) dans la carte Avancé | UI offscreen |
| FR-36 | Chip d'en-tête `Sim` : `cockpit` (vert) / `hors cockpit` (ambre) / `hors ligne` (gris), infobulle = titre de l'avion ou erreur | UI offscreen |
| FR-37 | Découverte de `SimConnect.dll` : réglage `simconnect_dll`, `PILOTDECK_SIMCONNECT`, SDK (`C:\MSFS 2024 SDK`, `%MSFS_SDK%`), Steam, dossier app, `%LOCALAPPDATA%\PilotDeck` | `default_dll_candidates` |
| FR-38 | La CI Windows produit l'exécutable PyInstaller et l'attache à la release (auto-test 19/19 dans le binaire gelé) | run GitHub Actions |

### Non-fonctionnel
- NFR-14 : aucune écriture SimConnect (pas de SetDataOnSimObject, pas de transmettre) ;
  l'auto-pause ne doit ajouter aucune latence au pipeline (traitement hors thread temps réel).


---

## 11. Ajouts de la version 0.5.0 — profils, expo, manette, confort

| ID | Exigence | Vérification |
|---|---|---|
| FR-39 | Profils par avion : les champs de réglage (liste `PROFILE_FIELDS`) sont mémorisés sous le `TITLE` SimConnect ; au changement d'avion l'ancien est sauvé, le nouveau est appliqué s'il existe ; les widgets se réalignent | `tests/test_profiles.py` + script UI offscreen (stamp → refresh) |
| FR-40 | Expo : `apply_expo` (k borné 0..0.9), appliqué après la zone morte sur signal normalisé par la limite ; expo=0 strictement neutre | `test_expo_neutral_at_zero_and_softens_center` |
| FR-41 | Boutons joystick : capture (watcher), format « J0·B5 », liaison Pause/Recentrer, action sur front montant ; sans joystick : aucun effet | `test_joystick_binding_format_parse` ; recette manuelle |
| FR-42 | Cadre du visage dans l'aperçu (coordonnées normalisées), `None` si visage perdu | `last_box` du landmarker + rendu |
| FR-43 | Réglages avancés dans une fenêtre dédiée (lien en pied), sans compression des cartes de la colonne droite | audit tailles (`height >= sizeHint`) + captures |

### Non-fonctionnel
- NFR-15 : la colonne droite ne doit jamais être comprimée : `card.height() >= card.sizeHint().height()`
  pour la taille par défaut 1180×820. Vérifié par script.

### Limites / différé
- Courbes multi-points par axe : reportées à une version ultérieure.


---

## 12. Ajouts 0.5.1 — garde-fous

| ID | Exigence | Vérification |
|---|---|---|
| FR-44 | Une seule instance GUI à la fois : la seconde affiche un avertissement et quitte sans toucher au matériel | `tests/test_instance.py` ; recette Windows |
| FR-45 | « Réinitialiser les réglages » restaure les `PROFILE_FIELDS` aux défauts (`Settings()`), met à jour le profil de l'avion actif et réaligne l'UI | script offscreen (`_reset_profile_fields`) |


---

## 13. Correctif 0.5.2 — négociation caméra & sliders

| ID | Exigence | Vérification |
|---|---|---|
| FR-46 | La sonde ips s'exécute avant tout import MediaPipe (`camera.start(); wait_ready()` avant le thread de traitement) | revue `Engine.start` |
| FR-47 | Mesure : 2 images jetées, débit = (N−1)/(t_N−t_1) via `grab()`, sortie anticipée à 6 images si ≥ seuil, fenêtre ≤ 0,9 s / 24 images | `test_measure_fps_*` |
| FR-48 | Aucun format accepté sans mesure : seuil `fps_threshold(fps) = max(12, 0.8·fps)` pour tous les formats ; repli = meilleur débit mesuré | `test_fps_threshold_blocks_fake_30fps_config` + revue `_open` |
| FR-49 | Watchdog : débit réel < 60 % de l'annoncé après 5 s → une renégociation (+ note) | revue `CameraStream.run` |
| FR-50 | Journal des essais caméra dans `camera.log` et dans le Diagnostic | revue `_write_notes`, `DiagnosticsDialog` |
| FR-51 | Sliders peints maison (`FlatSlider`) : poignet rond fermé, remplissage/restant propres, clic direct, molette, virgule décimale | capture zoom×2 + revue |


---

## 14. Ajouts 0.6.0 — journal, échange de profils, autostart, latence

| ID | Exigence | Vérification |
|---|---|---|
| FR-52 | Journal `pilotdeck.log` (rotation > 1 Mo) + `--verbose`/`PILOTDECK_VERBOSE` ; jamais d'exception | `tests/test_log.py` |
| FR-53 | Export/import des profils (JSON, fusion, champs inconnus ignorés, erreurs explicites) | `test_export_import_profiles_roundtrip` |
| FR-54 | exe.xml : `enable` ajoute un unique bloc `<Launch.Addon>` PilotDeck (sauvegarde `.bak`, XML validé, encodage conservé), `disable` le retire, `enable` refuse un XML sans `</SimBase.Document>` | `tests/test_msfs_exe.py` |
| FR-55 | Toggle « Lancer avec MSFS (exe.xml) » : désactivé sans exe.xml (message), resynchronisé sur l'état réel du fichier | script offscreen + revue `_on_autostart` |
| FR-56 | Latence mesurée (âge capture→écriture, EMA 0,9/0,1) affichée dans les stats | revue `_writer_loop` + UI |


---

## 15. Ajouts 0.6.1 — presets et documentation EN

| ID | Exigence | Vérification |
|---|---|---|
| FR-57 | Presets « Avion léger », « Liner », « Hélico », « Réactif » : n'appliquent que sensibilité, fluidité, zone morte, expo, gain translation (inversions inchangées) | `tests/test_presets.py` |
| FR-58 | Documentation utilisateur en anglais (`README.en.md`) | relecture |


---

## 16. Ajouts 0.7.0 — suivi du regard (yeux)

| ID | Exigence | Vérification |
|---|---|---|
| FR-59 | `gaze_from_landmarks` : (gx, gy) normalisés depuis les iris ; gx>0 = regard vers la droite de l'image (gauche pilote), gy>0 = vers le haut ; borné ±1.5 ; None si points dégénérés | `tests/test_gaze.py` |
| FR-60 | Option « Suivi du regard (yeux) » : `eye_gain` 0 par défaut, 12° activé ; yaw += gx·eye_gain, pitch += gy·eye_gain·0.6 ; appliqué avant le pipeline (le neutre absorbe le repos) | `Engine._run`, script UI |
| FR-61 | `eye_gain` mémorisé dans les profils par avion ; le toggle se resynchronise au changement de profil et à la réinitialisation | `refresh()` + `_reset_profile_fields` |


---

## 17. Ajouts 0.8.0 — courbes de réponse par axe

| ID | Exigence | Vérification |
|---|---|---|
| FR-62 | `apply_curve(v, curve)` : 3 points y réglables à x=25/50/75 %, extrémités fixes 0→0 et 100→100, interpolation par morceaux, symétrie de signe, entrée bornée [-1,1] | `tests/test_curves.py` |
| FR-63 | La courbe s'applique dans `map_axis` après zone morte/expo et avant gain/limite douce ; `MapParams.curves` lit `Settings.curves` | `test_map_axis_applies_curve_after_deadzone`, `test_map_pose_uses_per_axis_curve` |
| FR-64 | Éditeur graphique `CurveCanvas` + `CurveEditorDialog` (sélecteur Yaw/Pitch/Roll/X/Y/Z, glisser 3 points, reset par axe) ; bouton d'ouverture dans Réglages avancés | script UI offscreen + captures |
| FR-65 | `curves` fait partie des `PROFILE_FIELDS` (copie profonde au snapshot, import/export JSON) | `test_curves_survive_profile_roundtrip` |
| FR-66 | Une courbe strictement linéaire n'est pas stockée (nettoyage de `settings.curves`) | script UI offscreen |


---

## 18. Ajouts 0.9.0 — sortie UDP opentrack-compatible

| ID | Exigence | Vérification |
|---|---|---|
| FR-67 | Format UDP identique au module `proto-udp` d'opentrack : 48 octets `double[6]` = [TX, TY, TZ (cm), Yaw, Pitch, Roll (rad)], little-endian, envoyé à 127.0.0.1:4242 | `tests/test_udp.py` (loopback réel) |
| FR-68 | Réglage `output_mode` : `trackir` (défaut) · `udp` · `both` ; en `udp` : aucun writer FreeTrack, aucun hook registre NPClient | revue `Engine._build_writer`/`start` |
| FR-69 | `UdpPoseWriter.write` ne lève jamais (récepteur absent) ; `close()` libère le socket | `test_udp_writer_tolerates_missing_receiver` |
| FR-70 | Combo « Sortie » dans Réglages avancés, pris en compte au prochain démarrage | capture + revue |


---

## 19. Correctif 0.10.0 — fluidité (cadence & aperçu)

| ID | Exigence | Vérification |
|---|---|---|
| FR-71 | Sous Windows, résolution timer 1 ms active pendant toute la vie de l'Engine (`timeBeginPeriod(1)` / `timeEndPeriod(1)`) | revue `win_timer` + `Engine.start/stop` |
| FR-72 | Boucle de sortie à échéance absolue (`next_t += période`) avec attente hybride `wait_until` (wait puis micro-attente ≤1,2 ms) ; resynchronisation si retard > 50 ms | revue `_writer_loop` ; `tests/test_timing.py` |
| FR-73 | Priorités Windows : writer HIGHEST (2), engine et caméra ABOVE_NORMAL (1) | revue `boost_current_thread` |
| FR-74 | Aperçu : mis à jour à chaque tick (25 Hz), largeur 720 px max, lissage du scaling ; aperçus assistant 640/560 px | revue `_tick` / `CameraPreview` |
| FR-75 | Réveil de l'engine sur évènement d'image (`wait_new`) au lieu d'un polling | revue `_run` / `CameraStream.wait_new` |
| FR-76 | Horizon d'extrapolation ≤ 50 ms (âge max 75 ms) | constantes `app.py` |
| FR-77 | Gigue de cadence de sortie mesurée (EMA |Δt − période|) exposée dans le statut et le Diagnostic | revue `_writer_loop` + UI |

---

## 20. Correctif 0.11.0 — fluidité (horloge, filtres, prédiction)

| ID | Exigence | Vérification |
|---|---|---|
| FR-78 | Tous les horodatages temps réel (images caméra, dt du filtre, âge du writer, fps mesurés) utilisent `time.perf_counter()` — jamais `time.monotonic()` (quantifié 15,6 ms en Python 3.12/Windows) | revue `camera.py`, `app.py` |
| FR-79 | Extrapolation bornée : horizon ≤ 1/60 s, âge max 50 ms, désactivée sous 15°/s ; vitesse de sortie lissée (EMA 0,15) et bornée ±500°/s (rotations) / ±1500 mm/s | revue `app.py`, `pipeline.py` ; `tests/test_core.py` |
| FR-80 | One-Euro : `smoothing_params` dans la plage littérature (fcmin 0,55–3,0 Hz ; β 0,015–0,10), coupure plafonnée par axe (`max_cutoff`), d_cutoff 1 Hz | `tests/test_fluidity.py`, `tests/test_core.py` |
| FR-81 | Porte d'outliers : rejet d'un saut > max(12°, 400°/s·dt+8°) (pose tenue), 3 rejets consécutifs → resynchronisation, reset sur perte/pause/reprise | `tests/test_fluidity.py` |
| FR-82 | Windows : `SetProcessInformation(PowerThrottling, EXECUTION_SPEED|IGNORE_TIMER_RESOLUTION)` au démarrage ; writer en MMCSS « Pro Audio » avec repli HIGHEST | revue `win_timer.py`, `app.py` |
| FR-83 | Zone morte par défaut 0,4°, presets 0,3–0,6°, migration `schema` 1 des anciens réglages (1,5° uniquement) | `tests/test_fluidity.py`, `tests/test_presets.py` |
| FR-84 | Capture 1280×720@90 tentée en premier choix (acceptée si ≥ 80 % mesuré), repli 60/30 | revue `CameraStream._configs` |
| FR-85 | UI : `QTimer.PreciseTimer` ; tick ignoré fenêtre cachée/minimisée | revue `ui/main_window.py` |

---

## 21. Correctif 0.11.1 — revue n°2

| ID | Exigence | Vérification |
|---|---|---|
| FR-86 | Changer `smoothing` en vol conserve l'état des filtres One-Euro (pas de saut sur la mesure brute) | `test_changing_smoothing_in_flight_does_not_jump` |
| FR-87 | La migration zone morte 1,5° → 0,4° s'applique aussi aux profils par avion (valeurs personnalisées intactes) | `test_deadzone_migration_updates_aircraft_profiles` |

---

## 22. Ajouts 0.12.0 — instrumentation par étage & banc d'essai (#18)

| ID | Exigence | Vérification |
|---|---|---|
| FR-88 | `metrics.StageStats` : ring de 240 mesures (ms), percentiles p50/p95/p99, ignore les valeurs invalides | `tests/test_metrics.py` |
| FR-89 | L'Engine alimente 5 étages — attente image (`t0 − frame.ts`), inférence, pipeline, âge à l'écriture, gigue de cadence — exposés dans `snapshot()["stages"]` | revue `app.py` |
| FR-90 | Le Diagnostic affiche `Latences ms p50/p95/p99 — …` ; le journal consigne `latences — …` toutes les 60 s | revue `ui/main_window.py`, `app.py` |
| FR-91 | `scripts/bench_pipeline.py` : bruit repos, échelon t50/t90, sinus 1 Hz (amplitude/corrélation/retard), rampe 300°/s, glitch 45° ; options `--smoothing`, `--json` | exécution (tableau dans RELEASE_NOTES) |

---

## 23. Ajouts 0.13.0 — inférence : delegate GPU + banc `--bench-infer` (#19)

Revue empirique préalable (cadre 640×360, image de test MediaPipe, CPU 2 vCPU) : ROI crop 16,4 ms
vs plein 15,5 ms (aucun gain) et translation 6DoF cassée (t_z −78 → −25 cm) ; entrée 480×270
sans effet (15,4 ms) → ROI crop abandonné, piste GPU retenue.

| ID | Exigence | Vérification |
|---|---|---|
| FR-92 | `HeadLandmarker(prefer_gpu=…)` tente le delegate GPU, repli CPU à la création ET en vol ; `backend` ∈ {"cpu","gpu"} ; `detect()` ne lève jamais en mode GPU | `tests/test_infer.py` |
| FR-93 | Réglage `Settings.infer_gpu` (défaut False) ; CLI `--gpu` (session only) | `test_infer_gpu_default_is_off`, revue CLI |
| FR-94 | Diagnostic : `inférence [cpu|gpu] p50/p95/p99` ; statut `infer_backend` | revue UI/app |
| FR-95 | `python -m pilotdeck --bench-infer [N] [--gpu]` : p50/p95/p99, moyenne, visage détecté, débit, âge image au départ ; sortie propre si caméra absente | exécution manuelle sur Windows |

---

## 24. Ajouts 0.14.0 — effets physiques (#5)

| ID | Exigence | Vérification |
|---|---|---|
| FR-96 | SimConnect lit `ACCELERATION BODY X/Y/Z` (FLOAT64, G, PERIOD_SIM_FRAME) et `STALL WARNING` (INT32) ; `parse_accel`/`parse_stall` ; état `accel`/`stall` ; jamais bloquant si refusé | `tests/test_simconnect.py` |
| FR-97 | `PhysicsEffects.update(accel, stall, dt, gain)` : G latéral → x opposé + roulis ; longitudinal → z + tangage ; vertical → y ; turbulence = composante rapide (a − LP 1,5 Hz, LP 8 Hz) ; buffet 13 Hz + 7 Hz ; sorties bornées ±30 mm / ±3° | `tests/test_physics.py` |
| FR-98 | Gain global `Settings.physics_gain` (0 = off, 1 = nominal), interrupteur « Effets physiques (G, vibrations) » dans Réglages avancés | script UI offscreen (gain 0→1) |
| FR-99 | Offsets ajoutés à la pose finale dans l'Engine (avant slot/écriture 120 Hz) ; sans données SimConnect les offsets décroissent vers zéro | revue `app.py` ; `test_without_accel_decays` |

---

## 25. Ajouts 0.15.0 — roulement piste & toucher (#6)

| ID | Exigence | Vérification |
|---|---|---|
| FR-100 | SimConnect lit `GROUND VELOCITY`, `VERTICAL SPEED` (FLOAT64), `SIM ON GROUND`, `SURFACE TYPE` (INT32) — ordre sans padding, `parse_ground` | `tests/test_simconnect.py` |
| FR-101 | `GroundEffects` : bruit de roulement (~35 Hz) ∝ vitesse^1,3 × rugosité ; table `SURFACE_ROUGHNESS` (béton 0,25 … gravier 0,90, glace 0,10, eau 0, défaut 0,35) ; silence à l'arrêt et en vol | `tests/test_ground.py` |
| FR-102 | Toucher : transition air → sol ⇒ impulsion amortie 6 Hz / 0,25 s ∝ |VS|/300 (bornée 1,5) ; retombe à zéro après ~1 s | `test_touchdown_impulse_then_decays` |
| FR-103 | `Settings.ground_gain` (0 = off) + interrupteur « Roulement piste & toucher » ; offsets ajoutés à la pose finale | script UI offscreen ; revue `app.py` |

---

## 26. Ajouts 0.16.0 — gyroscope USB optionnel (#17)

| ID | Exigence | Vérification |
|---|---|---|
| FR-104 | `parse_gyro_line` : `G <yaw> <pitch> <roll>` en °/s ; lignes invalides / NaN / \|v\|>4000 → None | `tests/test_gyro.py` |
| FR-105 | `GyroBuffer.delta_since(t0,t1)` : intégration trapèzes, débit constant exact, échantillons > 0,5 s ignorés, None si données insuffisantes | `tests/test_gyro.py` |
| FR-106 | Writer 120 Hz : delta gyro (yaw/pitch/roll) depuis `ts` caméra quand disponible ; sinon extrapolation linéaire inchangée ; translation toujours extrapolée bornée | revue `app._writer_loop` |
| FR-107 | `Settings.gyro_enabled/gyro_port/gyro_baud` ; `GyroReader` pyserial ; statut `gyro` (`enabled/count/age_ms/error`) ; firmware de référence `scripts/gyro_firmware_arduino.ino` | revue ; `pyserial>=3.5` dans requirements |

---

## 27. Correctif 0.17.0 — détection caméra au lancement

| ID | Exigence | Vérification |
|---|---|---|
| FR-108 | 720p@90 non sondé sauf si `camera_fps >= 90` ; ordre par défaut : demandé → 720p@60 → 640×480@60 → 720p@30 → 640×480@30 | `test_configs_do_not_probe_90_unless_requested` |
| FR-109 | `_open()` : une seule ouverture `VideoCapture` par backend, formats appliqués sur le même handle ; notes avec durées (ouverture + chaque essai en ms) | revue `camera.py` ; `camera.log` |
| FR-110 | `_measure_fps` : rejet anticipé à 8 images si débit < 72 % de la cible (test 30 ips vs cible 90 → < 0,65 s) | `test_measure_fps_rejects_early_slow_format` |
| FR-111 | `wait_ready(6.0)` et journal « négociation encore en cours » si non prête (pas d'erreur affichée à tort) | revue `app.start` |

---

## 28. Correctif 0.18.0 — négociation caméra en un appel, chauffe tolérante, format mémorisé

| ID | Exigence | Vérification |
|---|---|---|
| FR-112 | `_open_capture()` : `cv2.VideoCapture(index, api, [FOURCC MJPG, W, H, FPS])` ; `_apply()` sauté si le format obtenu correspond ; note « (format au constructeur) » | revue `camera.py` ; `camera.log` |
| FR-113 | `_measure_fps` : chauffe jusqu'à 1,2 s pour 2 images, tolère 8 grab() False consécutifs en mesure (ne renvoie plus 0 au premier échec) | `test_measure_fps_tolerates_transient_failed_grabs` |
| FR-114 | Cache `camera_choice.json` (backend, width, height, fps) : écrit au succès, réessayé en premier (backend trié d'abord) | `test_choice_cache_roundtrip` ; revue `_open` |
| FR-115 | La boucle de réessai (1 s) reste le filet de sécurité quand `_open()` échoue | revue `camera.run` |

---

## 29. Ajouts 0.19.0 — anti-tremble au repos, amplitude, journal auto-pause

| ID | Exigence | Vérification |
|---|---|---|
| FR-116 | `StillHold` (sur pose relative avant mapping) : vitesse EMA < 4 °/s pendant 0,12 s → rotations gelées exactement ; rupture > 0,5° d'écart ; mouvement franc suivi sans latence ; translations jamais gelées | `tests/test_hold.py` |
| FR-117 | `Settings.still_hold` (défaut True), interrupteur « Verrouillage au repos » ; bencher σ repos = 0,000° | script UI offscreen ; `bench_pipeline.py` |
| FR-118 | `Settings.amplitude` (1,0) × tous les gains (`MapParams.from_settings`) ; curseur « Amplitude (×) » 0,5–3,0 | revue mapping ; script UI offscreen (1,6 → 4,16/3,33) |
| FR-119 | Vitesse writer = 0 quand verrouillé ; hold reset à recenter / neutre / perte / reprise / pause | revue `pipeline.py` |
| FR-120 | Journal auto-pause : « auto-pause : suivi suspendu (hors cockpit ou sim en pause) » / « suivi repris (retour cockpit) » | revue `app._update_auto_pause` ; `pilotdeck.log` |

---

## 30. Correctif 0.20.0 — plage réelle des courbes par axe

| ID | Exigence | Vérification |
|---|---|---|
| FR-121 | Courbe par axe normalisée sur une plage **tête** : `curve_yaw_span=50°`, `curve_pitch_span=35°`, `curve_roll_span=30°`, `curve_trans_span=80 mm` (au lieu de ±limit 160/85/45/250) | `test_map_pose_uses_per_axis_curve` |
| FR-122 | Au-delà de la plage : continuité linéaire pente 1 (pas de plafond à span) ; symétrique | `test_curve_span_domain_and_linear_continuity` |
| FR-123 | Libellé de l'éditeur de courbes mis à jour (« Plage : 0–50° de lacet … au-delà, réponse linéaire ») | revue `CurveEditorDialog` |

---

## 31. Ajouts 0.21.0 — courbes par axe à 5 points

| ID | Exigence | Vérification |
|---|---|---|
| FR-124 | `CurveCanvas` : 5 points réglables en y (x = 1/6 … 5/6) ; grille + étiquettes 0/17/33/50/67/83/100 ; glisser émet 5 valeurs | capture hors écran + inspection |
| FR-125 | `normalize_curve` accepte 3 (legacy, grille 25/50/75 %, évaluation strictement inchangée) ou 5 points (grille `CURVE_X5`) ; 4 refusé ; `IDENTITY5` = identité | `tests/test_curves.py` |
| FR-126 | Éditeur : courbe 3 points rééchantillonnée sur la grille 5 points à l'affichage ; identité à ±0,01 retire l'axe ; « Réinitialiser cet axe » remet `IDENTITY5` | script UI hors écran |

---

## 32. Correctif 0.22.0 — gel au repos désactivé par défaut, variante douce optionnelle

| ID | Exigence | Vérification |
|---|---|---|
| FR-127 | `Settings.still_hold = False` par défaut ; pipeline = One-Euro seul quand désactivé (bench = chiffres 0.17 : σ 0,044/0,036/0,030/0,024°, t90 83/117/167/267 ms) | `bench_pipeline.py` ; `test_default_is_disabled` |
| FR-128 | Migration `schema` 2 : `still_hold: true` en schema < 2 → `false` une fois ; `still_hold: true` en schema 2 conservé | `test_still_hold_disabled_by_migration_then_respected` |
| FR-129 | `StillHold` doux (opt-in) : en veille suivi τ 0,30 s (bruit amorti σ 0,089 → 0,035° à 15°, pas de gel strict), convergence continue, reprise > 4 °/s = suivi exact immédiat (aucun saut), translations intactes | `tests/test_hold.py` |
| FR-130 | Libellé « Lissage renforcé au repos (doux) » (défaut OFF), journal `lissage renforcé au repos : activé (doux)/désactivé` | revue `AdvancedDialog` / `_on_still_hold` |

---

## 33. Correctif 0.23.0 — revue 0.17 → 0.22

| ID | Exigence | Vérification |
|---|---|---|
| FR-131 | `_open_capture` ne vérifie pas la résolution en sortie de constructeur (drivers DSHOW ne la rapportent qu'après la 1re image → évite une double ouverture) | `test_open_uses_constructor_format_single_open` |
| FR-132 | Repli d'ouverture : driver ignorant le FPS du constructeur → candidat suivant réglé par `set()` sur le **même handle** ; params refusés → ouverture simple + `_apply` | 2 tests dans `tests/test_camera.py` |
| FR-133 | Sortie de veille douce : offset = out − pose mémorisé, extincteur τ 0,06 s, `out = pose + offset` ; pas de marche > ~1,2° | `test_resume_is_smooth_and_immediate` |
| FR-134 | `ruff` F821/F811/E9 sans erreur sur `pilotdeck/` et `tests/` | exécution locale |

---

## 34. Correctif 0.24.0 — veille douce : hystérésis anti-battement

| ID | Exigence | Vérification |
|---|---|---|
| FR-135 | Entrée en veille : vitesse EMA (α 0,20) < **8 °/s** pendant **0,15 s** cumulés (compteur à fuite ±dt) ; sortie : vitesse > **18 °/s** | `tests/test_hold.py` |
| FR-136 | Aucun battement avec bruit de repos ±0,12° : veille atteinte puis 0 sortie sur 300 trames ; p2p sortie < 0,10° pour 0,24° en entrée | `test_hysteresis_no_flapping_with_moderate_noise` |
| FR-137 | Pipeline réel à 15° de lacet : veille 100 % du temps pour σ_in 0,15–0,8° ; σ out ÷3 (0,089→0,030 ; 0,182→0,062 ; 0,314→0,105 ; 0,527→0,174°) | script de mesure (notes de version) |

---

## 35. Audit 0.25.0 — « 100 % fluide » : budget et réglages fins

| ID | Exigence | Vérification |
|---|---|---|
| FR-138 | `Engine.start` : `sys.setswitchinterval(0.001)` et GC (`collect`, `freeze`, seuils 20000/50/50) sous try/except | revue `app.py` ; log démarrage inchangé |
| FR-139 | Aperçu caméra sauté si `visibleRegion().isEmpty()` (fenêtre entièrement recouverte) | revue `_tick` ; test hors écran inchangé (126) |
| FR-140 | `CAP_PROP_BUFFERSIZE=1` dans les params de `VideoCapture(index, api, [...])` | `test_open_uses_constructor_format_single_open` (params non None) |
| FR-141 | Alerte journal si `fps_proc < 50` au résumé minute (inférence facteur limitant) | revue `_run` |
| FR-142 | Budget de latence documenté (`docs/FLUIDITY-REVIEW.md` audit n°3) : ~50 ms typique, étages bornés | revue doc |

---

## 36. Revue finale 0.25.1 — garde d'aperçu + artefacts

| ID | Exigence | Vérification |
|---|---|---|
| FR-143 | Garde d'aperçu : `covered = (not isActiveWindow()) and visibleRegion().isEmpty()` — fenêtre active jamais sautée | revue `_tick` ; rendu hors écran OK |
| FR-144 | Artefact exe téléchargé + `sha256sum -c SHA256SUMS.txt` = OK ; portable : `__version__` du zip = version du tag | vérification locale (voir RELEASE_NOTES) |

---

## 37. Ajouts 0.26.0 — tests des boucles temps réel sans matériel

| ID | Exigence | Vérification |
|---|---|---|
| FR-145 | `_writer_loop` avec flux vivant (slot ~60 Hz, 120 Hz cible) : 80–160 écritures/s, période médiane 6–11 ms, aucun trou > 100 ms, âges mesurés > 50, pose suivant le flux, pause → pose neutre | `test_writer_loop_paces_120hz_with_live_feed` |
| FR-146 | `_run` avec caméra + landmarker factices : `state == tracking`, `has_face`, `fps_proc > 10`, `inference_ms > 0`, `_st_infer.count ≥ 5`, slot horodaté, pose bornée | `test_run_loop_end_to_end_with_fake_camera` |

---

## 38. Ajouts 0.27.0 — gel de précision (viser/cliquer un bouton)

| ID | Exigence | Vérification |
|---|---|---|
| FR-147 | Dans la veille douce : pose d'entrée dans une boule de **0,6° tête** pendant **0,30 s** → sortie **gelée exactement** (constante) | `test_freeze_after_fixation_and_break_on_move` ; `test_rest_noise_is_damped_then_frozen` |
| FR-148 | Dégel : écart > **1,0° tête** ou vitesse > 18 °/s ; reprise par offset doux τ 0,06 s (pas de saut) | `test_freeze_after_fixation_and_break_on_move` |
| FR-149 | Aucun gel pendant un mouvement continu : geste rapide → jamais gelé ; panoramique lent 3 °/s jamais gelé en 400 trames | `test_no_freeze_during_continuous_motion` ; simulation |
| FR-150 | Arrêt → gel en ≤ 0,6 s après 200 °/s (mesuré 0,40–0,52 s pour 30–400 °/s) ; tooltip mis à jour | `test_freeze_within_half_second_after_stop` |

---

## 39. Ajouts 0.28.0 — gel au repos propre (plus de freeze en mouvement lent)

| ID | Exigence | Vérification |
|---|---|---|
| FR-151 | Veille douce supprimée : option active **en mouvement** → sortie = pose d'entrée exacte (aucun retard ni douceur ajoutée) ; 1,5 °/s et 2 °/s jamais gelés | `test_slow_pan_never_freezes_and_has_no_extra_latency`, `test_slower_pan_still_never_freezes` |
| FR-152 | Gel : pose dans **0,35° tête** pendant **0,30 s** (⇒ < ~1,2 °/s) → sortie exactement constante ; gel ≤ 0,5 s au repos bruité, ≤ 0,65 s après arrêt depuis 200 °/s | `test_rest_noise_freezes`, `test_freeze_after_stop_then_break_smooth` |
| FR-153 | Dégel à **0,6°** d'écart du point gelé : reprise par offset τ 0,06 s (pas de saut) ; écart 0,4° reste gelé ; regel après 0,30 s d'immobilité au nouvel endroit | `test_freeze_after_stop_then_break_smooth` |
| FR-154 | Libellé « Gel au repos (viser/cliquer) » (défaut OFF), tooltip renouvelé, journal `gel au repos : activé/désactivé` ; panoramique 2 °/s via pipeline → 0 trame gelée | revue `AdvancedDialog` ; simulation pipeline |

---

## 40. Ajouts 0.28.1 — revue d'artefacts + tooltip

| ID | Exigence | Vérification |
|---|---|---|
| FR-155 | Release v0.28.0 complète : exe et portable téléchargés depuis la release → `sha256sum -c` OK ; zip portable contient `__version__ = "0.28.0"` ; selftest 19/19 ; CI/Release success | vérification locale (gh release download) |
| FR-156 | Tooltip de l'option sans markdown `**` (infobulle Qt) ; `hold.reset()` aux 4 transitions ; `hold.locked` = gel seul | revue `main_window.py` / `pipeline.py` |
