"""Line ki sahi jagah dhoondo - bina YOLO chalaye.

    python preview_line.py --video videos\\traffic.mp4
Window mein slider hilao. 's' = value print + preview.jpg save, 'q' = band.
(Window na chale to:  python preview_line.py --video videos\\traffic.mp4 --line 0.55 --save-only)
"""
import argparse
import sys
from pathlib import Path

import cv2


def first_frame(video, at_sec=0.0):
    cap = cv2.VideoCapture(video)
    if not cap.isOpened():
        sys.exit(f"Video nahi khula: {video}")
    if at_sec:
        cap.set(cv2.CAP_PROP_POS_MSEC, at_sec * 1000)
    ok, frame = cap.read()
    cap.release()
    if not ok:
        sys.exit("Video se frame nahi padha ja saka")
    return frame


def draw_preview(frame, line_frac):
    img = frame.copy()
    h, w = img.shape[:2]
    y = int(h * line_frac)
    cv2.line(img, (0, y), (w, y), (0, 0, 255), 3)
    text = f"--line {line_frac:.2f}   (y = {y} px of {h})"
    cv2.putText(img, text, (16, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 0), 5)
    cv2.putText(img, text, (16, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", default="videos/traffic.mp4")
    ap.add_argument("--line", type=float, default=0.6)
    ap.add_argument("--at", type=float, default=5.0, help="video ke kis second ka frame dekhna hai (jahan gaadiyan hon)")
    ap.add_argument("--save-only", action="store_true")
    ap.add_argument("--out", default="outputs")
    a = ap.parse_args()
    frame = first_frame(a.video, a.at)
    out = Path(a.out)
    out.mkdir(exist_ok=True)
    if a.save_only:
        cv2.imwrite(str(out / "preview.jpg"), draw_preview(frame, a.line))
        print(f"Saved {out / 'preview.jpg'}  ->  use: --line {a.line:.2f}")
        return
    win = "Line preview (s = save, q = quit)"
    cv2.namedWindow(win, cv2.WINDOW_NORMAL)
    cv2.createTrackbar("line %", win, int(a.line * 100), 100, lambda v: None)
    while True:
        frac = cv2.getTrackbarPos("line %", win) / 100
        cv2.imshow(win, draw_preview(frame, frac))
        k = cv2.waitKey(30) & 0xFF
        if k == ord("s"):
            cv2.imwrite(str(out / "preview.jpg"), draw_preview(frame, frac))
            print(f"Is value ko use karo:  --line {frac:.2f}")
        elif k == ord("q"):
            break
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
