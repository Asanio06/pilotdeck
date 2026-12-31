# PilotDeck v0.8.0 — courbes de réponse par axe (éditeur graphique)

## Télécharger
- **`PilotDeck-v0.8.0-windows-x64.zip`** — exécutable Windows (dézipper, `PilotDeck.exe`).
- `PilotDeck-v0.8.0-windows-x64-portable.zip` — plan B Python embarqué.
- `SHA256SUMS.txt`, `selftest.json`.

## Nouveauté : courbes par axe
- Réglages avancés → **« Courbes par axe… »** : une fenêtre avec un **éditeur graphique**
  3 points pour chaque axe (Yaw, Pitch, Roll, X, Y, Z).
- Principe : l'axe horizontal est le débattement de la tête (0–100 % de la limite), le
  vertical est la sortie envoyée au sim. Extrémités fixes (0→0, 100→100), 3 points
  intérieurs réglables à 25 / 50 / 75 % (glisser à la souris).
- Exemple : courbe « S douce » [8, 50, 92] % → peu de mouvement près du centre, accélération
  vers les bords (confort au centre, garde la course complète). Courbe « raide au centre »
  [45, 50, 55] → réaction immédiate aux petits mouvements.
- La courbe s'applique **après** la zone morte et l'expo, **avant** le gain et la limite douce.
- « Réinitialiser cet axe » remet la diagonale linéaire ; une courbe linéaire n'est pas
  stockée (réglage propre).
- Les courbes sont **mémorisées par avion** (champ de profil `curves`), exportées/importées
  avec les profils, et remises à zéro par « Réinitialiser les réglages ».

## Tests
- 65 tests (6 nouveaux : courbe identité, forme, bornes/interpolation, intégration dans
  `map_axis`/`map_pose`, aller-retour dans les profils).
- Script UI hors écran : création/déplacement/reset d'une courbe par axe → settings.
