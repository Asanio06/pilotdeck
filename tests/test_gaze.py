"""Calcul du regard depuis les landmarks d'iris (MediaPipe 478)."""

from types import SimpleNamespace

from pilotdeck.pose.landmarker import gaze_from_landmarks


def _landmarks(iris_r_x=0.35, iris_l_x=0.55, iris_y=0.445):
    lm = [SimpleNamespace(x=0.0, y=0.0) for _ in range(478)]
    # œil droit image (sujet) : outer 33 x=0.30, inner 133 x=0.40
    lm[33].x, lm[133].x, lm[468].x = 0.30, 0.40, iris_r_x
    # œil gauche image : inner 362 x=0.50, outer 263 x=0.60
    lm[362].x, lm[263].x, lm[473].x = 0.50, 0.60, iris_l_x
    # paupières : haut y=0.40, bas y=0.50
    lm[159].y = lm[386].y = 0.40
    lm[145].y = lm[374].y = 0.50
    lm[468].y = lm[473].y = iris_y
    return lm


def test_gaze_neutral_is_zero():
    gx, gy = gaze_from_landmarks(_landmarks())
    assert abs(gx) < 1e-6 and abs(gy) < 1e-6


def test_gaze_right_and_up_signs():
    gx, _ = gaze_from_landmarks(_landmarks(iris_r_x=0.38, iris_l_x=0.58))
    assert gx > 0.3                      # iris vers la droite de l'image
    gx, _ = gaze_from_landmarks(_landmarks(iris_r_x=0.32, iris_l_x=0.52))
    assert gx < -0.3
    _, gy = gaze_from_landmarks(_landmarks(iris_y=0.42))
    assert gy > 0.2                      # iris vers le haut (y diminue)
    _, gy = gaze_from_landmarks(_landmarks(iris_y=0.47))
    assert gy < -0.2


def test_gaze_degenerate_returns_none_or_clamped():
    lm = _landmarks()
    lm[33].x = lm[133].x                 # coin d'œil dégénéré
    g = gaze_from_landmarks(lm)
    assert g is None or -1.5 <= g[0] <= 1.5
    assert gaze_from_landmarks([]) is None
