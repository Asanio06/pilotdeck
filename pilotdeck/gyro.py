"""Gyroscope USB optionnel : lecture série + intégration entre poses caméra (issue #17).

Protocole (une ligne ASCII par échantillon, 100–1000 Hz) ::

    G <yaw> <pitch> <roll>

vitesses angulaires en **°/s**, convention PilotDeck (yaw positif = tête tournée à gauche,
pitch positif = tête levée, roll positif = tête penchée à gauche). Toute autre ligne est
ignorée (bannière du firmware, commentaires…). Firmware de référence (Arduino + MPU-6050) :
``scripts/gyro_firmware_arduino.ino``.

Principe de fusion (sans filtre de Kalman, volontairement simple) : la caméra fournit la pose
absolue (lentement, ~60–90 Hz, bruitée) ; le gyro fournit la **vitesse angulaire** à haute
fréquence. Le writer 120 Hz intègre les vitesses entre le timestamp de la pose caméra et
l'instant d'écriture (``GyroBuffer.delta_since(ts, now)``) et ajoute ce delta aux rotations :
la dérive du gyro est effacée à chaque pose caméra. Sans gyro, le writer garde exactement
l'extrapolation linéaire actuelle.

La lecture série utilise ``pyserial`` s'il est installé ; sinon le lecteur signale l'absence
et tout reste no-op (aucune régression).
"""

from __future__ import annotations

import threading
import time
from typing import Optional


def parse_gyro_line(line: str) -> Optional[tuple[float, float, float]]:
    """Parse ``G yaw pitch roll`` (°/s) → (yaw, pitch, roll) ou None si invalide."""
    if not isinstance(line, str):
        return None
    parts = line.strip().split()
    if len(parts) != 4 or parts[0].upper() != "G":
        return None
    try:
        vals = [float(v) for v in parts[1:4]]
    except ValueError:
        return None
    if any(v != v or abs(v) > 4000.0 for v in vals):     # NaN ou absurde
        return None
    return float(vals[0]), float(vals[1]), float(vals[2])


class GyroBuffer:
    """Anneau d'échantillons gyro (t, yaw, pitch, roll) — thread-safe, léger."""

    MAX_SAMPLES = 512
    MAX_AGE_S = 0.5

    def __init__(self):
        self._lock = threading.Lock()
        self._t: list[float] = []
        self._w: list[tuple[float, float, float]] = []
        self.count = 0

    def clear(self) -> None:
        with self._lock:
            self._t.clear()
            self._w.clear()

    def add(self, t: float, rates: tuple[float, float, float]) -> None:
        with self._lock:
            self._t.append(float(t))
            self._w.append((float(rates[0]), float(rates[1]), float(rates[2])))
            if len(self._t) > self.MAX_SAMPLES:
                del self._t[: len(self._t) - self.MAX_SAMPLES]
                del self._w[: len(self._w) - self.MAX_SAMPLES]
        self.count += 1

    def age(self, now: float) -> float:
        """Âge du dernier échantillon (s) : grand si vide."""
        with self._lock:
            if not self._t:
                return 1e9
            return float(now - self._t[-1])

    def delta_since(self, t0: float, t1: float) -> Optional[tuple[float, float, float]]:
        """Intègre les vitesses entre ``t0`` et ``t1`` (trapèzes) → (dyaw, dpitch, droll).

        Renvoie None s'il n'y a pas de données exploitables (l'appelant retombe alors sur
        l'extrapolation linéaire). Les échantillons plus vieux que MAX_AGE_S sont ignorés.
        """
        if not (t1 > t0):
            return None
        with self._lock:
            if len(self._t) < 2:
                return None
            ts = list(self._t)
            ws = list(self._w)
        newest = ts[-1]
        cut = newest - self.MAX_AGE_S
        if ts[0] < cut:
            i = 0
            while i < len(ts) - 1 and ts[i] < cut:
                i += 1
            ts = ts[i:]
            ws = ws[i:]
        if newest < t0 - 0.05:            # plus aucune donnée récente
            return None

        def rate_at(t: float) -> tuple[float, float, float]:
            # dernier échantillon <= t, sinon le premier
            r = ws[0]
            for i in range(len(ts)):
                if ts[i] <= t:
                    r = ws[i]
                else:
                    break
            return r

        acc = [0.0, 0.0, 0.0]
        prev_t = t0
        prev_r = rate_at(t0)
        for k in range(len(ts)):
            tk = ts[k]
            if tk <= t0:
                continue
            if tk > t1:
                break
            cur = ws[k]
            dt = tk - prev_t
            for a in range(3):
                acc[a] += 0.5 * (prev_r[a] + cur[a]) * dt
            prev_t, prev_r = tk, cur
        if t1 > prev_t:
            end_r = rate_at(t1) if ts[-1] >= t1 else ws[-1]
            dt = t1 - prev_t
            for a in range(3):
                acc[a] += 0.5 * (prev_r[a] + end_r[a]) * dt
        return float(acc[0]), float(acc[1]), float(acc[2])


class GyroReader(threading.Thread):
    """Lit le port série (pyserial) et pousse les échantillons dans un GyroBuffer."""

    def __init__(self, port: str, baud: int, buf: GyroBuffer):
        super().__init__(daemon=True, name="PilotDeckGyro")
        self.port = str(port)
        self.baud = int(baud)
        self.buf = buf
        self.error = ""
        self._stop = threading.Event()

    def stop(self) -> None:
        self._stop.set()

    def run(self) -> None:  # pragma: no cover - matériel
        try:
            import serial  # type: ignore
        except Exception:
            self.error = "pyserial absent (pip install pyserial)"
            return
        try:
            ser = serial.Serial(self.port, self.baud, timeout=0.05)
        except Exception as exc:
            self.error = f"port {self.port} : {exc}"
            return
        try:
            while not self._stop.is_set():
                try:
                    raw = ser.readline()
                except Exception as exc:
                    self.error = f"lecture {self.port} : {exc}"
                    break
                if not raw:
                    continue
                rates = parse_gyro_line(raw.decode("ascii", "ignore"))
                if rates is not None:
                    self.buf.add(time.perf_counter(), rates)
        finally:
            try:
                ser.close()
            except Exception:
                pass


__all__ = ["parse_gyro_line", "GyroBuffer", "GyroReader"]
