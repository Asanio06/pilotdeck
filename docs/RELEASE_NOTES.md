# PilotDeck v0.4.0 — auto-pause SimConnect, exécutable Windows officiel

## Télécharger

- **`PilotDeck-v0.4.0-windows-x64.zip`** — exécutable PyInstaller (Windows x64), produit et
  auto-testé par la CI GitHub : dézipper, lancer `PilotDeck.exe`.
- `PilotDeck-v0.4.0-windows-x64-portable.zip` — variante « Python embarqué » (plan B),
  dézipper et double-cliquer `PilotDeck.bat`.
- `SHA256SUMS.txt`, `selftest.json` — vérification / résultat de l'auto-test du binaire gelé.

## Nouveautés

### Auto-pause via SimConnect (optionnel)
- PilotDeck lit dans MSFS : `CAMERA STATE` (sait si la vue est **cockpit**), l'évènement
  **Pause**, et le **TITRE** de l'avion.
- Dès que la vue quitte le cockpit (menus, carte du monde, vue extérieure, drone, hangar…)
  ou que le sim est en pause, **le suivi est suspendu automatiquement** (la vue ne part plus
  en vrille) ; il reprend tout seul au retour dans le cockpit (recalage neutre automatique).
- Anti-rebond 0,4 s pour absorber les transitions de chargement.
- Nouveau chip d'en-tête : `Sim : cockpit` / `Sim : hors cockpit` / `Sim : hors ligne`
  (survol = titre de l'avion).
- Nouveau réglage « Pause auto hors cockpit » dans la carte Avancé.
- **100 % optionnel** : sans `SimConnect.dll`, rien ne change (chip « hors ligne »).
  Pour l'activer : installer le SDK MSFS 2024 (par défaut `C:\MSFS 2024 SDK`) ou déposer
  `SimConnect.dll` à côté de PilotDeck / dans `%LOCALAPPDATA%\PilotDeck\`.
  PilotDeck cherche aussi dans `%MSFS_SDK%`, les dossiers Steam courants, et accepte un
  chemin explicite (`simconnect_dll` dans `settings.json`).

### Windows exe — enfin débloqué
- La CI GitHub a tourné : les 2 bugs qui faisaient échouer le job Windows sont corrigés :
  - l'auto-test du binaire gelé plantait sur un caractère `≈` non encodable en cp1252
    (stdio forcé en UTF-8 + messages ASCII) ;
  - le test « lecture NPClient64 » attendait `rc == 1` alors que `NP_GetData` renvoie
    `NPCLIENT_STATUS_OK == 0` (sémantique opentrack) — corrigé.
- Test Linux CI : dépendances système MediaPipe (`libegl1`, `libgl1`…) installées + `pythonpath`.
- **19/19 contrôles de l'auto-test passent sur Windows** (modèle, pose, pipeline, shared
  memory, pont NPClient, hook registre).

## Rappel
- `F9` recentrer, `F10` pause/reprise (rebindables), lancez PilotDeck avant MSFS.
- Un seul logiciel de tracking à la fois.

## Limites connues
- Profils par avion (le titre est lu mais pas encore utilisé pour des réglages par avion).
- Boutons joystick (HID) et courbes par axe : roadmap.
