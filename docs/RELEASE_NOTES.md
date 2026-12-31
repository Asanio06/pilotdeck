# PilotDeck v0.23.0 — revue des changements 0.17 → 0.22 : 2 défauts latents corrigés, 3 tests d'ouverture caméra

## 1) Caméra — risque de double ouverture (0.18) corrigé
- Dans `_open_capture`, la vérification immédiate `cap.get(WIDTH/HEIGHT) == demandé` était
  risquée : certains drivers DirectShow ne rapportent la résolution qu'après la première image →
  libération + réouverture simple = **deux ouvertures** (le coût qu'on venait d'éliminer).
  La vérification est retirée ; la résolution réelle est de toute façon mesurée et loguée
  après le premier `read`.
- **3 nouveaux tests unitaires** avec un faux `cv2.VideoCapture` (aucun matériel requis) :
  1. `test_open_uses_constructor_format_single_open` : format passé au constructeur → 1 seule
     ouverture, `_apply` non appelée, cache `camera_choice.json` écrit ;
  2. `test_open_retries_next_format_on_same_handle_when_slow` : driver qui ignore le FPS du
     constructeur (30 mesurés) → 2e candidat réglé par `set()` sur le **même handle**, accepté
     en 640×480@60, cache mis à jour ;
  3. `test_open_falls_back_to_plain_open_when_params_rejected` : constructeur à params refusé
     (TypeError) → repli ouverture simple + `_apply` (4 réglages), accepté.

## 2) Veille douce (0.22) — le rattrapage de sortie était une marche
- À la sortie de veille, `out = pose` directement : en dérive lente (2–3 °/s sous le seuil),
  la sortie avait accumulé jusqu'à ~1,2° de retard → petit saut visible au franchissement du
  seuil de 4 °/s.
- Corrigé : à la sortie de veille, l'écart `out − pose` est mémorisé comme **offset qui s'éteint**
  (`τ = 0,06 s`) et s'ajoute à la pose suiveuse : `out = pose + offset·e^(−t/0,06)`.
  Le mouvement est suivi immédiatement, le petit retard de veille est rendu en douceur,
  puis l'offset disparaît. Tests mis à jour : pas max ≤ 4,6° (pas de pose 3,33° + rattrapage),
  1re trame < 2°, convergence < 0,2° en 0,5 s.
- Libellés alignés (tooltip « rattrapage τ 0,06 s », commentaires pipeline).

## 3) Vérifications sans changement de comportement
- `ruff` (F821/F811/E9) : **aucun nom indéfini, aucune erreur de syntaxe** dans `pilotdeck/` et
  `tests/` (11 imports inutilisés pré-existants signalés, non touchés).
- Auto-pause : journalisation OK (0.19) ; migration `schema` 2 testée (0.22) ; courbes 5 points
  et plage tête testées (0.20/0.21) ; défaut pipeline inchangé = 0.17 (banc σ repos
  0,044/0,036/0,030/0,024°).

## Tests
- `tests/test_camera.py` +3 : **125 tests** ; auto-test 15/15 source, 19/19 gelé.
