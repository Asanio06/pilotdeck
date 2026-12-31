#!/usr/bin/env python3
"""Banc d'essai A/B du pipeline de lissage (issue #18).

Rejoue des mouvements synthétiques dans le vrai ``Pipeline`` (sans caméra ni MediaPipe) et
mesure, pour un ou plusieurs réglages de « Fluidité » :

  - bruit au repos            σ_sortie pour σ_entrée = 0,15°
  - réponse à un échelon 10°  t50 / t90
  - sinus 1 Hz ±20°           amplitude, corrélation, retard estimé (corrélation croisée)
  - rampe 300°/s              rejets de la porte d'outliers (attendu 0)
  - glitch isolé 45°          doit être ignoré (pose tenue)

Usage :
    python scripts/bench_pipeline.py                  # tableau 20/40/60/80 %
    python scripts/bench_pipeline.py --smoothing 40   # un seul réglage
    python scripts/bench_pipeline.py --json           # sortie machine
"""

from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pilotdeck.config import Settings        # noqa: E402
from pilotdeck.core.pose import Pose        # noqa: E402
from pilotdeck.pipeline import Pipeline     # noqa: E402

FPS = 60.0
DT = 1.0 / FPS


def _pipe(smoothing: float, gain: float = 1.0, deadzone: float = 0.0) -> Pipeline:
    return Pipeline(Settings(smoothing=smoothing, sensitivity=gain,
                             deadzone_deg=deadzone, expo=0.0))


def _warm(p: Pipeline, yaw: float = 0.0, n: int = 40) -> float:
    t = 50.0
    for _ in range(n):
        t += DT
        p.process(Pose(yaw=yaw), t)
    return t


def rest_noise(smoothing: float, sigma: float = 0.15, secs: float = 8.0, seed: int = 3) -> dict:
    random.seed(seed)
    p = _pipe(smoothing)
    t = _warm(p)
    ys = []
    for _ in range(int(secs * FPS)):
        t += DT
        ys.append(p.process(Pose(yaw=random.gauss(0.0, sigma)), t).out.yaw)
    return {"sigma_in": sigma, "sigma_out": round(statistics.pstdev(ys[int(2 * FPS):]), 4)}


def step_response(smoothing: float, deg: float = 10.0) -> dict:
    p = _pipe(smoothing)
    t = _warm(p)
    t50 = t90 = None
    for i in range(int(1.5 * FPS)):
        t += DT
        v = p.process(Pose(yaw=deg), t).out.yaw
        if t50 is None and v >= 0.5 * deg:
            t50 = i * DT
        if t90 is None and v >= 0.9 * deg:
            t90 = i * DT
            break
    return {"deg": deg, "t50_ms": round((t50 or 0) * 1000), "t90_ms": round((t90 or 0) * 1000)}


def sine_metrics(smoothing: float, amp: float = 20.0, freq: float = 1.0,
                 secs: float = 6.0) -> dict:
    p = _pipe(smoothing)
    t = _warm(p)
    n = int(secs * FPS)
    ideal = [amp * math.sin(2 * math.pi * freq * i * DT) for i in range(n)]
    outs = []
    for i in range(n):
        t += DT
        outs.append(p.process(Pose(yaw=ideal[i]), t).out.yaw)
    a, b = ideal[n // 2:], outs[n // 2:]
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    den = math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b)) or 1e-9
    best_k, best_c = 0, -1e9
    for k in range(-30, 31):
        if k >= 0:
            aa, bb = a[: len(a) - k], b[k:]
        else:
            aa, bb = a[-k:], b[: len(b) + k]
        c = sum(x * y for x, y in zip(aa, bb)) / (len(aa) * amp * amp / 2 + 1e-9)
        if c > best_c:
            best_c, best_k = c, k
    return {"amp": amp, "freq_hz": freq, "amplitude_out": round(max(b), 1),
            "corr": round(num / den, 3), "lag_ms": round(best_k * DT * 1000)}


def gate_checks(smoothing: float = 40.0) -> dict:
    # rampe rapide plausible : aucun rejet attendu
    p = _pipe(smoothing, gain=2.6, deadzone=0.4)
    t = _warm(p)
    yaw = 0.0
    held = 0
    prev = 0.0
    for i in range(int(FPS)):
        t += DT
        yaw += 300.0 * DT
        o = p.process(Pose(yaw=yaw), t).out.yaw
        if i > 2 and abs(o - prev) < 1e-9:
            held += 1
        prev = o
    # glitch isolé 45° : la sortie est tenue
    p2 = _pipe(smoothing, gain=2.6, deadzone=0.4)
    t = _warm(p2)
    base = p2.process(Pose(yaw=0.0), t).out.yaw
    t += DT
    g = p2.process(Pose(yaw=45.0), t).out.yaw
    return {"ramp_300_rejects": held, "glitch_45_hold_err": round(abs(g - base), 5)}


def bench(smoothing: float) -> dict:
    out = {"smoothing": smoothing}
    out.update(rest_noise(smoothing))
    out["step"] = step_response(smoothing)
    out["sine"] = sine_metrics(smoothing)
    out.update(gate_checks(smoothing))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--smoothing", type=float, default=None)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    levels = [args.smoothing] if args.smoothing is not None else [20.0, 40.0, 60.0, 80.0]
    rows = [bench(s) for s in levels]
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0
    print("Fluidité | σ repos (°) | échelon t50/t90 (ms) | sinus 1 Hz amp/corr/retard | "
          "rejets 300°/s | glitch 45°")
    for r in rows:
        print(f"{r['smoothing']:8.0f} | {r['sigma_out']:11.3f} | "
              f"{r['step']['t50_ms']:6.0f}/{r['step']['t90_ms']:<6.0f} | "
              f"{r['sine']['amplitude_out']:5.1f}/{r['sine']['corr']:.3f}/"
              f"{r['sine']['lag_ms']:+4.0f} ms | {r['ramp_300_rejects']:13d} | "
              f"{r['glitch_45_hold_err']:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
