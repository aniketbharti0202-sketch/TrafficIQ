"""Gaadi ki ASLI speed video se naapo (frame-by-frame), phir program ki speed se compare karo.

Tareeka (gaadi ki apni lambai ka istemal):
  1. Ek car chuno. Uska FRONT (aage ka bumper) sadak ke kisi nishaan par rok kar 'm' dabao  (mark 1)
  2. Frame-frame aage badho jab tak car ka PICHHLA bumper usi nishaan par na pahunch jaye
     (matlab car ne apni lambai jitna safar kar liya). Phir 'm' dabao (mark 2)
  3. Terminal mein speed print hogi:  speed = lambai(m) / time(s) x 3.6

    python measure_speed.py --video videos\\traffic.mp4 --start 5 --distance 4.2
    python measure_speed.py --video outputs\\result.mp4 --start 5      <- isme program ki km/h box par likhi dikhti hai

Keys:  d = 1 frame aage | a = 1 frame peeche | w = 10 frame aage | s = 10 frame peeche
       m = mark | c = marks hatao | q = band
--distance: car ki lambai (metre). Hatchback ~3.8-4.0, sedan ~4.4-4.6, SUV ~4.5. Andaza hai, isliye +-10% galti normal hai.
"""
import argparse
import sys

import cv2


def speed_from_marks(frame1, frame2, fps, distance_m):
    """Do frame numbers + fps + doori -> km/h."""
    if frame2 <= frame1:
        raise ValueError("Mark 2 mark 1 ke BAAD ka frame hona chahiye.")
    seconds = (frame2 - frame1) / fps
    return distance_m / seconds * 3.6, seconds


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", default="videos/traffic.mp4")
    ap.add_argument("--start", type=float, default=0.0, help="video ke kis second se shuru")
    ap.add_argument("--distance", type=float, default=4.2, help="gaadi ki lambai metre mein")
    a = ap.parse_args()
    cap = cv2.VideoCapture(a.video)
    if not cap.isOpened():
        sys.exit(f"Video nahi khula: {a.video}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    pos = int(a.start * fps)
    marks, results = [], []
    win = "Speed naap (d/a = frame, m = mark, q = quit)"
    cv2.namedWindow(win, cv2.WINDOW_NORMAL)
    while True:
        cap.set(cv2.CAP_PROP_POS_FRAMES, pos)
        ok, frame = cap.read()
        if not ok:
            pos = max(pos - 1, 0)
            continue
        text = f"frame {pos}  time {pos / fps:.2f}s  marks {len(marks)}/2   distance {a.distance} m"
        cv2.putText(frame, text, (14, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 0), 5)
        cv2.putText(frame, text, (14, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 255), 2)
        if results:
            last = f"last: {results[-1]:.1f} km/h"
            cv2.putText(frame, last, (14, 72), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 0), 5)
            cv2.putText(frame, last, (14, 72), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)
        cv2.imshow(win, frame)
        k = cv2.waitKey(0) & 0xFF
        if k == ord("d"):
            pos = min(pos + 1, max(total - 1, 0))
        elif k == ord("a"):
            pos = max(pos - 1, 0)
        elif k == ord("w"):
            pos = min(pos + 10, max(total - 1, 0))
        elif k == ord("s"):
            pos = max(pos - 10, 0)
        elif k == ord("c"):
            marks.clear()
        elif k == ord("m"):
            marks.append(pos)
            print(f"mark {len(marks)} at frame {pos} (t = {pos / fps:.2f}s)")
            if len(marks) == 2:
                try:
                    kmh, sec = speed_from_marks(marks[0], marks[1], fps, a.distance)
                    results.append(kmh)
                    print(f"  -> {a.distance} m in {sec:.2f} s  =  {kmh:.1f} km/h   (ye aapki naapi hui ASLI speed)")
                except ValueError as exc:
                    print(" ", exc)
                marks.clear()
        elif k == ord("q"):
            break
    cap.release()
    cv2.destroyAllWindows()
    if results:
        print("\nSaari naapi hui speeds (km/h):", ", ".join(f"{r:.1f}" for r in results))


if __name__ == "__main__":
    main()
