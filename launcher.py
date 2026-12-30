"""Point d'entrée PyInstaller : délègue à pilotdeck.cli.main."""

from pilotdeck.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
