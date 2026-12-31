# PilotDeck v0.5.0 — profils par avion, expo, boutons manette, cadre visage

## Télécharger

- **`PilotDeck-v0.5.0-windows-x64.zip`** — exécutable Windows x64 construit et auto-testé par la CI
  (dézipper, lancer `PilotDeck.exe`).
- `PilotDeck-v0.5.0-windows-x64-portable.zip` — variante Python embarqué (plan B, `PilotDeck.bat`).
- `SHA256SUMS.txt`, `selftest.json` — vérification / auto-test du binaire gelé.

## Nouveautés

### Profils par avion (SimConnect)
- Les réglages (sensibilité, fluidité, zone morte, gains, expo, inversions) sont
  **mémorisés automatiquement par avion** dès que SimConnect donne le `TITLE`.
- Au changement d'avion : les réglages courants sont enregistrés sous l'ancien avion,
  puis le profil du nouvel avion est appliqué (sliders et interrupteurs se mettent à jour).
- « Profil avion : … » s'affiche dans Réglages rapides. Sans SimConnect : masqué.

### Expo (douceur)
- Nouveau réglage **Expo** (0–80 %) : courbe plus douce autour du centre, réglage fin
  sans toucher à la sensibilité. 0 % = linéaire (aucun changement pour les réglages existants).

### Boutons joystick (winmm, sans pilote)
- Dans **Raccourcis** : « Recentrer · manette » et « Pause · manette ». Cliquer puis
  appuyer sur un bouton du joystick ; « Effacer le binding » pour retirer.
- Détection par `joyGetPosEx` (winmm), front montant uniquement, 16 appareils / 32 boutons.

### Interface
- Les **réglages avancés** (inversions, gain translation, expo, pause auto) sont
  déplacés dans une **fenêtre dédiée** (lien « Réglages avancés… » en pied) : la colonne
  de droite est de nouveau aérée, plus aucun texte écrasé.
- **Cadre du visage** dessiné autour de la tête dans l'aperçu caméra (blanc + orange),
  calculé sur les landmarks MediaPipe (aucun coût).
- Profil avion + pastille d'état Sim dans l'en-tête (repris de la 0.4.0).

### Interne
- `profiles.py` (snapshot/apply/switch), `joystick.py` (winmm + watcher + binder).
- 42 tests (expo, profils, format/parse binding, + les 38 précédents).
- Correctifs CI 0.4.0 inclus : libEGL/libGLES2, pythonpath, stdio UTF-8, NP_GetData rc=0.

## Rappel
`F9` recentrer, `F10` pause (rebindables clavier + manette), lancez PilotDeck avant MSFS,
un seul logiciel de tracking à la fois.

## Limites connues
- Courbes par axe (multi-points) : roadmap.
- Profils : le nom vient de `TITLE` SimConnect (ex. « Cessna 172 Skyhawk »), pas de renommage.
