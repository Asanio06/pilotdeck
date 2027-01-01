# PilotDeck v0.28.0 — gel au repos propre : plus de freeze en mouvement lent

## Le retour terrain
« Le lissage est nul pour l'instant. Quand je bouge la tête doucement ça freeze régulièrement. »

Cause (0.27.0) : la veille douce s'activait dès < 8 °/s (avec τ 0,30 s : retard sur tout
panoramique lent) et le gel se déclenchait jusqu'à **~2 °/s** (boule 0,6° / 0,30 s) → micro-freezes
répétés pendant un mouvement lent.

## Correctif — un seul mécanisme, minimal et prévisible
- **En mouvement : RIEN.** La sortie égale la pose d'entrée (One-Euro seul, comportement 0.17
  exact) — la veille douce et son retard τ 0,30 s ont disparu : un panoramique lent est suivi
  **exactement**, sans douceur ajoutée.
- **Au repos** : si la pose reste dans **0,35° (tête)** d'une référence pendant **0,30 s**
  (⇒ vitesse moyenne < ~1,2 °/s), la sortie est **gelée exactement** — plus aucun mouvement :
  on vise et on clique.
- **Dégel** dès que la pose s'écarte de **0,6°** du point gelé → reprise active, l'écart rendu
  par un offset doux (τ 0,06 s), aucun saut ; s'il reste immobile au nouvel endroit, regel
  après ~0,30 s.
- **Panoramique lent (> ~1,2 °/s)** : la dérive dépasse 0,35° avant 0,30 s → **jamais de gel**.
  Vérifié en simulation : panoramique 2 °/s via pipeline complet → **0 trame gelée** ;
  à 1,5 °/s (unitaire) → jamais gelé, sortie = pose exacte.
- Mesures pipeline (repos) : gel atteint en **0,32 s** pour σ_in 0,15 / 0,3 / 0,5° ; sortie
  strictement constante ensuite (σ queue 0,000°).

## Libellé
- Option renommée **« Gel au repos (viser/cliquer) »** (toujours OFF par défaut) : c'est un gel
  de précision au repos, pas un lissage de mouvement. Journal : `gel au repos : activé/désactivé`.

## Tests
- `tests/test_hold.py` réécrit pour ce modèle : 8 tests (gras: mouvement exact à 1,5-2 °/s et
  300 °/s jamais gelé ni retardé ; repos bruité → gel ≤ 0,5 s puis sortie constante ; arrêt
  200 °/s → gel ≤ 0,65 s ; petit écart 0,4° reste gelé ; rupture à 1,0° → reprise douce sans
  saut ; regel après 0,30 s ; translations intactes) → **128 tests**.
- Auto-test 15/15 source, 19/19 gelé.
