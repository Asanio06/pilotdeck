# PilotDeck v0.20.0 — courbes par axe : plage tête réaliste (±50° lacet, ±35° tangage…)

## Le problème
La courbe par axe était appliquée sur la valeur normalisée par la **limite de sécurité** de
l'axe (±160° lacet, ±85° tangage, ±45° roulis, ±250 mm). Or la tête tourne rarement à plus de
~35° : sur un mouvement de 30° de lacet, on n'explorait que `30/160 = 19 %` du canvas, donc
**seul le premier point (25 %) comptait** et les points 50 % / 75 % étaient inatteignables
(80° et 120° de tête). La courbe semblait « ne rien faire ».

## Correctif — plage de courbe en unités de TÊTE
- `MapParams` : `curve_yaw_span = 50°`, `curve_pitch_span = 35°`, `curve_roll_span = 30°`,
  `curve_trans_span = 80 mm`.
- `map_axis(..., curve_span=...)` : x du canvas = `[0..1] ↔ 0..span` en degrés/mm de **tête**
  (après zone morte et expo, avant gain). Exemple yaw : point 25 % = 12,5° de tête,
  50 % = 25°, 75 % = 37,5° — tous utiles.
- **Au-delà de la plage** : la réponse continue **linéairement** (pente 1) — pas de plafond à
  50° : un grand mouvement de tête garde sa course complète (tanh/gain inchangés).
- Sans `curve_span` (appels directs historiques) : repli sur `limit` (compatibilité tests).
- Libellé mis à jour dans l'éditeur : « Plage de la courbe : 0–50° de lacet (35° tangage,
  30° roulis, 80 mm) ; au-delà, réponse linéaire. »
- `Settings.curves` inchangé (mêmes 3 points, stockés au même endroit) — aucune migration.

## Rappel du sens des réglages (pour être clair)
- **Sensibilité** = gain du **yaw** (pitch = 0,8 × sensibilité) ; c'est le réglage « feeling »
  de base (curseur simple).
- **Amplitude** = multiplicateur global **en plus** de la sensibilité : gain yaw = sensibilité ×
  amplitude, pitch = sensibilité × 0,8 × amplitude, et elle étend aussi **roll et translations**
  (que la sensibilité ne touche pas). À 1,0 elle ne change rien.
- **Courbe par axe** = la **forme** de la réponse (répartition), pas le gain : elle agit sur la
  plage utile de la tête (0–50° yaw…), avant le gain et la limite douce.
- **Expo** = version lisse préréglée de la même idée (raccourcit le centre, accélère les bords) ;
  inutile de cumuler courbe et expo sur le même axe.

## Tests
- `tests/test_curves.py` : `map_pose` attend la plage tête ; nouveau test plage + continuité
  linéaire au-delà (25°/50°/70°/±70°) → **119 tests**.
- Auto-test 15/15 source, 19/19 gelé.
