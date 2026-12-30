"""Speed ke liye calibration: sadak par ek asli rectangle mark karo.

    python calibrate.py --video videos\\traffic.mp4 --at 5 --width 3.5 --length 8
--width  = rectangle ki chaudai (sadak ke ADDE direction mein), metre mein
--length = rectangle ki lambai (gaadi ke chalne ki direction mein), metre mein

Window mein 4 click, is order mein:  1 upar-left, 2 upar-right, 3 neeche-right, 4 neeche-left
(upar = camera se door wala kinara).  z = undo, s = save (calibration.json), q = quit
Window na khule to:  python calibrate.py --width 3.5 --length 8 --points "0.4,0.5;0.6,0.5;0.7,0.9;0.3,0.9"
"""
import argparse
import sys

import cv2
import numpy as np

import speed
from preview_line import first_frame


def parse_points(text):
    pts = []
    for part in text.split(";"):
        x, y = [float(v) for v in part.split(",")]
        pts.append((x, y))
    return pts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", default="videos/traffic.mp4")
    ap.add_argument("--at", type=float, default=5.0)
    ap.add_argument("--width", type=float, required=True, help="rectangle ki chaudai (metre)")
    ap.add_argument("--length", type=float, required=True, help="rectangle ki lambai (metre)")
    ap.add_argument("--out", default="calibration.json")
    ap.add_argument("--points", help="bina window ke: 'x,y;x,y;x,y;x,y' (0 se 1)")
    a = ap.parse_args()

    if a.points:
        try:
            pts = parse_points(a.points)
            speed.validate_points(pts)
        except ValueError as exc:
            sys.exit(f"Galat points: {exc}")
        speed.save(a.out, pts, a.width, a.length)
        print(f"Saved {a.out}")
        return

    frame = first_frame(a.video, a.at)
    h, w = frame.shape[:2]
    points = []

    def on_mouse(event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN and len(points) < 4:
            points.append((x / w, y / h))

    def render():
        img = frame.copy()
        for i, (px, py) in enumerate(points, 1):
            cv2.circle(img, (int(px * w), int(py * h)), 6, (0, 0, 255), -1)
            cv2.putText(img, str(i), (int(px * w) + 8, int(py * h) - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 255), 2)
        if len(points) > 1:
            cv2.polylines(img, [np.array([[p[0] * w, p[1] * h] for p in points], np.int32)], len(points) == 4, (255, 0, 255), 2)
        msg = f"click {len(points)}/4  (1 upar-left, 2 upar-right, 3 neeche-right, 4 neeche-left) | z undo, s save, q quit"
        cv2.putText(img, msg, (12, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 4)
        cv2.putText(img, msg, (12, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        return img

    win = "Speed calibration"
    cv2.namedWindow(win, cv2.WINDOW_NORMAL)
    cv2.setMouseCallback(win, on_mouse)
    while True:
        cv2.imshow(win, render())
        k = cv2.waitKey(30) & 0xFF
        if k == ord("z") and points:
            points.pop()
        elif k == ord("s"):
            try:
                speed.validate_points(points)
            except ValueError as exc:
                print(exc)
                continue
            speed.save(a.out, points, a.width, a.length)
            print(f"Saved {a.out}. Ab chalao:  python traffic_counter.py --calib {a.out}")
            break
        elif k == ord("q"):
            break
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
