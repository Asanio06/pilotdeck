# PilotDeck v0.14.0 — effets physiques : G, turbulence, buffet (issue #5)

## Nouveau : effets physiques additifs (désactivés par défaut)
- SimConnect (lecture seule) lit désormais **`ACCELERATION BODY X/Y/Z`** (en G, à chaque frame
  simulée) et **`STALL WARNING`** (booléen), en plus de `CAMERA STATE`, `TITLE` et `Pause`.
- Module pur `pilotdeck/core/physics.py` (`PhysicsEffects`, `PhysicsParams`) :
  - **G latéral** → glissement `x` opposé à l'accélération + léger roulis (la tête est tirée
    dans le virage) ;
  - **G longitudinal** → recul/avance `z` + tangage ;
  - **G vertical** → rebond `y` (bosses) ;
  - **turbulence** → composante rapide des G (`a − passe-bas 1,5 Hz`, lissée à 8 Hz) en `y/z`/roulis ;
  - **buffet de décrochage** (`STALL WARNING`) → vibration entretenue 13 Hz + 7 Hz sur `y`/roulis.
- Tout est **borné** (±30 mm, ±3°), filtres passe-bas *dt-aware* ; gain global
  `settings.physics_gain` — interrupteur **Réglages avancés → « Effets physiques (G, vibrations) »**
  (défaut OFF ; ON = gain 1,0).
- Injection : offsets ajoutés à la pose finale dans l'Engine (avant le slot et l'écriture
  120 Hz) → visibles dans le cadran et les valeurs.
- Sans SimConnect / sans données : offsets = 0 (décroissance douce) — aucune régression.

## Tests
- `tests/test_physics.py` (6) + `parse_accel` / `parse_stall` → **95 tests**.
- Auto-test 15/15 source, 19/19 gelé ; UI : interrupteur vérifié hors écran (OFF → gain 0,0 ;
  ON → 1,0), fenêtre avancée 700×830 (sizeHint 766).
