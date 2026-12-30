# PilotDeck v0.3.0 — moins de latence, inversion réparée, look distinctif

Suite au premier test Windows (Logitech Brio 4K + MSFS 2024) : l'app se lançait, mais les
« inverser » ne faisaient rien, la vue avait de la latence, et l'interface ressemblait
trop aux autres trackers. Corrigé.

## Télécharger

- **`PilotDeck-v0.3.0-windows-x64-portable.zip`** — Python embarqué, rien à installer :
  dézipper, double-cliquer **`PilotDeck.bat`**.
  Diagnostic : `PilotDeck-tools.bat --self-test`.
- `SHA256SUMS.txt`, `selftest-linux.json` — vérification.

## Ce qui change

### Inversion par axe — réparée
Les interrupteurs du mode Avancé ne changeaient jamais les réglages (connexion de signal
Qt cassée silencieusement). Maintenant : « Inverser Yaw / Pitch / Roll / X / Y / Z »
s'applique immédiatement (et le clic sur le libellé marche aussi).

### Latence & fluidité
- **Sortie 120 Hz** indépendante de la caméra : la pose est extrapolée (vitesse estimée,
  plafonnée à 75 ms) et écrite dans `FT_SharedMem` à cadence fixe. Plus de saccades à 30/60 ips,
  et une partie du retard d'inférence est compensée.
- **Horodatage capture** (et non fin d'inférence) dans le pipeline → vitesses justes, extrapolation
  qui couvre l'inférence.
- **One-Euro retuné** : moins de retard par défaut (Fluidité 40 % par défaut ; 0 % = très réactif,
  100 % = très lisse).
- **Caméra** : requête MJPG 1280×720@60, mesure réelle des ips, essais 640×480@60 / 720p@30 si
  besoin, image réduite à 640 px avant MediaPipe (inférence plus rapide).

### Interface — nouveau thème « papier & encre »
Thème clair (papier chaud, cartes blanches, encre, accent orange signal) — à l'opposé des
tableaux de bord sombres néon des autres trackers. Contraste retravaillé, cadran avec légende
d'axes (YAW ←→ · PITCH ↑↓) et anneau de zone morte, ligne « Écart au neutre ».

### Raccourcis rebindables
Carte **Raccourcis** : cliquez sur la touche (F9 / F10) pour la changer — F1–F12, Inser, Suppr,
Début, Fin, Page↑↓, Pause. Actifs même dans MSFS (raccourcis globaux), échange automatique en
cas de doublon, persistés dans les réglages.

## Rappel d'installation MSFS
1. Lancer **PilotDeck** avant MSFS.
2. Dans MSFS : `Settings → Controls` → chercher **Head Tracking** → binder
   `EYE/HEAD TRACKING TOGGLE` (+ bascule TrackIR du menu caméra active).
3. `F9` recentrer, `F10` pause/reprise (par défaut).

## Limites connues
- Auto-pause via SimConnect (menus / vues externes) et profils par avion : pas encore dans cette
  version (roadmap 0.3.0/0.4.0, issues ouvertes).
- Exécutable non signé (le zip portable contient le lanceur `.bat`).
- Un seul logiciel de tracking à la fois (fermer opentrack / MSFS-HeadTrack / TrackIR).

## Vérifications
- 33 tests unitaires/pipeline (Linux), auto-test `--self-test` 15/15.
- Rendu de l'interface hors écran relu et ajusté (contrastes calculés, zéro texte tronqué).
