# PilotDeck v0.13.0 — inférence : delegate GPU optionnel + banc `--bench-infer` (issue #19)

## Mesuré avant de coder (image de test MediaPipe, cadre 640×360, CPU 2 vCPU)
- Plein cadre 640×360 : **15,5 ms** (p50 15,2 · p95 18,6).
- Crop ROI autour du visage : **16,4 ms → aucun gain** (le modèle landmark 256×256 domine),
  et la translation 6DoF est cassée par le crop : `t_z` = −78 cm en plein → −25 cm en crop.
- Entrée 480×270 vs 640×360 : 15,4 vs 15,5 ms → la taille d'entrée n'a aucun effet.
- Delegate GPU indisponible sur la machine de build (pas de contexte EGL) → tentative + repli.
- Conclusion : le crop ROI est **abandonné** (documenté, chiffres à l'appui) ; l'axe restant
  est le delegate GPU, à tester sur ta machine.

## Ajouté
- `HeadLandmarker(model, prefer_gpu=…)` : tente le delegate **GPU** MediaPipe, **repli CPU**
  automatique (à la création et en vol si une erreur survient) ; attribut `backend`
  (`"cpu"` / `"gpu"`).
- Réglage `infer_gpu` (désactivé par défaut) ; option CLI **`--gpu`** (pour la session) ;
  backend affiché dans le **Diagnostic** : `inférence [cpu] p50/p95/p99 …`.
- **`python -m pilotdeck --bench-infer [N]`** : mesure N images de la caméra dans MediaPipe
  (p50/p95/p99, moyenne, visage détecté, débit traité, âge moyen de l'image au départ) ;
  `--gpu` pour comparer. Sans interface.
- `pilotdeck/bench.py` ; tests `tests/test_infer.py` (3) → **88 tests**.

## Utilisation
```
PilotDeck-tools.exe --bench-infer 120          # CPU
PilotDeck-tools.exe --bench-infer 120 --gpu    # tentative GPU (repli CPU)
PilotDeck.exe --gpu                            # lance l'app avec le delegate GPU
```
