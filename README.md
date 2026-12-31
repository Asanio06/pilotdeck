# PilotDeck

**Head tracking à la webcam pour Microsoft Flight Simulator 2020 / 2024 — gratuit, local, sans TrackIR ni opentrack.**

![Aperçu de PilotDeck](docs/screenshot.png)

PilotDeck transforme une webcam (testé pour Logitech Brio 4K) en tête de pilote :
vous tournez la tête, la vue du cockpit suit. Le logiciel écrit la pose dans le
protocole TrackIR/FreeTrack que MSFS lit nativement, via le pont `NPClient64.dll`
d'opentrack (licence ISC). Tout le traitement d'image reste sur votre PC.

## Ce que ça fait

- **Suivi 6DoF** : lacet, tangage, roulis + translations X/Y/Z, **sortie 120 Hz** extrapolée
  (la pose est prédite de quelques ms pour compenser la latence, sans ajouter de jitter).
- **MediaPipe Face Landmarker** (local, CPU) → pose rigide (insensible aux mouvements de mâchoire).
- **Lissage One-Euro adaptatif** : calme au repos, réactif quand vous tournez la tête.
- **Réglages simples** : Sensibilité, Fluidité, Zone morte — et un mode **Avancé**
  (inversion par axe, gain de translation).
- **Recentrer / Pause** : boutons, raccourcis globaux **rebindables** (F9 / F10 par défaut,
  actifs même dans MSFS) — carte « Raccourcis » : cliquez sur la touche pour la changer.
- **Bridge NPClient propre** : clé registre sauvegardée puis restaurée à la fermeture ;
  rien ne reste après un arrêt normal.
- **Assistant de premier lancement** : caméra → éclairage → position de vol (3 étapes).
- **Thème clair « papier & encre »** : lisible, contrasté, différent des dashboards sombres.
- **Profils par avion** : les réglages sont mémorisés automatiquement pour chaque avion
  (titre SimConnect) et rappelés au changement d'avion.
- **Boutons manette** : Recentrer/Pause liables à un bouton joystick (winmm, sans pilote).
- **Sortie UDP opentrack** (optionnelle) : envoyer la pose à MotionDeck (127.0.0.1:4242,
  format « UDP over network »), en remplacement ou en plus de la sortie TrackIR.
- **Expo** : courbe plus douce autour du centre, en complément de la sensibilité.
- **Courbes par axe** : éditeur graphique 3 points par axe (Yaw/Pitch/Roll/X/Y/Z), mémorisé par avion.
- **Auto-pause hors cockpit (optionnel, SimConnect)** : le suivi se suspend dans les menus /
  carte du monde / vues externes et reprend dans le cockpit — chip « Sim » dans l'en-tête.
- **Garde-fous** : instance unique (pas de double écriture TrackIR), journal d'erreurs
  `error.log`, pont NPClient restauré à la fermeture, réinitialisation des réglages.
