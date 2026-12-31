# PilotDeck v0.15.0 — roulement piste & toucher d'atterrissage (issue #6)

## Nouveau : vibrations de piste et impact au toucher (désactivés par défaut)
- SimConnect (lecture seule) lit en plus **`GROUND VELOCITY`** (kt), **`VERTICAL SPEED`**
  (ft/min), **`SIM ON GROUND`** (bool) et **`SURFACE TYPE`** (enum `RunwaySurfaceType`), à
  chaque frame simulée — empilés sans padding (`<ddii`) pour un parsing sûr.
- Module pur `pilotdeck/core/ground.py` (`GroundEffects`, `GroundParams`) :
  - **roulement** : bruit filtré (~35 Hz) dont l'amplitude croît avec `vitesse^1,3` × rugosité
    de la surface, + roulis vibratoire léger ; rien à l'arrêt, rien en vol ;
  - **toucher** : à la transition air → sol, impulsion amortie (6 Hz, décroissance 0,25 s)
    proportionnelle à la vitesse verticale (`|VS| / 300 ft/min`, bornée à 1,5) ;
  - rugosités : béton 0,25 · asphalte/tarmac 0,30 · bitume 0,30 · herbe 0,60 · herbe longue
    0,70 · gravier 0,90 · terre 0,75 · sable 0,70 · glace 0,10 · neige 0,60 · eau 0,00 ·
    défaut 0,35 ;
  - tout est **borné** (±30 mm, ±3°) et multiplié par `settings.ground_gain`.
- Interrupteur **Réglages avancés → « Roulement piste & toucher »** (défaut OFF, ON = gain 1,0) ;
  offsets ajoutés à la pose finale dans l'Engine (avec les effets physiques #5).

## Tests
- `tests/test_ground.py` (7) + `parse_ground` → **103 tests**.
- UI hors écran : toggle OFF → `ground_gain` 0,0 ; ON → 1,0 ; fenêtre avancée 700×870
  (sizeHint 800). Auto-test 15/15 source, 19/19 gelé.
