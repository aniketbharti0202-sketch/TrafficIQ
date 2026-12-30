"""Bade video se chhota test clip banao (aur chahe to chhota size).

    python trim_video.py --video C:\\Downloads\\highway.mp4 --start 0 --seconds 60
    python trim_video.py --video big.mp4 --seconds 60 --width 1280      (1280 pixel chaudai tak chhota)
Result: videos\\clip.mp4
"""
import argparse
import sys
from pathlib import Path

import cv2


def trim(video, start=0.0, seconds=60.0, width=0, out="videos/clip.mp4"):
    cap = cv2.VideoCapture(video)
    if not cap.isOpened():
        sys.exit(f"Video nahi khula: {video}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    scale = width / w if width and width < w else 1.0
    size = (int(w * scale) // 2 * 2, int(h * scale) // 2 * 2)
    cap.set(cv2.CAP_PROP_POS_MSEC, start * 1000)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(out, cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
    n, limit = 0, int(seconds * fps)
    while n < limit:
        ok, frame = cap.read()
        if not ok:
            break
        writer.write(cv2.resize(frame, size) if scale != 1.0 else frame)
        n += 1
    cap.release()
    writer.release()
    if n == 0:
        sys.exit("Koi frame nahi mila (start time video se bada to nahi?)")
    print(f"Saved {out}: {n} frames, {n / fps:.1f} sec, {size[0]}x{size[1]}")
    return n


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--start", type=float, default=0)
    ap.add_argument("--seconds", type=float, default=60)
    ap.add_argument("--width", type=int, default=0)
    ap.add_argument("--out", default="videos/clip.mp4")
    a = ap.parse_args()
    trim(a.video, a.start, a.seconds, a.width, a.out)
