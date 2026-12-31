# PilotDeck v0.7.0 — suivi du regard (yeux) optionnel

## Télécharger
- **`PilotDeck-v0.7.0-windows-x64.zip`** — exécutable Windows (dézipper, `PilotDeck.exe`).
- `PilotDeck-v0.7.0-windows-x64-portable.zip` — plan B Python embarqué.
- `SHA256SUMS.txt`, `selftest.json`.

## Nouveauté : suivi du regard (yeux)
- Toggle **« Suivi du regard (yeux) »** dans Réglages avancés (désactivé par défaut).
- Les 478 landmarks MediaPipe incluent les **iris** : on mesure la position de chaque iris entre
  les coins de l'œil (horizontal) et entre les paupières (vertical) → `(gx, gy) ∈ [-1,1]`.
- Quand c'est activé, le regard ajoute jusqu'à **12° de lacet** et **~7° de tangage** au
  débattement (gain fixe) : tu peux viser les instruments sans tourner la tête.
- Le neutre automatique (recalage F9 / reprise) absorbe la position de repos des yeux : seul
  le mouvement relatif compte. Préréglage mémorisé par avion (champ de profil `eye_gain`).
- Sans iris fiables (lunettes très réflexives, contre-jour) : `last_gaze = None` → aucun effet.

## Tests
- `tests/test_gaze.py` (signes, neutralité, cas dégénérés) + vérification sur l'image d'exemple
  (regard ≈ neutre, boîte du visage dans [0,1]).
- 59 tests ; auto-test gelé 19/19.
