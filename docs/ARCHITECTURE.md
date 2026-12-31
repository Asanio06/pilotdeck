# Architecture — PilotDeck 0.2.0

## Vue d'ensemble

```
┌────────────────────────────── Process PilotDeck (Python) ──────────────────────────────┐
│                                                                                         │
│  [CameraStream]  dernière image, horodatée       (thread caméra)                        │
│        │                                                                                │
│        ▼                                                                                │
│  [HeadLandmarker]  MediaPipe Face Landmarker (VIDEO) → matrice 4×4 → Pose (deg / mm)   │
│        │                                                                                │
│        ▼                                                                                │
│  [Pipeline]  FSM Tracking → One-Euro 6 axes → neutre → mapping (deadzone, gain, tanh)   │
│        │                       ▲                         │                              │
│        │                 [Settings]                [blend reprise]                      │
│        ▼                                                                                │
│  [FreeTrackWriter]  FT_SharedMem (108 octets)  ◄──── écrit à chaque image              │
│        │                                                                                │
│  [HookManager]  HKCU\Software\NaturalPoint\NATURALPOINT\NPClient Location\Path          │
│                                                                                         │
│  [Engine thread]  boucle capture→détection→pipeline→écriture + snapshot d'état           │
│  [Hotkeys thread] RegisterHotKey F9/F10 → Engine.request_recenter()/toggle_pause()      │
│  [UI thread]      PySide6 (fenêtre, cadran, sliders, wizard) lit le snapshot à 25 Hz    │
└─────────────────────────────────────────────────────────────────────────────────────────┘
                                                    │
            MSFS 2024/2020 charge NPClient64.dll depuis le Path du registre
            et lit la pose dans FT_SharedMem (protocole FreeTrack, 60 Hz)
```

## Modules

| Module | Rôle | Testable hors Windows |
|---|---|---|
| `pilotdeck/core/pose.py` | Type `Pose` (convention FreeTrack : yaw+ gauche, pitch+ haut, roll+ gauche, x/y/z mm) | oui |
| `pilotdeck/core/filters.py` | `OneEuroFilter`, `PoseSmoother`, paramètres depuis le slider « Fluidité » | oui |
| `pilotdeck/core/mapping.py` | `MapParams`, deadzone soustractive, `soft_limit` (tanh), inversion, gains | oui |
| `pilotdeck/core/state.py` | `TrackingFSM` : TRACKING → UNCERTAIN (0,3 s) → LOST | oui |
| `pilotdeck/pipeline.py` | Orchestration : auto-neutre (8 images), neutralisation, blend de reprise (τ=0,3 s), pause/reprise | oui |
| `pilotdeck/pose/landmarker.py` | MediaPipe Face Landmarker → `matrix_to_pose()` | Linux (image fixe) |
| `pilotdeck/camera.py` | Capture OpenCV (DSHOW/MSMF), dernière image seulement, résolution/fps | non (matériel) |
| `pilotdeck/output/freetrack.py` | Structure `FTHeap` (108 o) + `FreeTrackWriter` (CreateFileMapping/MapViewOfFile) | Linux : layout ; Windows : écriture |
| `pilotdeck/output/hook.py` | Sauvegarde/écriture/restauration de la clé NPClient + copie des DLL dans `%LOCALAPPDATA%\PilotDeck\bridge` | non (registre) |
| `pilotdeck/hotkeys.py` | `RegisterHotKey` (F9 recentrer, F10 pause) | non |
| `pilotdeck/app.py` | `Engine` : threads, commandes, snapshot | non |
| `pilotdeck/selftest.py` | Auto-test sans interface (modèle, pipeline, écriture FT, lecture via NPClient64, hook) | oui (Windows: complet) |
| `pilotdeck/ui/*` | PySide6 : `MainWindow`, `SetupWizard`, `DiagnosticsDialog`, widgets dessinés | offscreen |

## Décisions structurantes

