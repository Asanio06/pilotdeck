"""Statistiques de latence par étage (fenêtre glissante) pour le Diagnostic.

Chaque étage du pipeline temps réel alimente un ``StageStats`` (ring buffer de mesures en ms) :
    - ``age``       : âge de l'image quand l'engine commence à la traiter (capture → début)
    - ``infer``     : durée de l'inférence MediaPipe
    - ``pipe``      : durée du pipeline (filtres + mapping + vitesse)
    - ``write_age`` : âge de la pose au moment de l'écriture (fin → FT_SharedMem)
    - ``pace``      : écart |Δt − période| de la boucle de sortie 120 Hz

``summary()`` expose moyenne, p50, p95 et p99 — c'est ce que le Diagnostic affiche et ce que
le journal consigne périodiquement. Aucune dépendance, aucune allocation dans ``add()``.
"""

from __future__ import annotations

import math


class StageStats:
    """Fenêtre glissante de mesures (ms) avec percentiles p50/p95/p99."""

    __slots__ = ("_buf", "_n", "_i", "_size", "last", "avg", "count")

    def __init__(self, size: int = 240):
        self._size = max(1, int(size))
        self._buf = [0.0] * self._size
        self._n = 0
        self._i = 0
        self.last = 0.0
        self.avg = 0.0
        self.count = 0

    def add(self, value_ms: float) -> None:
        try:
            v = float(value_ms)
        except (TypeError, ValueError):
            return
        if not math.isfinite(v) or v < 0.0:
            return
        self._buf[self._i] = v
        self._i = (self._i + 1) % self._size
        if self._n < self._size:
            self._n += 1
        self.last = v
        self.avg = v if self.count == 0 else self.avg * 0.95 + v * 0.05
        self.count += 1

    def percentile(self, p: float) -> float:
        if self._n == 0:
            return 0.0
        vals = sorted(self._buf[: self._n])
        k = int(math.ceil(max(0.0, min(100.0, float(p))) / 100.0 * self._n)) - 1
        return vals[max(0, min(self._n - 1, k))]

    def summary(self) -> dict:
        if self._n == 0:
            return {"p50": 0.0, "p95": 0.0, "p99": 0.0, "avg": 0.0, "n": 0}
        return {
            "p50": round(self.percentile(50.0), 2),
            "p95": round(self.percentile(95.0), 2),
            "p99": round(self.percentile(99.0), 2),
            "avg": round(self.avg, 2),
            "n": int(self._n),
        }

    def format_line(self) -> str:
        s = self.summary()
        return f"p50 {s['p50']:.1f} / p95 {s['p95']:.1f} / p99 {s['p99']:.1f}"


def format_stages(stages: dict) -> str:
    """Résumé multi-étages en une ligne (pour le journal)."""
    labels = (("age", "attente image"), ("infer", "inférence"), ("pipe", "pipeline"),
              ("write_age", "âge écriture"), ("pace", "gigue cadence"))
    parts = []
    for key, label in labels:
        if isinstance(stages, dict) and isinstance(stages.get(key), dict):
            s = stages[key]
            parts.append(f"{label} p50 {float(s.get('p50', 0)):.1f} p95 {float(s.get('p95', 0)):.1f}"
                         f" p99 {float(s.get('p99', 0)):.1f}")
    return " | ".join(parts)


__all__ = ["StageStats", "format_stages"]
