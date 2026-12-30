"""Point d'entrée CLI : `pilotdeck` (GUI) ou `pilotdeck --self-test`."""

from __future__ import annotations

import argparse
import sys


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pilotdeck",
                                     description="PilotDeck — head tracking webcam pour MSFS")
    parser.add_argument("--version", action="store_true", help="affiche la version")
    parser.add_argument("--self-test", action="store_true",
                        help="auto-test sans interface (modèle, pipeline, pont NPClient)")
    parser.add_argument("--image", default=None, help="image de test pour --self-test")
    parser.add_argument("--json", default=None, help="écrit le rapport de --self-test en JSON")
    parser.add_argument("--no-gui", action="store_true", help="n'ouvre pas l'interface")
    args = parser.parse_args(argv)

    if args.version:
        from . import __version__
        print(f"PilotDeck {__version__}")
        return 0

    if args.self_test:
        import os
        from .selftest import run_selftest
        rc = run_selftest(args.image, args.json)
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(rc)  # évite le bruit de fermeture du runtime MediaPipe

    if args.no_gui:
        parser.print_help()
        return 0

    from .ui.main_window import run_app
    return run_app()


if __name__ == "__main__":
    raise SystemExit(main())
