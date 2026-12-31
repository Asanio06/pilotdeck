# PilotDeck v0.21.0 — courbes par axe : 5 points de contrôle au lieu de 3

## Ce qui change
- L'éditeur de courbes par axe affiche désormais **5 points de contrôle** au lieu de 3 :
  x = **17 / 33 / 50 / 67 / 83 %** de la plage de l'axe (grille 1/6 … 5/6), extrémités 0→0 et
  1→1 toujours fixes.
- Grille redessinée sur ces 5 abscisses (lignes verticales alignées sur les points), étiquettes
  « 0 · 17 · 33 · 50 · 67 · 83 · 100 » sous l'axe, lignes horizontales toujours 0/25/50/75/100.
- Plage inchangée (0.20.0) : ±50° de lacet, ±35° de tangage, ±30° de roulis, ±80 mm ; au-delà,
  réponse linéaire continue. Exemple lacet : 17 % ≈ 8,3° de tête, 33 % ≈ 16,7°, 50 % = 25°,
  67 % ≈ 33,3°, 83 % ≈ 41,7°.
- **Compatibilité** : une courbe existante stockée à 3 points (`settings.json`) reste évaluée
  exactement sur l'ancienne grille 25/50/75 % ; dans l'éditeur elle est simplement
  rééchantillonnée sur la grille 5 points pour l'affichage, et c'est le prochain glisser qui
  l'enregistre en 5 points. L'identité (≈ 1/6 … 5/6, tolérance 0,01) retire la courbe de l'axe.
- `core/mapping.py` : `CURVE_X5`, `IDENTITY5`, `IDENTITY3` ; `normalize_curve` accepte 3 ou 5
  valeurs (4 refusé) ; `apply_curve` choisit la grille selon le nombre de points.

## Tests
- `tests/test_curves.py` +2 : identité 5 points, points de grille, interpolation entre 1/6 et
  2/6, symétrie, 4 valeurs refusées ; courbe 3 points toujours évaluée sur 25/50/75 % → **121 tests**.
- Hors écran : 5 points par défaut, glisser → 5 valeurs stockées, identité arrondie → retirée,
  courbe legacy 3 pts → `[0.053, 0.22, 0.5, 0.78, 0.947]` affichée ; capture vérifiée (5 pastilles,
  étiquettes lisibles).
- Auto-test 15/15 source, 19/19 gelé.
