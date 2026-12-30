"""Lane = do 'divider' lines ke beech ka hissa.

Divider ek seedhi line hai jo do points se bani hai (jaise sadak ke beech ki safed patti).
Points 0..1 ke fraction mein save hote hain, isliye video ka size badle tab bhi chalta hai.
N dividers = N+1 lanes (left se right: Lane 1, Lane 2, ...).
"""
import json
from pathlib import Path

import cv2


class LaneSet:
    def __init__(self, dividers):
        cleaned = []
        for a, b in dividers:
            (x1, y1), (x2, y2) = a, b
            if abs(y2 - y1) < 0.05:
                raise ValueError("Divider bahut aadi (horizontal) hai. Lane ki line upar-neeche wali honi chahiye.")
            cleaned.append(((float(x1), float(y1)), (float(x2), float(y2))))
        self.dividers = sorted(cleaned, key=lambda d: self._x_at(d, 0.5))     # left se right

    @staticmethod
    def _x_at(d, y):
        """Divider line ka x, jab height = y ho (line ko aage-peeche badha kar)."""
        (x1, y1), (x2, y2) = d
        return x1 + (x2 - x1) * (y - y1) / (y2 - y1)

    @property
    def n_lanes(self):
        return len(self.dividers) + 1

    def lane_of(self, x_frac, y_frac):
        """Point kis lane mein hai? (1 se shuru)"""
        return 1 + sum(1 for d in self.dividers if self._x_at(d, y_frac) < x_frac)

    def draw(self, frame):
        h, w = frame.shape[:2]
        for i, d in enumerate(self.dividers, 1):
            p0 = (int(self._x_at(d, 0.0) * w), 0)
            p1 = (int(self._x_at(d, 1.0) * w), h - 1)
            cv2.line(frame, p0, p1, (0, 255, 255), 2)
        for lane in range(1, self.n_lanes + 1):          # lane ka naam neeche likho
            xs = []
            for k in (lane - 2, lane - 1):
                xs.append(self._x_at(self.dividers[k], 0.9) if 0 <= k < len(self.dividers) else (0.0 if k < 0 else 1.0))
            cv2.putText(frame, f"L{lane}", (int((sum(xs) / 2) * w) - 14, int(h * 0.92)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)


def save(path, dividers):
    Path(path).write_text(json.dumps({"dividers": [[list(a), list(b)] for a, b in dividers]}, indent=2), encoding="utf-8")


def load(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return LaneSet([(tuple(a), tuple(b)) for a, b in data["dividers"]])
