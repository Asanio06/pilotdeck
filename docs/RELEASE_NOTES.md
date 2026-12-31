# PilotDeck v0.25.1 — revue finale : garde d'aperçu sécurisée + artefacts vérifiés

## Correctif de sécurité (0.25.0)
- La garde d'aperçu (`visibleRegion().isEmpty()` → on saute resize + QImage) pouvait, si le
  gestionnaire de fenêtres ne rapporte pas l'occlusion correctement, sauter l'aperçu alors que
  la fenêtre est **active** à l'écran. Désormais : `covered = (not isActiveWindow()) and
  visibleRegion().isEmpty()` — fenêtre active → aperçu **jamais** sauté ; fenêtre inactive et
  entièrement recouverte (sim au premier plan) → aperçu sauté, CPU/GIL au tracking.

## Vérifications faites sur la 0.25.0 (toutes OK)
- `pytest` : **126 tests** verts (Linux) ; `ruff` F821/F811/E9 : propre.
- Banc pipeline : défaut inchangé 0.17 — σ repos 0,044 / 0,036 / 0,030 / 0,024° ; échelon
  17/117 ms ; sinus +50 ms ; 0 rejet ; glitch 45° tenu.
- Rendu UI hors écran (`scripts/render_ui.py`) : fenêtre + assistant rendus sans erreur.
- **Artefact exe** : téléchargé depuis la release, `sha256sum -c SHA256SUMS.txt` → **OK**
  (`E301D058…`, 183 116 621 o) ; `selftest.json` = 19/19.
- **Portable** : 6 442 entrées, `pilotdeck/__init__.py` = `__version__ = "0.25.0"` à l'intérieur.
- Docs cohérentes : SPEC jusqu'à FR-142 (0.25.0), TESTING 126, CHANGELOG 0.25.0, liens tags.

## Tests
- 126 tests inchangés, auto-test 15/15 source, 19/19 gelé.
