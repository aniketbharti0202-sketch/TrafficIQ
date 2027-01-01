"""
TrafficIQ v2 - Step 1: gaadi counting  (YOLO26 + ByteTrack + GPU)

Ye script 4 kaam karti hai:
  1. DETECT : YOLO har frame mein gaadiyan dhoondta hai (car, motorcycle, bus, truck)
  2. TRACK  : ByteTrack har gaadi ko ek ID deta hai (frames ke beech wahi gaadi pehchanta hai)
  3. COUNT  : jab gaadi ka center laal line cross kare -> count +1 (upar ya neeche, alag-alag)
  4. SAVE   : annotated video + events.csv outputs/ folder mein

Chalane ka tareeka:   python traffic_counter.py --video videos\\traffic.mp4
"""
import argparse
import csv
import json
import os
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import cv2

import lanes as lanemod
import speed as speedmod
import congestion as cong

# COCO dataset ke class numbers (YOLO26 ke pretrained model mein bhi yahi hain)
VEHICLE_CLASSES = {2: "car", 3: "motorcycle", 5: "bus", 7: "truck"}


class LineCounter:
    """Ek horizontal line. Gaadi ka center line ke ek side se doosre side jaye to count."""

    def __init__(self, line_y):
        self.line_y = line_y
        self.last_y = {}                       # har ID ki pichhli y position
        self.counted = set()                   # jo ID gin chuke (dobara nahi ginte)
        self.class_votes = {}                  # har ID ko kaunsi class kitni baar dikhi
        self.counts = {"down": Counter(), "up": Counter()}
        self.lane_counts = defaultdict(Counter)      # (lane, direction) -> {class: count}

    def update(self, track_id, class_name, center_y, lane=1):
        """Cross hui to 'down' ya 'up' return karta hai, warna None."""
        self.class_votes.setdefault(track_id, Counter())[class_name] += 1
        prev = self.last_y.get(track_id)
        self.last_y[track_id] = center_y
        if prev is None or track_id in self.counted:
            return None
        if prev < self.line_y <= center_y:
            direction = "down"                 # upar se neeche gayi
        elif prev > self.line_y >= center_y:
            direction = "up"                   # neeche se upar gayi
        else:
            return None
        self.counted.add(track_id)
        # class ka "vote": jo class sabse zyada baar dikhi wahi final (ek frame ki galti se bachne ke liye)
        final_class = self.class_votes[track_id].most_common(1)[0][0]
        self.counts[direction][final_class] += 1
        self.lane_counts[(lane, direction)][final_class] += 1
        return direction, final_class

    def total(self):
        return sum(self.counts["down"].values()) + sum(self.counts["up"].values())


def choose_device(wanted):
    """'auto' = GPU mile to GPU, warna CPU (dheema)."""
    if wanted != "auto":
        return wanted
    import torch
    if torch.cuda.is_available():
        return 0
    print("WARNING: GPU nahi mili, CPU par chalega (bahut dheema). 'python check_gpu.py' chalao.")
    return "cpu"


def load_model(name):
    from ultralytics import YOLO
    try:
        return YOLO(name)                      # pehli baar internet se weights download karta hai
    except Exception as exc:
        sys.exit(f"Model '{name}' load nahi hua: {exc}\n"
                 "-> 'pip install -U ultralytics' chalao (YOLO26 ke liye naya version chahiye) aur internet check karo.")


def zone_summary(zone_speeds, zone_class, zone_times, min_readings=5):
    """Har gaadi ki speed = rectangle ke andar ki sab readings ka MEDIAN. -> list of dict (time ke hisaab se)."""
    rows = []
    for tid, vals in zone_speeds.items():
        if len(vals) < min_readings:
            continue
        srt = sorted(vals)
        med = srt[len(srt) // 2] if len(srt) % 2 else (srt[len(srt) // 2 - 1] + srt[len(srt) // 2]) / 2
        t0, t1 = zone_times[tid]
        rows.append({"track_id": tid, "vehicle": zone_class[tid].most_common(1)[0][0], "median_kmh": round(med, 1),
                     "max_kmh": round(max(vals), 1), "readings": len(vals), "first_t": round(t0, 2), "last_t": round(t1, 2)})
    return sorted(rows, key=lambda r: r["first_t"])


def draw_congestion(frame, meter, zone_y):
    """Upar-right mein traffic level; zone ki start line (cyan)."""
    h, w = frame.shape[:2]
    cv2.line(frame, (0, zone_y), (w, zone_y), (255, 255, 0), 1)
    cv2.putText(frame, "zone start", (w - 130, zone_y - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 0), 1)
    y = 32
    for g in meter.names:
        lvl, avg, ratio = meter.current[g]
        name = cong.LEVELS[lvl]
        text = f"{'Traffic' if g == 'ALL' else g}: {name}  ({avg:.0f} gaadi, {100 * ratio:.0f}% khadi)"
        cv2.putText(frame, text, (w - 470, y), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 0, 0), 4)
        cv2.putText(frame, text, (w - 470, y), cv2.FONT_HERSHEY_SIMPLEX, 0.65, cong.COLORS[name], 2)
        y += 26