### 1. Sortie MSFS = pont TrackIR/NPClient (pas SimConnect)
`SimConnect_CameraSetRelative6DOF` est **obsolète et non maintenu** en MSFS 2024
(caméra figée, plus de pan/zoom ; réponse Asobo sur devsupport). La **Camera API**
2024 (bêta) pilote une caméra add-on séparée, pas la caméra cockpit.
Le seul canal fiable pour injecter une pose cockpit reste le protocole
**TrackIR (NPClient) / FreeTrack**, exactement ce que fait opentrack.

PilotDeck n'embarque pas opentrack : il réutilise uniquement ses deux DLL
`NPClient64.dll` / `NPClient.dll` (licence ISC, 20 Ko), qui lisent la mémoire
partagée `FT_SharedMem` que PilotDeck écrit. C'est le même chemin que
MotionDeck / MSFS-HeadTrack / Lookout.

### 2. Le hook registre est une ressource possédée
`HKCU\Software\NaturalPoint\NATURALPOINT\NPClient Location\Path` pointe vers
`%LOCALAPPDATA%\PilotDeck\bridge\` (les DLL y sont copiées au démarrage).

- `install()` : lit la valeur en cours ; si elle n'est pas la nôtre, la mémorise
  dans `settings.json` (`hook_previous`, `hook_previous_existed`) puis écrit notre chemin.
- `restore()` (sortie propre) : réécrit la valeur précédente ou supprime `Path`.
- crash : la clé reste sur notre dossier ; au prochain lancement `install()` voit
  qu'elle est déjà à nous et ne réécrase pas la sauvegarde → la restauration reste correcte.

### 3. Layout mémoire FreeTrack (`FT_SharedMem`, 108 octets)

| offset | champ |
|---|---|
| 0 | `DataID` (int32, incrémenté à chaque écriture) |
| 4 / 8 | `CamWidth` / `CamHeight` |
| 12 / 16 / 20 | `Yaw` / `Pitch` / `Roll` (float32, **radians**) |
| 24 / 28 / 32 | `X` / `Y` / `Z` (float32, **mm**) |
| 36 → 56 | `RawYaw…RawZ` |
| 60 → 88 | `X1…Y4` (inutilisé) |
| 92 / 96 / 104 | `GameId` / `table[8]` / `GameId2` |

`NPClient64.dll` multiplie les radians par `16383/π` et les mm par `16383/500`
avant de les rendre à MSFS. `Pose` (degrés) → `pose_to_freetrack()` clamps
(±165° lacet, ±85° tangage, ±45° roulis, ±490 mm) puis radians.

### 4. Conventions de signes
MediaPipe fournit une matrice « modèle de visage canonique → caméra » dans un repère
x droite, y **haut**, z vers le spectateur (la matrice est en cm) :

- `yaw = asin(R[0,2])` — le nez pointe vers +X (droite de l'image = gauche du pilote) → **positif = tête tournée à gauche** ✔ FreeTrack
- `pitch = asin(R[1,2])` — nez vers +Y → **positif = tête levée** ✔ FreeTrack
- `roll = -atan2(R[1,0], R[1,1])` — rotation anti-horaire vue caméra = tête penchée à droite → on négative pour avoir **positif = penché à gauche** ✔ FreeTrack
- `x = tx·10`, `y = ty·10`, `z = -tz·10` (mm ; z positif = vers l'écran)

Chaque axe est inversible dans l'UI (mode Avancé) pour rattraper toute différence de convention.

### 5. Fluidité
- **Dernière image seulement** : la caméra publie un `Frame` (image + `time.perf_counter()`,
  horloge QPC ~100 ns — jamais `time.monotonic()`, quantifié à 15,6 ms en Python 3.12/Windows) ;
  l'engine ne traite jamais une image en retard (pas de file).
- **One-Euro par axe** (rotations et translations séparées, `d_cutoff` 1 Hz) :
  `min_cutoff` de 3,0 Hz (Fluidité 0) à 0,55 Hz (Fluidité 100), `beta` de 0,10 à 0,015
  Hz/(°/s) ; à 40 % → 1,52 Hz / 0,047. Coupure **plafonnée par axe** (`max_cutoff` :
  14/14/10 Hz rotations, 8/8/6 Hz translations) pour ne jamais laisser passer le bruit.
- **Porte d'outliers** : un saut > max(12°, 400°/s·dt + 8°) est ignoré (pose tenue) ;
  3 rejets consécutifs → resynchronisation ; reset à la perte/pause/reprise.
- **Mapping** : deadzone soustractive (défaut 0,4°) → expo → courbes → gain →
  `limit·tanh(gain·v/limit)`.
- **Sortie 120 Hz** : échéance absolue + attente hybride (wait + micro-attente 1,2 ms, MMCSS
  « Pro Audio ») ; extrapolation **bornée à 1 trame (16,7 ms)**, âge max 50 ms, désactivée
  sous 15°/s ; vitesse EMA 0,85/0,15 bornée ±500°/s.
- **Pertes de visage** : gel de la dernière pose (aucun saut), reprise avec un offset
  qui décroît exponentiellement en ~0,3 s.
- **Pause** : la sortie est mise à zéro (MSFS retire le tracking → vue recentrée) ;
  à la reprise, un nouveau neutre est capturé sur les 8 premières images stables (pas de saut).
- **Auto-neutre** : au démarrage, moyenne des 8 premières poses filtrées → point zéro.

### 6. Threads
| Thread | Rôle | Cadence |
|---|---|---|
| caméra | `cv2.VideoCapture.read()` → dernière image | 60 Hz |
| engine | détection + pipeline + écriture FT + snapshot | ~60 Hz |
| hotkeys | `GetMessageW` + `WM_HOTKEY` | événements |
| UI | `QTimer` 40 ms lit le snapshot | 25 Hz |

Le snapshot est un dict remplacé sous verrou court ; l'UI ne bloque jamais l'engine.

### 7. Assistant de premier lancement
3 pages : caméra (index + aperçu) → éclairage (luminance moyenne sur image réduite,
seuils 62 / 215) → position de vol (pose neutre capturée). `wizard_done` persiste dans
`settings.json`.

## Ce qui n'est pas dans cette version

- Auto-pause via `CAMERA_STATE` SimConnect (menus, hors cockpit).
- Profils par avion.
- Module physique (G, turbulence, roulement piste).
- Téléphone comme capteur, eye tracking.
- Installeur signé, auto-update.

## Références

- opentrack — `proto-ft`, `contrib/npclient/npclient.c`, `freetrackclient/fttypes.h` (ISC)
- MediaPipe Face Landmarker (Apache-2.0)
- SimConnect_CameraSetRelative6DOF obsolète : devsupport.flightsimulator.com/t/14057
- Camera API 2024 (bêta, caméra add-on) : docs.flightsimulator.com/msfs2024/.../camera-api/


## 8. Boucle de sortie 120 Hz et extrapolation (0.3.0, bornée depuis 0.11.0)

```
_run (traitement)                         _writer_loop (sortie)
  frame (capture t=ts) ──► MediaPipe          toutes les 8,33 ms :
       │                                          lire slot (pose, vel, ts, paused)
       ▼                                          age = now - ts
  pipeline.process(pose, ts)  ──► slot           pose' = extrapolate(pose, vel, age, 16,7 ms)
   (One-Euro, mapping, vitesse)                  writer.write(pose')   // FT_SharedMem
```

- Le pipeline est horodaté au **temps de capture** de l'image (`frame.ts`, `perf_counter`) :
  la pose produite décrit la tête à cet instant, même si l'inférence a pris 5–20 ms.
- La vitesse est estimée sur la pose mappée (EMA 0,85/0,15 ≈ 1,5 Hz, bornes ±500°/s et
  ±1500 mm/s) et stockée dans le slot avec la pose.
- Le thread de sortie lit le slot à 120 Hz et ajoute `vel × min(age, 16,7 ms)` (une trame
  caméra ; âge max 50 ms, rien sous 15°/s). Au-delà, la pose est figée. Un seul écrivain.
- En pause : le thread écrit la pose nulle (MSFS retire le tracking → vue recentrée).
- Résultat : la latence résiduelle d'une trame est compensée sans sur-élan ni saut de
  ré-ancrage (l'extrapolation est nulle au repos car la vitesse estimée ≈ 0).

## 9. Raccourcis rebindables (0.3.0)

- `HotkeyManager` possède le `HotkeyListener` courant : `update(bindings)` arrête le thread
  (`PostThreadMessage(WM_QUIT)` + join), ré-enregistre les `RegisterHotKey` et redémarre.
- `KeyCaptureDialog` capture une touche (mapping Qt → noms `VK_CODES`) ; Échap annule.
- En cas de doublon, les deux actions échangent leurs touches ; `settings.json` persiste.
- Limite : les boutons joystick (HID) restent en roadmap (issue dédiée).

## 10. Thème (0.3.0)

`ui/theme.py` : palette papier/encre/orange + QSS (Template). Contrastes calculés :
encre sur carte 15,4:1 ; textes secondaires 4,8:1 ; accent texte #B9420A 5,5:1 ; blanc sur
bouton primaire #B9420A 5,5:1. Les widgets peints (cadran, logo, toggles) lisent `COLORS`.


## 11. SimConnect & auto-pause (0.4.0)

```
SimConnectClient (thread dédié, ctypes WinDLL)
  SimConnect_Open("PilotDeck", NULL, 0, NULL, -1 /*LOCAL*/)
  AddToDataDefinition 1: CAMERA STATE (INT32, Enum)
  AddToDataDefinition 2: TITLE        (STRING256, NULL)
  SubscribeToSystemEvent 1: "Pause"
  RequestDataOnSimObject REQ 1/2 @ 1 Hz
  boucle: SimConnect_GetNextDispatch → parse_dispatch (struct <III…)
          id 8/9 = données, id 4 = évènement, id 3 = QUIT, id 1 = exception
          rien reçu depuis 8 s → reconnexion ; Open échoue → retry 2,5 s
```

- `Engine._run` appelle `_update_auto_pause(now)` à chaque tour :
  `should_auto_pause(autopause, connected, camera_state, sim_paused)` → anti-rebond 0,4 s →
  `want = manual_paused or auto_applied` → `pipeline.pause()/resume()`.
- `F10` ne bascule que le drapeau **manuel** ; l'auto-pause a son propre libellé
  (« Pause auto (hors cockpit) ») pour que le bouton ne mente pas.
- `parse_dispatch`, `parse_camera_state`, `parse_title`, `should_auto_pause` sont purs et
  testés sur Linux (aucun DLL requis).
- Le client ne fait **aucune écriture** dans le sim (lecture seule).


## 12. Profils par avion, expo, manette (0.5.0)

- `profiles.py` : `snapshot(settings)` → dict des `PROFILE_FIELDS` (sensibilité, fluidité,
  zone morte, gains, expo, 6 inversions). `switch_aircraft(settings, title)` : sauve les
  réglages courants sous `active_aircraft`, applique `profiles[title]` s'il existe.
  `Engine._update_profile(now)` (appelé dans `_update_auto_pause`) déclenche la bascule
  quand le `TITLE` change et ré-autosauve le profil actif toutes les ~1 s. Chaque bascule
  incrémente `profile.stamp` du snapshot → l'UI appelle `_refresh_controls()`.
- `core/mapping.apply_expo` : y = (1−k)x + kx³ sur x normalisé ∈ [-1,1], k = expo (0..0.9),
  appliqué avant le gain et la saturation douce ; neutralité stricte à k=0.
- `joystick.py` : `joyGetPosEx` (winmm) polling ; `ButtonWatcher` (capture UI, QTimer 30 ms) ;
  `JoystickBinder` (thread 30 ms, ré-évalue les bindings à chaque tour, front montant).
- UI : `AdvancedDialog` (inversions, gains, expo, auto-pause) ouvert par le lien du pied ;
  `CameraPreview.set_box()` dessine le cadre du visage (coordonnées normalisées issues des
  landmarks MediaPipe, `HeadLandmarker.last_box`).
