"""Speed (km/h) - Step 4.

Idea (simple): camera tirchha dekhta hai, isliye door ki gaadi kam pixel chalti hai, paas ki zyada.
Isliye pixel ko seedha km/h nahi banate. Hum sadak par ek ASLI rectangle (jiski chaudai aur lambai
metre mein pata ho) ke 4 corner image par mark karte hain. OpenCV in 4 points se ek "nakshe ka formula"
(homography) banata hai jo image ke har point ko sadak ke metre mein badal deta hai.
Phir:  speed = (metre jo gaadi chali) / (second)  x 3.6

Gaadi ka "sadak se touch karne wala point" = box ka neeche-beech (bottom centre).
Speed sirf us rectangle ke ANDAR naapi jati hai. Result APPROXIMATE hai (naap ki galti seedhi speed ki galti banti hai).
"""
import json
import math
import statistics
from collections import deque
from pathlib import Path

import cv2
import numpy as np


def save(path, points, width_m, length_m):
    Path(path).write_text(json.dumps({"points": [list(p) for p in points], "width_m": width_m, "length_m": length_m}, indent=2),
                          encoding="utf-8")


def validate_points(points, w=1000, h=1000):
    """4 points TL, TR, BR, BL order mein, aur ek seedhe (convex) chaukor jaise hone chahiye."""
    if len(points) != 4:
        raise ValueError("Exactly 4 points chahiye.")
    pts = np.array([[p[0] * w, p[1] * h] for p in points], dtype=np.float32).reshape(-1, 1, 2)
    if not cv2.isContourConvex(pts.astype(np.int32)) or cv2.contourArea(pts) < 0.01 * w * h:
        raise ValueError("Points ka order galat hai ya rectangle bahut chhota hai. Order: upar-left, upar-right, "
                         "neeche-right, neeche-left.")


class SpeedEstimator:
    WINDOW_S = 0.8          # pichhle 0.8 second tak ke points dekho (jo rectangle ke andar the)
    MIN_SPAN_S = 0.2        # kam se kam itni der rectangle ke andar rehna chahiye
    MAX_KMH = 250           # isse zyada = tracking ki galti, ignore

    def __init__(self, points, width_m, length_m, frame_w, frame_h):
        validate_points(points)
        if width_m <= 0 or length_m <= 0:
            raise ValueError("Width aur length positive honi chahiye.")
        src = np.float32([[p[0] * frame_w, p[1] * frame_h] for p in points])
        dst = np.float32([[0, 0], [width_m, 0], [width_m, length_m], [0, length_m]])
        self.M = cv2.getPerspectiveTransform(src, dst)
        self.quad = src.reshape(-1, 1, 2)
        self.history = {}       # id -> deque[(t, x, y)]
        self.speeds = {}        # id -> deque of last 5 readings
        self.latest = {}

    @classmethod
    def from_file(cls, path, frame_w, frame_h):
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls([tuple(p) for p in d["points"]], float(d["width_m"]), float(d["length_m"]), frame_w, frame_h)

    def inside(self, x, y):
        return cv2.pointPolygonTest(self.quad, (float(x), float(y)), False) >= 0

    def to_world(self, x, y):
        out = cv2.perspectiveTransform(np.float32([[[x, y]]]), self.M)[0][0]
        return float(out[0]), float(out[1])

    def update(self, track_id, t, x, y):
        """Gaadi ki nayi position do. Smoothed km/h milti hai (ya None agar abhi naap nahi sakte)."""
        hist = self.history.setdefault(track_id, deque(maxlen=300))
        hist.append((t, x, y))
        if not self.inside(x, y):
            return None
        # Pichhle WINDOW_S second ke wo points jab gaadi lagataar rectangle ke ANDAR thi; sabse purana lo.
        # (Pehle code fixed 0.8 sec maangta tha, isse tez gaadiyan chhoti rectangle mein kabhi naapi hi nahi jati thi.)
        past = None
        for p in reversed(hist):
            if t - p[0] > self.WINDOW_S or not self.inside(p[1], p[2]):
                break
            past = p
        if past is None or (t - past[0]) < self.MIN_SPAN_S:
            return None
        x0, y0 = self.to_world(past[1], past[2])
        x1, y1 = self.to_world(x, y)
        kmh = math.hypot(x1 - x0, y1 - y0) / (t - past[0]) * 3.6
        if kmh > self.MAX_KMH:
            return None
        dq = self.speeds.setdefault(track_id, deque(maxlen=5))
        dq.append(kmh)
        self.latest[track_id] = statistics.median(dq)       # last 5 ka median: ek frame ki jitter hat jati hai
        return self.latest[track_id]

    def prune(self, now, keep_s=5.0):
        """Purani (gayab) gaadiyon ki memory saaf karo."""
        for tid in [k for k, h in self.history.items() if now - h[-1][0] > keep_s]:
            self.history.pop(tid, None)
            self.speeds.pop(tid, None)
            self.latest.pop(tid, None)

    def draw(self, frame):
        cv2.polylines(frame, [self.quad.astype(np.int32)], True, (255, 0, 255), 2)