def draw(frame, counter, line_y, fps, lane_set=None):
    h, w = frame.shape[:2]
    cv2.line(frame, (0, line_y), (w, line_y), (0, 0, 255), 3)
    down, up = counter.counts["down"], counter.counts["up"]
    lines = [f"Total: {counter.total()}   (neeche: {sum(down.values())}  upar: {sum(up.values())})"]
    for cls in VEHICLE_CLASSES.values():
        lines.append(f"{cls}: down {down[cls]} | up {up[cls]}")
    if lane_set:
        for ln in range(1, lane_set.n_lanes + 1):
            n = sum(counter.lane_counts[(ln, d)].total() for d in ("down", "up"))
            lines.append(f"Lane {ln}: {n}")
    lines.append(f"FPS: {fps:.1f}")
    for i, text in enumerate(lines):
        y = 32 + i * 28
        cv2.putText(frame, text, (16, y), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 4)
        cv2.putText(frame, text, (16, y), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)


def write_json_atomic(path, data):
    """Pehle temp file mein likho, phir badlo: website kabhi aadhi file nahi padhegi."""
    tmp = str(path) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f)
    os.replace(tmp, path)


def run(args, model=None):
    lane_set = None
    if args.lanes:
        try:
            lane_set = lanemod.load(args.lanes)
        except (OSError, ValueError, KeyError) as exc:
            sys.exit(f"Lanes file nahi padhi ja saki ({args.lanes}): {exc}\n-> pehle: python lane_setup.py --video ...")
    cap = cv2.VideoCapture(args.video)
    if not cap.isOpened():
        sys.exit(f"Video nahi khula: {args.video}\n-> path check karo (videos folder mein file rakhi hai?)")
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    src_fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)

    device = choose_device(args.device)
    use_half = device != "cpu"                 # FP16 = GPU par tez + kam memory
    if model is None:
        model = load_model(args.model)
    print(f"Video {w}x{h} @ {src_fps:.0f} fps | model={args.model} | device={device} | imgsz={args.imgsz} | half={use_half}")

    speed_est = None
    if args.calib:
        try:
            speed_est = speedmod.SpeedEstimator.from_file(args.calib, w, h)
        except (OSError, ValueError, KeyError) as exc:
            sys.exit(f"Calibration file nahi padhi ja saki ({args.calib}): {exc}\n-> pehle: python calibrate.py --width 3.5 --length 8")
    speeds_at_count = []                       # (class, km/h) jab gaadi line cross kare
    use_cong = args.congestion
    use_still = args.congestion or args.stopped_seconds > 0
    still_tracker = cong.StillTracker() if use_still else None
    try:
        cong_thresholds = tuple(int(x) for x in args.cong_levels.split(","))
        assert len(cong_thresholds) == 3 and cong_thresholds[0] < cong_thresholds[1] < cong_thresholds[2]
    except (ValueError, AssertionError):
        sys.exit("--cong-levels aisa dena: 6,12,18  (teen badhte hue numbers: MODERATE, HIGH, SEVERE kitni gaadiyon par)")
    try:
        ignore_lanes = {int(x) for x in args.ignore_lanes.split(",") if x.strip()}
    except ValueError:
        sys.exit("--ignore-lanes aisa dena: 1,5  (lane numbers, comma se alag)")
    meter = (cong.CongestionMeter(cong_thresholds, lane_set.n_lanes if lane_set else 0, ignore=ignore_lanes)
             if use_cong else None)
    zone_y = int(h * args.zone_top)
    stopped_ids, stopped_rows, stopped_reason = set(), [], {}
    zone_speeds = defaultdict(list)            # id -> rectangle ke andar ki saari readings
    zone_class = defaultdict(Counter)
    zone_times = {}
    line_y = int(h * args.line)                # line ki position video height ka fraction (resolution se independent)
    counter = LineCounter(line_y)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(str(out_dir / "result.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), src_fps, (w, h))
    crops_dir = out_dir / "counted"
    if args.save_crops:                         # har counted gaadi ki chhoti photo: baad mein aankh se check kar sakte ho
        crops_dir.mkdir(exist_ok=True)
        for old in crops_dir.glob("*.jpg"):
            old.unlink()
    csv_file = open(out_dir / "events.csv", "w", newline="", encoding="utf-8")
    events = csv.writer(csv_file)
    events.writerow(["video_time_sec", "track_id", "vehicle", "direction", "lane", "speed_kmh"])

    frame_no, fps, t_prev = 0, 0.0, time.time()
    t_start = time.time()
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            frame_no += 1
            if args.max_seconds and frame_no / src_fps > args.max_seconds:
                break                           # chhota test clip: sirf shuru ke N second
            clean = frame.copy() if args.save_crops else None
            t_video = frame_no / src_fps
            frame_groups = {g: [] for g in meter.names} if meter else {}
            alive_ids = set()
            result = model.track(frame, persist=True, tracker="bytetrack.yaml", conf=args.conf, imgsz=args.imgsz,
                                 classes=list(VEHICLE_CLASSES), device=device, half=use_half, verbose=False)[0]
            boxes = result.boxes
            if boxes is not None and boxes.id is not None:      # id None = abhi koi gaadi track nahi hui
                ids = boxes.id.int().cpu().tolist()
                classes = boxes.cls.int().cpu().tolist()
                xyxy = boxes.xyxy.cpu().numpy()
                for tid, cid, (x1, y1, x2, y2) in zip(ids, classes, xyxy):
                    name = VEHICLE_CLASSES.get(cid)
                    if name is None:
                        continue
                    cy = int((y1 + y2) / 2)
                    cx = (x1 + x2) / 2
                    lane = lane_set.lane_of(cx / w, cy / h) if lane_set else 1
                    kmh = speed_est.update(tid, frame_no / src_fps, cx, y2) if speed_est else None
                    if kmh is not None:
                        zone_speeds[tid].append(kmh)
                        zone_class[tid][name] += 1
                        zone_times.setdefault(tid, [frame_no / src_fps, 0])[1] = frame_no / src_fps
                    still = 0.0
                    zl = 0
                    if still_tracker:
                        alive_ids.add(tid)
                        still = still_tracker.update(tid, t_video, cx, y2, y2 - y1)
                        zl = lane_set.lane_of(cx / w, y2 / h) if lane_set else 0
                        if meter and y2 >= zone_y:                  # zone ke andar ki gaadiyan
                            standing = still >= 1.0
                            if zl not in ignore_lanes:                 # plaza / doosri sadak ko congestion mein mat gino
                                frame_groups["ALL"].append(standing)
                                if lane_set:
                                    frame_groups[f"L{zl}"].append(standing)
                        if (args.stopped_seconds and still >= args.stopped_seconds and tid not in stopped_ids
                                and zl not in ignore_lanes):          # ignore ki hui lane (plaza / doosri sadak) ki gaadi report nahi
                            stopped_ids.add(tid)
                            reason = "QUEUE" if (meter and meter.level_no("ALL") >= 2) else "STOPPED"
                            lane_no = zl or 1
                            stopped_rows.append([round(t_video, 2), tid, name, lane_no, round(still, 1), reason])
                            stopped_reason[tid] = reason
                    hit = counter.update(tid, name, cy, lane)
                    if hit:
                        events.writerow([round(frame_no / src_fps, 2), tid, hit[1], hit[0], lane,
                                         round(kmh, 1) if kmh is not None else ""])
                        if kmh is not None:
                            speeds_at_count.append((hit[1], kmh))
                        if clean is not None:
                            crop = clean[max(int(y1), 0):int(y2), max(int(x1), 0):int(x2)]
                            if crop.size:
                                cv2.imwrite(str(crops_dir / f"{frame_no:06d}_L{lane}_{hit[0]}_{hit[1]}_id{tid}.jpg"), crop)
                    too_fast = kmh is not None and args.speed_limit and kmh > args.speed_limit
                    color = (0, 0, 255) if too_fast else (0, 255, 0)
                    label = f"{name} #{tid}" + (f" {kmh:.0f}km/h" if kmh is not None else "")
                    if args.stopped_seconds and tid in stopped_reason and still >= args.stopped_seconds:
                        reason = stopped_reason[tid]
                        color = (0, 215, 255) if reason == "QUEUE" else (0, 140, 255)
                        label = f"{reason} {still:.0f}s"
                    cv2.rectangle(frame, (int(x1), int(y1)), (int(x2), int(y2)), color, 2)
                    cv2.putText(frame, label, (int(x1), max(int(y1) - 8, 18)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2)
            if meter:
                meter.update(t_video, frame_groups)
            if still_tracker and frame_no % 250 == 0:
                still_tracker.prune(alive_ids)
            now = time.time()
            fps = 0.9 * fps + 0.1 / max(now - t_prev, 1e-6) if fps else 1 / max(now - t_prev, 1e-6)
            t_prev = now
            if meter:
                draw_congestion(frame, meter, zone_y)
            if speed_est:
                speed_est.draw(frame)
                if frame_no % 250 == 0:
                    speed_est.prune(frame_no / src_fps)
            if lane_set:
                lane_set.draw(frame)
            draw(frame, counter, line_y, fps, lane_set)
            writer.write(frame)
            if args.show:
                cv2.imshow("TrafficIQ v2 (q = band karo)", frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
            if args.progress_file and frame_no % 25 == 0:
                write_json_atomic(args.progress_file, {
                    "frame": frame_no,
                    "total": total_frames,
                    "fps": round(fps, 1)
                })
            if frame_no % 100 == 0:
                print(f"  frame {frame_no}/{total_frames or '?'}  FPS {fps:.1f}  counted {counter.total()}")
    finally:
        cap.release()
        writer.release()
        csv_file.close()
        cv2.destroyAllWindows()

    print("\n=== FINAL COUNT ===")
    for direction in ("down", "up"):
        print(f"{direction:>5}: {dict(counter.counts[direction])}  (total {sum(counter.counts[direction].values())})")
    if lane_set:
        print("\n=== LANE-WISE ===")
        total = max(counter.total(), 1)
        for ln in range(1, lane_set.n_lanes + 1):
            d, u = counter.lane_counts[(ln, "down")].total(), counter.lane_counts[(ln, "up")].total()
            print(f"Lane {ln}: down {d:>4} | up {u:>4} | total {d + u:>4}  ({100 * (d + u) / total:.0f}% of traffic)")
    if speed_est:
        rows = zone_summary(zone_speeds, zone_class, zone_times)
        print("\n=== SPEED PER VEHICLE (approximate) ===")
        if rows:
            print(f"{'id':>6} {'type':<11}{'speed km/h':>11}{'max':>7}{'readings':>9}   time in zone (sec)")
            for r in rows[:40]:
                print(f"{r['track_id']:>6} {r['vehicle']:<11}{r['median_kmh']:>11}{r['max_kmh']:>7}{r['readings']:>9}   {r['first_t']} - {r['last_t']}")
            vals = [r["median_kmh"] for r in rows]
            print(f"\n{len(rows)} gaadiyon ki speed naapi gayi (rectangle ke andar se guzri) | average {sum(vals) / len(vals):.0f} | "
                  f"slowest {min(vals):.0f} | fastest {max(vals):.0f} km/h")
            with open(out_dir / "speeds.csv", "w", newline="", encoding="utf-8") as f:
                w_ = csv.DictWriter(f, fieldnames=list(rows[0]))
                w_.writeheader()
                w_.writerows(rows)
        else:
            print("Koi gaadi rectangle ke andar kam se kam thodi der nahi rahi. Rectangle ko aisi jagah rakho jahan gaadiyan guzarti hain.")
        print("NOTE: ye speed sirf andaza hai. Asli speed se compare karo (measure_speed.py + check_speed.py).")
    if meter:
        print("\n=== CONGESTION (traffic level) ===")
        for g, d in meter.summary().items():
            share = " | ".join(f"{n} {d['pct'][n]}%" for n in cong.LEVELS if d["pct"][n])
            print(f"{'Poori sadak' if g == 'ALL' else g:<12} average {d['avg_count']} gaadi, {d['avg_still']}% khadi, peak {d['peak']} | samay: {share}")
        with open(out_dir / "congestion.csv", "w", newline="", encoding="utf-8") as f:
            wr = csv.writer(f)
            wr.writerow(["video_time_sec", "group", "avg_vehicles", "standing_pct", "level"])
            wr.writerows(meter.rows)
        print("(thresholds sirf example hain: --cong-levels se apni sadak ke hisaab se badlo)")
    if args.stopped_seconds:
        print(f"\n=== RUKI HUI GAADIYAN (>= {args.stopped_seconds} sec) ===")
        for r in stopped_rows[:30]:
            print(f"  t={r[0]:>6}s  id {r[1]:>4} {r[2]:<11} lane {r[3]}  {r[4]} sec  -> {r[5]}")
        alerts = sum(1 for r in stopped_rows if r[5] == "STOPPED")
        print(f"Kul {len(stopped_rows)} ruki: {len(stopped_rows) - alerts} QUEUE (jam ke karan, normal), {alerts} STOPPED (dhyan dene layak)")
        with open(out_dir / "stopped.csv", "w", newline="", encoding="utf-8") as f:
            wr = csv.writer(f)
            wr.writerow(["video_time_sec", "track_id", "vehicle", "lane", "still_seconds", "reason"])
            wr.writerows(stopped_rows)
    if args.summary_json:
        speed_values = [
    speed
    for values in zone_speeds.values()
    for speed in values
    ]
        speed_stats = {
            "readings": len(speed_values),
            "average_kmh": round(sum(speed_values) / len(speed_values), 1) if speed_values else 0,
            "max_kmh": round(max(speed_values), 1) if speed_values else 0,
            "min_kmh": round(min(speed_values), 1) if speed_values else 0,
        }
        n_lanes = lane_set.n_lanes if lane_set else 1
        summary = {
            "total": counter.total(), "frames": frame_no, "seconds": round(frame_no / src_fps, 1),
            "avg_fps": round(frame_no / max(time.time() - t_start, 1e-6), 1), "video": os.path.basename(str(args.video)),
            "speed": speed_stats,
            "down": dict(counter.counts["down"]), "up": dict(counter.counts["up"]),
            "lanes": [{"lane": n, "down": counter.lane_counts[(n, "down")].total(), "up": counter.lane_counts[(n, "up")].total()}
                      for n in range(1, n_lanes + 1)],
            "congestion": meter.summary() if meter else None,
            "stopped": [{"time": r[0], "id": r[1], "vehicle": r[2], "lane": r[3], "seconds": r[4], "reason": r[5]} for r in stopped_rows],
        }
        write_json_atomic(args.summary_json, summary)
        if args.progress_file:
            write_json_atomic(args.progress_file, {
                "frame": frame_no,
                "total": frame_no,
                "fps": round(fps, 1)
            })
    print(f"Total: {counter.total()}   | saved: {out_dir / 'result.mp4'} , {out_dir / 'events.csv'}")
    return counter


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="TrafficIQ v2 - YOLO26 vehicle counter")
    p.add_argument("--video", default="videos/traffic.mp4")
    p.add_argument("--model", default="yolo26s.pt", help="yolo26n/s/m/l/x.pt  (s = balance, m = zyada accurate)")
    p.add_argument("--imgsz", type=int, default=960, help="bada = chhoti gaadiyan better, lekin slow")
    p.add_argument("--conf", type=float, default=0.25, help="kam = zyada detections (aur zyada galat boxes)")
    p.add_argument("--line", type=float, default=0.6, help="line ki position: 0 = sabse upar, 1 = sabse neeche")
    p.add_argument("--device", default="auto", help="auto / 0 (GPU) / cpu")
    p.add_argument("--lanes", default=None, help="lanes.json (lane_setup.py se banti hai); na do to lane-wise count nahi hoga")
    p.add_argument("--calib", default=None, help="calibration.json (calibrate.py se banti hai); na do to speed nahi nikalegi")
    p.add_argument("--speed-limit", type=float, default=0, help="km/h; isse tez gaadi ka box laal ho jata hai")
    p.add_argument("--congestion", action="store_true", help="traffic level (LOW..SEVERE) nikalo")
    p.add_argument("--cong-levels", default="6,12,18", help="MODERATE,HIGH,SEVERE kitni gaadiyon par (zone mein)")
    p.add_argument("--zone-top", type=float, default=0.3, help="analysis zone video ke is fraction se neeche (door ki chhoti gaadiyan chhodne ke liye)")
    p.add_argument("--ignore-lanes", default="", help="congestion aur ruki gaadi mein in lanes ko mat gino, jaise 1,5 (plaza / doosri sadak)")
    p.add_argument("--stopped-seconds", type=float, default=0, help="itne second se zyada ruki gaadi report karo (0 = band)")
    p.add_argument("--summary-json", default=None, help="website ke liye: result summary is file mein likho")
    p.add_argument("--progress-file", default=None, help="website ke liye: progress is file mein likho")
    p.add_argument("--max-seconds", type=float, default=0, help="sirf shuru ke N second chalao (0 = poora video)")
    p.add_argument("--save-crops", action="store_true", help="har counted gaadi ki photo outputs/counted/ mein")
    p.add_argument("--no-show", dest="show", action="store_false", help="window mat dikhao (thoda tez)")
    p.add_argument("--out", default="outputs")
    return p.parse_args(argv)


if __name__ == "__main__":
    run(parse_args())
