"""Lanes ki lines mouse se banao.

    python lane_setup.py --video videos\\traffic.mp4 --at 5
Window mein: har divider ke liye 2 click (line ka upar wala point, phir neeche wala point).
  z = last click undo,  s = save (lanes.json),  q = bina save band
Window na khule to:  python lane_setup.py --video videos\\traffic.mp4 --dividers "0.40,0,0.30,1;0.60,0,0.70,1"
(har divider = x1,y1,x2,y2 ; dividers ';' se alag)
"""
import argparse
import sys

import cv2

import lanes
from preview_line import first_frame


def parse_dividers(text):
    out = []
    for part in text.split(";"):
        v = [float(x) for x in part.split(",")]
        if len(v) != 4:
            raise ValueError("Har divider ke 4 number chahiye: x1,y1,x2,y2")
        out.append(((v[0], v[1]), (v[2], v[3])))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", default="videos/traffic.mp4")
    ap.add_argument("--at", type=float, default=5.0)
    ap.add_argument("--out", default="lanes.json")
    ap.add_argument("--dividers", help="bina window ke: 'x1,y1,x2,y2;x1,y1,x2,y2'")
    a = ap.parse_args()
    frame = first_frame(a.video, a.at)
    h, w = frame.shape[:2]

    if a.dividers:
        try:
            divs = parse_dividers(a.dividers)
            lanes.LaneSet(divs)
        except ValueError as exc:
            sys.exit(f"Galat divider: {exc}")
        lanes.save(a.out, divs)
        print(f"Saved {a.out} ({len(divs) + 1} lanes)")
        return

    points = []

    def on_mouse(event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN:
            points.append((x / w, y / h))

    def render():
        img = frame.copy()
        pairs = [(points[i], points[i + 1]) for i in range(0, len(points) - 1, 2)]
        try:
            if pairs:
                lanes.LaneSet(pairs).draw(img)
        except ValueError:
            pass
        if len(points) % 2:
            px, py = int(points[-1][0] * w), int(points[-1][1] * h)
            cv2.circle(img, (px, py), 6, (0, 0, 255), -1)
        msg = f"dividers: {len(pairs)}  -> lanes: {len(pairs) + 1} | click, z=undo, s=save, q=quit"
        cv2.putText(img, msg, (12, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 4)
        cv2.putText(img, msg, (12, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        return img

    win = "Lane setup"
    cv2.namedWindow(win, cv2.WINDOW_NORMAL)
    cv2.setMouseCallback(win, on_mouse)
    while True:
        cv2.imshow(win, render())
        k = cv2.waitKey(30) & 0xFF
        if k == ord("z") and points:
            points.pop()
        elif k == ord("s"):
            if len(points) < 2 or len(points) % 2:
                print("Pehle kam se kam ek divider poora karo (2 click).")
                continue
            pairs = [(points[i], points[i + 1]) for i in range(0, len(points) - 1, 2)]
            try:
                lanes.LaneSet(pairs)
            except ValueError as exc:
                print(exc)
                continue
            lanes.save(a.out, pairs)
            print(f"Saved {a.out}. Ab chalao:  python traffic_counter.py --lanes {a.out}")
            break
        elif k == ord("q"):
            break
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
