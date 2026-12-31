# PilotDeck v0.26.0 — boucles temps réel vérifiées de bout en bout (sans matériel)

## Ce qui manquait à la couverture
Les boucles réellement critiques pour la fluidité — `Engine._writer_loop` (sortie 120 Hz) et
`Engine._run` (caméra → inférence → pipeline → slot) — n'étaient exercées par **aucun test**
(elles ne tournaient qu'avec le matériel). Cette version ajoute `tests/test_engine_loop.py`,
deux tests d'intégration qui les font tourner pour de vrai (1 s chacune) avec des acteurs
factices.

## Test 1 — `_writer_loop` cadencé à 120 Hz avec un flux vivant
Caméra/slot factices alimentés à ~60 Hz (lacet 60 °/s, timestamps réels), writer de capture :
- **240 écritures en 2,0 s = 120,0 Hz** (mesure locale) ; période médiane **8,33 ms**,
  p95 **8,37 ms**, max **16,69 ms** (un unique double-tick en 2 s) ;
- écart de cadence instrumenté `_st_pace` : **p50 0,01 ms · p95 0,05 ms · p99 0,13 ms** ;
- l'âge slot→écriture est mesuré à chaque tick (`_st_write_age.count` > 50) ;
- la pose écrite suit le flux (lacet croissant) ;
- slot `paused=True` → la boucle écrit des poses **neutres** (0).

## Test 2 — `_run` chaîne complète caméra → inférence → pipeline → slot
Caméra factice (image 640×360 à ~60 Hz), landmarker factice (`detect` → pose yaw 5°, pitch 1°,
1 ms), 0,8 s de fonctionnement :
- statut publié : `state == "tracking"`, `has_face == True`, `fps_proc > 10`, `inference_ms > 0` ;
- `_st_infer.count ≥ 5` (images réellement traitées) ; slot horodaté rempli ;
- pose finale bornée (|yaw| < 90°, |pitch| < 60°).

Aucun défaut trouvé dans les boucles : les vérifications passent tel quel (rien d'autre modifié).

## Tests
- `tests/test_engine_loop.py` (+2) → **128 tests** ; `ruff` F821/F811/E9 propre ;
  auto-test 15/15 source, 19/19 gelé.
