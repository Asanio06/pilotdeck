# PilotDeck v0.6.0 — journal, profils import/export, démarrage avec MSFS, latence

## Télécharger
- **`PilotDeck-v0.6.0-windows-x64.zip`** — exécutable Windows (dézipper, `PilotDeck.exe`).
- `PilotDeck-v0.6.0-windows-x64-portable.zip` — variante Python embarqué (plan B).
- `SHA256SUMS.txt`, `selftest.json`.

## Nouveautés

### Journal fichier + mode verbeux
- `%APPDATA%\PilotDeck\pilotdeck.log` : démarrage, caméra choisie (format + ips mesurés),
  état SimConnect, changement de profil avion, erreurs. Rotation simple à 1 Mo.
- **`--verbose`** (ou `PILOTDECK_VERBOSE=1`) : ajoute le détail (tous les essais caméra,
  chaque note). Le Diagnostic affiche les 40 dernières lignes du journal.
- (`camera.log` reste dédié aux essais de négociation.)

### Import / export des profils d'avion
- Fenêtre Réglages avancés → **Exporter les profils…** / **Importer des profils…** (JSON).
- Export : `{"pilotdeck_profiles": 1, "profiles": {...}}` ; import tolère aussi une simple
  carte { "C172": {...} }, ne garde que les champs connus, fusionne sans écraser le reste.

### Démarrage automatique avec MSFS (exe.xml)
- Toggle **« Lancer avec MSFS (exe.xml) »** dans Réglages avancés : ajoute un bloc
  `<Launch.Addon>` PilotDeck dans l'exe.xml Store (`%LOCALAPPDATA%\Packages\Microsoft.Limitless_8wekyb3d8bbwe\LocalCache\`) ou Steam (`%APPDATA%\Microsoft Flight Simulator 2024\`).
- Écriture idempotente (un seul bloc), sauvegarde `exe.xml.pilotdeck.bak`, XML relu avant
  écriture, encodage d'origine conservé (Windows-1252), retrait propre en décochant.
- Portée : exe gelé → `PilotDeck.exe` ; portable → `pythonw.exe -m pilotdeck`.

### Latence affichée
- Nouvelle mesure dans la ligne de stats : **« Lat 14 ms »** = âge réel de la pose écrite
  dans FT_SharedMem (capture → inférence → écriture), moyenne glissante. Permet de voir
  l'effet de la Fluidité et de l'Expo en direct.

### Divers
- « Réinitialiser les réglages » : confirmation avant remise aux valeurs d'usine + bouton stylé.
- Issues backlog clôturées : auto-pause SimConnect, profils avion, hotkeys/manette, overlay visage.
- 53 tests (log/journal, exe.xml enable/disable/idempotent/refus, import/export profils).
