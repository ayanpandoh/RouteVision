import cv2, numpy as np
from routevision.camera_motion import estimate_drift

PER_FRAME, N = 3, 40


def write_clip(path, shift_per_frame):
    rng = np.random.RandomState(0)
    base = cv2.GaussianBlur((rng.rand(540, 1920) * 255).astype(np.uint8), (0, 0), 5)
    base = cv2.normalize(base, None, 0, 255, cv2.NORM_MINMAX)
    vw = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 30, (960, 540))
    for i in range(N):
        x = int(i * shift_per_frame)
        vw.write(cv2.cvtColor(base[:, x:x + 960].copy(), cv2.COLOR_GRAY2BGR))
    vw.release()


def test_static_clip_is_fixed(tmp_path):
    write_clip(tmp_path / "s.mp4", 0)
    assert estimate_drift(str(tmp_path / "s.mp4"), step=2)["is_fixed"]


def test_panning_clip_detected_with_roughly_right_magnitude(tmp_path):
    write_clip(tmp_path / "p.mp4", PER_FRAME)
    d = estimate_drift(str(tmp_path / "p.mp4"), step=2)
    true_span = PER_FRAME * (N - 1)
    assert not d["is_fixed"]
    assert 0.8 * true_span < d["span_x_px"] < 1.2 * true_span   # within 20% of the known pan
