"""Step 5 - Congestion (traffic level) aur ruki hui gaadi.

Do cheezein dekhte hain:
  1. kitni gaadiyan zone mein hain  (density)
  2. unmein se kitni KHADI hain    (motion)   <- sirf ginti kaafi nahi: 10 gaadiyan tez chalein to jam nahi hai
Khadi = gaadi ne pichhle 1 second mein apni box-height ke 12% se kam safar kiya (pixel mein, calibration nahi chahiye).
"""
import math
from collections import Counter, defaultdict

LEVELS = ["LOW", "MODERATE", "HIGH", "SEVERE"]
COLORS = {"LOW": (0, 200, 0), "MODERATE": (0, 215, 255), "HIGH": (0, 140, 255), "SEVERE": (0, 0, 255)}   # BGR


def level_for(count, still_ratio, thresholds, still_limit=0.6, flow_limit=0.25):
    """Level number (0..3). thresholds = (moderate, high, severe) = kitni gaadiyan.

    Motion dono taraf asar karta hai:
      - gaadiyan zyada par khadi kam (< 25%)  -> "busy par chal rahi": level MODERATE se upar nahi
      - 25% se 60% khadi                       -> HIGH se upar nahi
      - 60% ya zyada khadi (jam)               -> level upar (HIGH ya SEVERE)
    """
    moderate, high, severe = thresholds
    lvl = 3 if count >= severe else 2 if count >= high else 1 if count >= moderate else 0
    cap = 1 if still_ratio < flow_limit else 2 if still_ratio < still_limit else 3
    lvl = min(lvl, cap)
    if still_ratio >= still_limit:
        if count >= high:
            lvl = 3
        elif count >= moderate:
            lvl = max(lvl, 2)
    return lvl


class StillTracker:
    """Har gaadi kitni der se (lagbhag) ek hi jagah par hai."""

    def __init__(self, move_frac=0.12):
        self.move_frac = move_frac               # box-height ka itna hissa hile to 'chal rahi hai'
        self.anchor = {}                         # id -> (x, y, time)

    def update(self, tid, t, x, y, box_h):
        a = self.anchor.get(tid)
        if a is None or math.hypot(x - a[0], y - a[1]) > self.move_frac * max(box_h, 1):
            self.anchor[tid] = (x, y, t)
            return 0.0
        return t - a[2]

    def prune(self, alive_ids):
        for tid in [k for k in self.anchor if k not in alive_ids]:
            del self.anchor[tid]


class CongestionMeter:
    """Har `interval` second mein ek reading: average gaadiyan, khadi %, level. Group = 'ALL' ya 'L1', 'L2'..."""

    def __init__(self, thresholds=(6, 12, 18), lane_count=0, interval=1.0, ignore=()):
        self.interval = interval
        self.thresholds = {"ALL": tuple(thresholds)}
        lanes = [n for n in range(1, lane_count + 1) if n not in set(ignore)]   # ignore = plaza / doosri sadak wali lanes
        for n in lanes:                          # lane mein kam gaadiyan aati hain, isliye thresholds chhote
            self.thresholds[f"L{n}"] = tuple(max(2, round(x / len(lanes))) for x in thresholds)
        self.names = list(self.thresholds)
        self.rows = []                           # (time, group, avg_count, standing_pct, level_name)
        self.current = {g: (0, 0.0, 0.0) for g in self.names}      # level_no, avg_count, still_ratio
        self._reset(0.0)

    def _reset(self, t):
        self._start = t
        self._frames = 0
        self._count = Counter()
        self._still = Counter()

    def update(self, t, groups):
        """groups = {'ALL': [standing_flag, ...], 'L1': [...]} - is frame ki zone ki gaadiyan."""
        self._frames += 1
        for g in self.names:
            flags = groups.get(g, [])
            self._count[g] += len(flags)
            self._still[g] += sum(1 for f in flags if f)
        if t - self._start >= self.interval and self._frames:
            for g in self.names:
                avg = self._count[g] / self._frames
                ratio = self._still[g] / self._count[g] if self._count[g] else 0.0
                lvl = level_for(round(avg), ratio, self.thresholds[g])
                self.current[g] = (lvl, avg, ratio)
                self.rows.append((round(t, 2), g, round(avg, 1), round(100 * ratio), LEVELS[lvl]))
            self._reset(t)

    def level_no(self, group="ALL"):
        return self.current[group][0]

    def summary(self):
        """group -> {'avg_count', 'peak', 'pct': {level: % of time}}"""
        out = {}
        for g in self.names:
            rows = [r for r in self.rows if r[1] == g]
            if not rows:
                continue
            lv = Counter(r[4] for r in rows)
            out[g] = {"avg_count": round(sum(r[2] for r in rows) / len(rows), 1), "peak": max(r[2] for r in rows),
                      "avg_still": round(sum(r[3] for r in rows) / len(rows)),
                      "pct": {name: round(100 * lv[name] / len(rows)) for name in LEVELS}}
        return out
