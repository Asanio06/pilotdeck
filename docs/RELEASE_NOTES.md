# PilotDeck v0.27.0 — gel de précision : viser un bouton (tablette Fenix) devient possible

## Le retour terrain
« C'est un peu mieux mais pas totalement lisse. Une fois que je fixe la tablette du Fenix A320,
le mouvement ne s'arrête jamais — pareil partout dans l'avion, difficile de cliquer sur un
bouton. Il faut vraiment attendre un peu pour considérer que je fixe l'endroit. »

Cause : la veille douce (0.24) amortissait le bruit mais **suivait encore la pose en continu**
(τ 0,30 s) — la vue ne s'arrêtait jamais tout à fait, donc impossible de viser un bouton.

## Correctif — gel de précision (dans « Lissage renforcé au repos (doux) »)
- **Boule de stabilité** : si la pose d'entrée reste dans **0,6° (tête)** autour d'une référence
  pendant **0,30 s**, la **sortie est gelée exactement** — plus aucun mouvement (ni bruit, ni
  dérive) : on vise et on clique.
- **Dégel** dès que la tête sort de **1,0°** de la référence (mouvement volontaire même lent) ou
  dépasse 18 °/s ; le petit retard est rendu par l'offset doux (τ 0,06 s), aucun saut.
- **Panoramique lent** (> 2 °/s) : la pose sort de la boule avant 0,30 s → **jamais de gel**
  pendant un mouvement continu.
- Mesuré (simulation pipeline, bruit σ 0,2°) : arrêt → gel en **0,40–0,52 s** selon la vitesse
  précédente (30 à 400 °/s) ; panoramique 3 °/s jamais gelé ; au repos, sortie **strictement
  constante** après le gel (p2p 0,000°, avant : dérive permanente de la veille douce).
- Latence typique arrêt → gel : ~0,35–0,5 s (« attendre un peu » borné et prévisible).

## Important
- L'option est **OFF par défaut** (défaut = fluidité 0.17) : pour en profiter, cocher
  **Réglages avancés → « Lissage renforcé au repos (doux) »**.
- Le reste ne change pas : hystérésis 8/18 °/s, veille douce τ 0,30 s avant le gel, sortie
  par offset, translations jamais amorties.

## Tests
- `tests/test_hold.py` : 3 nouveaux tests (gel après fixation en < 1,5 s + sortie constante,
  dégel à 1,5° avec reprise douce, pas de gel en mouvement continu, gel ≤ 0,6 s après un arrêt
  depuis 200 °/s) ; les 7 existants adaptés → **131 tests**.
- Auto-test 15/15 source, 19/19 gelé.
