"""Point d'entrée CLI : `pilotdeck` (GUI) ou `pilotdeck --self-test`."""

from __future__ import annotations

import argparse
import sys


def _write_crash_log() -> str | None:
    """Écrit la trace d'une exception dans %APPDATA%\\PilotDeck\\error.log (app fenêtrée)."""
    import datetime
    import traceback
    try:
        from .config import config_dir
        path = config_dir() / "error.log"
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(f"\n=== {datetime.datetime.now().isoformat()} ===\n")
            fh.write(traceback.format_exc())
        return str(path)
    except Exception:
        return None


def _safe_stdio() -> None:
    """Console Windows en cp1252 : force UTF-8 + remplacement au lieu de planter sur ≈/→."""
    for stream in (getattr(sys, "stdout", None), getattr(sys, "stderr", None)):
        try:
            if stream is not None and hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def main(argv: list[str] | None = None) -> int:
    _safe_stdio()
    try:
        return _main(argv)
    except SystemExit:
        raise
    except Exception:
        import traceback
        traceback.print_exc()
        path = _write_crash_log()
        if path:
            print(f"[PilotDeck] erreur interceptée — détail dans {path}", file=sys.stderr)
        return 1


def _main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pilotdeck",
                                     description="PilotDeck — head tracking webcam pour MSFS")
    parser.add_argument("--version", action="store_true", help="affiche la version")
    parser.add_argument("--self-test", action="store_true",
                        help="auto-test sans interface (modèle, pipeline, pont NPClient)")
    parser.add_argument("--image", default=None, help="image de test pour --self-test")
    parser.add_argument("--json", default=None, help="écrit le rapport de --self-test en JSON")
    parser.add_argument("--no-gui", action="store_true", help="n'ouvre pas l'interface")
    parser.add_argument("--bench-infer", nargs="?", const=120, type=int, default=None,
                        metavar="N",
                        help="mesure N images caméra dans MediaPipe (p50/p95 ms), sans UI")
    parser.add_argument("--gpu", action="store_true",
                        help="tente le delegate GPU MediaPipe (repli CPU automatique — expérimental)")
    parser.add_argument("--verbose", "-v", action="store_true",
                        help="journal détaillé dans pilotdeck.log (aussi : PILOTDECK_VERBOSE=1)")
    args = parser.parse_args(argv)

    import os as _os
    if args.verbose or str(_os.environ.get("PILOTDECK_VERBOSE", "")).lower() in ("1", "true", "yes"):
        from .log import set_verbose
        set_verbose(True)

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

    if args.bench_infer is not None:
        import os
        from .bench import bench_infer
        rc = bench_infer(int(args.bench_infer), gpu=bool(args.gpu))
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(rc)   # évite le bruit de fermeture du runtime MediaPipe

    from .ui.main_window import run_app
    return run_app(gpu=True if args.gpu else None)


if __name__ == "__main__":
    raise SystemExit(main())
