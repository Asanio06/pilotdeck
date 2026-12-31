"""Machine d'état du suivi du visage : TRACKING -> UNCERTAIN -> LOST."""

from __future__ import annotations

from enum import Enum


class TrackingState(str, Enum):
    TRACKING = "tracking"
    UNCERTAIN = "uncertain"   # plus de visage depuis peu : on gèle la dernière pose
    LOST = "lost"             # perdu : on continue de geler, l'UI le signale


class TrackingFSM:
    """Horloge en secondes (time.perf_counter(), haute résolution sous Windows).

    - visage présent      -> TRACKING
    - absent <= hold_s    -> UNCERTAIN
    - absent >  lost_s    -> LOST
    """

    def __init__(self, hold_s: float = 0.30):
        self.hold_s = float(hold_s)
        self.state: TrackingState = TrackingState.LOST
        self._last_face: float | None = None
        self.last_event: str | None = None

    def reset(self) -> None:
        self.state = TrackingState.LOST
        self._last_face = None

    def update(self, has_face: bool, now: float) -> TrackingState:
        prev = self.state
        if has_face:
            self._last_face = now
            self.state = TrackingState.TRACKING
        elif self._last_face is None:
            self.state = TrackingState.LOST
        else:
            elapsed = now - self._last_face
            self.state = TrackingState.UNCERTAIN if elapsed <= self.hold_s else TrackingState.LOST

        if self.state is TrackingState.TRACKING and prev is not TrackingState.TRACKING:
            # re-acquisition (depuis UNCERTAIN ou LOST) : l'appelant peut lisser le raccord
            self.last_event = "regained"
        elif self.state is not TrackingState.TRACKING and prev is TrackingState.TRACKING:
            self.last_event = "lost"
        else:
            self.last_event = None
        return self.state


__all__ = ["TrackingState", "TrackingFSM"]