- **Diagnostic intégré** : auto-test du modèle, du pipeline et du pont NPClient ; **latences
  par étage** (attente image, inférence, pipeline, âge à l'écriture, gigue de cadence 120 Hz)
  en p50/p95/p99, et résumé dans `pilotdeck.log` toutes les 60 s.
- **Bancs d'essai** : `PilotDeck-tools.exe --bench-infer 120` mesure l'inférence MediaPipe
  réelle (p50/p95, visage détecté, âge image) ; `--gpu` tente le delegate GPU (expérimental,
  repli CPU automatique) ; `scripts/bench_pipeline.py` compare les réglages de lissage.
- **Effets physiques & sol (optionnels, SimConnect)** : inertie G/turbulence/buffet de
  décrochage, roulement piste selon la surface (rugosité) et impulsion au toucher — deux
  interrupteurs dans Réglages avancés, bornés à ±30 mm / ±3°.
- **Gyroscope USB (optionnel)** : prédiction haute fréquence (100–1000 Hz) intégrée entre les
  poses caméra (`gyro_enabled` + `gyro_port` dans `settings.json`, firmware Arduino/MPU-6050
  fourni dans `scripts/`).
- **Zéro cloud** : aucune donnée ne quitte la machine.

## Installation

1. Téléchargez `PilotDeck-vX.Y.Z-windows-x64.zip` dans les **Releases** de ce dépôt.
2. Décompressez où vous voulez (ex. `Documents\PilotDeck`).
3. Lancez **`PilotDeck.exe`**.
   - Windows SmartScreen peut demander « Informations complémentaires → Exécuter quand même »
     (l'exécutable n'est pas signé).
4. Au **premier lancement**, l'assistant s'ouvre : caméra, éclairage, calibration.

> `PilotDeck-tools.exe` est la version console (mêmes fichiers) : `PilotDeck-tools.exe --self-test`
> pour un diagnostic sans interface.

**Plan B** si l'exécutable ne démarre pas : téléchargez les sources (onglet Code → Download ZIP),
double-cliquez **`PilotDeck-Windows.bat`** — il installe Python 3.12 au besoin, crée un
environnement virtuel dans le dossier et lance l'application. `PilotDeck-Windows.bat --self-test`
lance l'auto-test en console.

### Dans MSFS 2024

1. Lancez **PilotDeck d'abord**, puis MSFS.
2. `Settings → Controls` : cherchez **Head Tracking** et bindez `EYE/HEAD TRACKING TOGGLE`
   (le nom varie selon les SU) sur une touche libre.
3. En cockpit, vérifiez que la bascule TrackIR du menu caméra est active.
4. `F9` pour recentrer, `F10` pour mettre en pause.

MSFS ne lit la clé registre qu'au démarrage : si vous installez ou changez de caméra,
**redémarrez le simulateur**.

### Configuration recommandée

| Réglage | Valeur |
|---|---|
| Caméra | 1280×720 @ 60 ips (Brio 4K : MJPG, DirectShow) |
| Éclairage | lampe de face, jamais de fenêtre derrière vous |
| Sensibilité | 2.6× (défaut) |
| Fluidité | 55 % (défaut) |
| Zone morte | 1.5° (défaut) |

## Raccourcis

| Touche | Action |
|---|---|
| `F9` | Recentrer (la position actuelle devient le zéro) |
| `F10` | Pause / reprise (en pause, la vue revient au centre) |

## Dépannage

| Symptôme | Piste |
|---|---|
| Rien ne bouge dans MSFS | Avez-vous lancé PilotDeck **avant** MSFS ? Avez-vous bindé `EYE/HEAD TRACKING TOGGLE` ? La bascule TrackIR du menu caméra est-elle active ? |
| Ça tremble | Ajoutez une lumière de face, montez la **Fluidité**, augmentez la **Zone morte**. |
| Mouvement inversé | Mode **Avancé** → cochez « Inverser lacet » (ou tangage / roulis). |
| La vue part en arrière | Fermez opentrack / MSFS-HeadTrack / Lookout : un seul écrivain à la fois. |
| La caméra n'est pas détectée | Fermez Discord/OBS/Zoom ; choisissez un autre index dans l'assistant. |
| Le globe tourne sur la carte | `F10` (pause) avant d'aller dans les menus. |

Plus de détails : `PilotDeck-tools.exe --self-test` et le bouton **Diagnostic**.

## Développement

```bash
# Linux/macOS : tests + auto-test (les parties Windows sont ignorées)
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
pytest -q
python -m pilotdeck --self-test

# Windows : build de l'exécutable
pyinstaller packaging/PilotDeck.spec --noconfirm
dist\PilotDeck\PilotDeck-tools.exe --self-test
```

- Architecture et décisions : [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)
- Spécification et critères d'acceptation : [`docs/SPEC.md`](docs/SPEC.md)
- Historique : [`CHANGELOG.md`](CHANGELOG.md)
- Licences tierces (opentrack ISC, MediaPipe Apache-2.0) : [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)

## Limites connues

- Windows uniquement pour l'usage réel (le pont NPClient et la mémoire partagée sont Win32).
- Pas d'auto-pause dans les menus ni de profils par avion dans cette version (voir roadmap).
- Pas de signature de code : SmartScreen affichera un avertissement.
- La qualité du suivi dépend de l'éclairage et de la webcam.

## Licence

MIT — voir [`LICENSE`](LICENSE).
