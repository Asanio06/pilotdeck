# PilotDeck v0.28.1 — release complétée (portable) + revue d'artefacts + tooltip propre

## Release 0.28.0 réparée et vérifiée
Après réparation du jeton GitHub, le portable a été ajouté à la release v0.28.0 et tout a été
re-vérifié depuis les fichiers **téléchargés de la release** :
- exe : `sha256sum -c SHA256SUMS.txt` → **OK** (`PilotDeck-v0.28.0-windows-x64.zip`, 183 115 175 o) ;
- portable : `sha256sum -c SHA256SUMS-0.28.0.txt` → **OK** (224 982 480 o) ; 6 442 entrées ;
  `pilotdeck/__init__.py` dans le zip = `__version__ = "0.28.0"` ;
- `selftest.json` : **19/19** ; CI et Release 0.28.0 : **success**.

## Revue (« review encore ») — faite sur 0.28.0
- `pytest` : **128 tests** verts ; `ruff` F821/F811/E9 : propre ; auto-test source 15/15.
- Banc pipeline : identique au défaut 0.17 — σ repos 0,044 / 0,036 / 0,030 / 0,024° ;
  échelon 17/117 ms ; sinus +50 ms ; 0 rejet ; glitch tenu.
- Rendu UI hors écran (`scripts/render_ui.py`) : OK.
- `hold.reset()` bien appelé aux 4 transitions (reset, changement de réglages, perte de visage,
  pause) ; `hold.locked` = gel uniquement (le writer ne coupe l'extrapolation que gelé).
- Docs cohérentes : SPEC jusqu'à FR-154, TESTING 128, CHANGELOG 0.28.0, liens de tags.

## Correctif cosmétique
- Tooltip de l'option : les `**` (markdown) s'affichaient littéralement dans une infobulle Qt
  → retirés. Libellé inchangé : « Gel au repos (viser/cliquer) ».

## Tests
- 128 tests ; auto-test 15/15 source, 19/19 gelé.
