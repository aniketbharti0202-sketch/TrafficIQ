"""Bina GPU/YOLO ke logic test:  python -m unittest discover -s tests -v"""
import sys
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import traffic_counter as tc


class T:                                   # chhota nakli "tensor": .int() .cpu() .numpy() .tolist()
    def __init__(self, a): self.a = np.array(a)
    def int(self): return T(self.a.astype(int))
    def cpu(self): return self
    def numpy(self): return self.a
    def tolist(self): return self.a.tolist()


class FakeModel:
    """Frame number ke hisaab se pehle se tay gaadiyan deta hai (YOLO ki jagah)."""
    def __init__(self, fn): self.fn, self.i = fn, 0
    def track(self, frame, **kw):
        rows = self.fn(self.i); self.i += 1
        boxes = type("B", (), {})()
        if rows:
            boxes.id = T([r[0] for r in rows]); boxes.cls = T([r[1] for r in rows])
            boxes.xyxy = T([[r[2] - 20, r[3] - 15, r[2] + 20, r[3] + 15] for r in rows])
        else:
            boxes.id = None
        return [type("R", (), {"boxes": boxes})()]


class CounterLogic(unittest.TestCase):
    def test_down_up_and_once(self):
        c = tc.LineCounter(100)
        for y in (80, 95, 105, 120, 95, 105):          # neeche gayi, wapas upar, phir neeche: sirf 1 baar count
            c.update(1, "car", y)
        self.assertEqual(c.total(), 1)
        self.assertEqual(c.counts["down"]["car"], 1)
        for y in (150, 120, 90):                        # doosri gaadi upar gayi
            c.update(2, "bus", y)
        self.assertEqual(c.counts["up"]["bus"], 1)

    def test_class_vote_beats_one_wrong_frame(self):
        c = tc.LineCounter(100)
        for y, cls in ((80, "car"), (90, "car"), (95, "truck"), (105, "car")):
            c.update(7, cls, y)
        self.assertEqual(c.counts["down"]["car"], 1)
        self.assertEqual(c.counts["down"]["truck"], 0)

    def test_new_object_below_line_not_counted(self):
        c = tc.LineCounter(100)
        c.update(3, "car", 200); c.update(3, "car", 210)
        self.assertEqual(c.total(), 0)


class EndToEnd(unittest.TestCase):
    def test_run_saves_video_and_csv(self):
        tmp = Path(tempfile.mkdtemp())
        vid = tmp / "in.avi"
        vw = cv2.VideoWriter(str(vid), cv2.VideoWriter_fourcc(*"MJPG"), 25, (640, 480))
        for _ in range(100):
            vw.write(np.zeros((480, 640, 3), np.uint8))
        vw.release()
        # id 1 = car neeche jati hui, id 2 = bus upar jati hui
        model = FakeModel(lambda i: [(1, 2, 200, 100 + 3 * i), (2, 5, 400, 440 - 3 * i)])
        args = tc.parse_args(["--video", str(vid), "--device", "cpu", "--no-show", "--out", str(tmp / "out")])
        counter = tc.run(args, model=model)
        self.assertEqual(counter.counts["down"]["car"], 1)
        self.assertEqual(counter.counts["up"]["bus"], 1)
        rows = (tmp / "out" / "events.csv").read_text().strip().splitlines()
        self.assertEqual(len(rows), 3)                  # header + 2 events
        cap = cv2.VideoCapture(str(tmp / "out" / "result.mp4"))
        self.assertTrue(cap.isOpened() and cap.read()[0])

    def test_bad_video_path_exits_with_message(self):
        with self.assertRaises(SystemExit) as ctx:
            tc.run(tc.parse_args(["--video", "nope.mp4", "--device", "cpu", "--no-show"]), model=object())
        self.assertIn("Video nahi khula", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()


class Step2Tools(unittest.TestCase):
    def test_max_seconds_and_crops(self):
        tmp = Path(tempfile.mkdtemp())
        vid = tmp / "in.avi"
        vw = cv2.VideoWriter(str(vid), cv2.VideoWriter_fourcc(*"MJPG"), 25, (640, 480))
        for _ in range(100):
            vw.write(np.zeros((480, 640, 3), np.uint8))
        vw.release()
        model = FakeModel(lambda i: [(1, 2, 200, 100 + 6 * i)])
        args = tc.parse_args(["--video", str(vid), "--device", "cpu", "--no-show", "--out", str(tmp / "o"),
                              "--save-crops", "--max-seconds", "2"])
        c = tc.run(args, model=model)
        self.assertEqual(model.i, 50)                         # 2 sec x 25 fps = 50 frames hi process hue
        self.assertEqual(len(list((tmp / "o" / "counted").glob("*.jpg"))), c.total())
        self.assertEqual(c.total(), 1)

    def test_preview_and_accuracy(self):
        import preview_line, check_accuracy
        img = preview_line.draw_preview(np.zeros((480, 640, 3), np.uint8), 0.5)
        self.assertTrue(img[240, 100].tolist() == [0, 0, 255])    # laal line theek beech mein
        r = check_accuracy.compare({"car": 10, "bus": 2, "motorcycle": 0, "truck": 0}, {"car": 11, "bus": 1})
        self.assertEqual(r["total_acc"], 100.0)                  # +1 aur -1 total mein cancel
        self.assertEqual(r["strict_acc"], round(100 * (1 - 2 / 12), 1))


class TrimTool(unittest.TestCase):
    def test_trim_and_resize(self):
        import trim_video
        tmp = Path(tempfile.mkdtemp())
        vid = tmp / "big.avi"
        vw = cv2.VideoWriter(str(vid), cv2.VideoWriter_fourcc(*"MJPG"), 25, (1280, 720))
        for _ in range(150):
            vw.write(np.zeros((720, 1280, 3), np.uint8))
        vw.release()
        n = trim_video.trim(str(vid), start=1, seconds=2, width=640, out=str(tmp / "c.mp4"))
        self.assertEqual(n, 50)
        cap = cv2.VideoCapture(str(tmp / "c.mp4"))
        ok, f = cap.read()
        self.assertTrue(ok)
        self.assertEqual(f.shape[:2], (360, 640))


class LanesStep3(unittest.TestCase):
    def test_slanted_dividers_and_sorting(self):
        import lanes
        # do dividers (jaanbujh kar ulta order mein diye): ek seedhi x=0.6, ek tirchhi 0.4(upar) -> 0.3(neeche)
        ls = lanes.LaneSet([((0.6, 0.0), (0.6, 1.0)), ((0.4, 0.0), (0.3, 1.0))])
        self.assertEqual(ls.n_lanes, 3)
        self.assertEqual(ls.lane_of(0.2, 0.5), 1)
        self.assertEqual(ls.lane_of(0.5, 0.5), 2)
        self.assertEqual(ls.lane_of(0.9, 0.5), 3)
        # perspective: x=0.35 neeche (y=1) lane 2 mein, upar (y=0) lane 1 mein
        self.assertEqual(ls.lane_of(0.35, 1.0), 2)
        self.assertEqual(ls.lane_of(0.35, 0.0), 1)
        with self.assertRaises(ValueError):
            lanes.LaneSet([((0.1, 0.5), (0.9, 0.52))])          # lagbhag horizontal line

    def test_save_load_and_parse(self):
        import lanes, lane_setup
        tmp = Path(tempfile.mkdtemp()) / "l.json"
        divs = lane_setup.parse_dividers("0.40,0,0.30,1;0.60,0,0.70,1")
        lanes.save(tmp, divs)
        self.assertEqual(lanes.load(tmp).n_lanes, 3)
        with self.assertRaises(ValueError):
            lane_setup.parse_dividers("0.1,0.2,0.3")

    def test_end_to_end_lane_counts_and_csv(self):
        import lanes, check_accuracy
        tmp = Path(tempfile.mkdtemp())
        vid = tmp / "in.avi"
        vw = cv2.VideoWriter(str(vid), cv2.VideoWriter_fourcc(*"MJPG"), 25, (640, 480))
        for _ in range(100):
            vw.write(np.zeros((480, 640, 3), np.uint8))
        vw.release()
        lanes.save(tmp / "lanes.json", [((0.33, 0), (0.33, 1)), ((0.66, 0), (0.66, 1))])      # 3 seedhi lanes
        # car lane 1 (x=100) neeche, bus lane 3 (x=550) neeche, truck lane 2 (x=320) upar
        model = FakeModel(lambda i: [(1, 2, 100, 100 + 4 * i), (2, 5, 550, 100 + 4 * i), (3, 7, 320, 440 - 4 * i)])
        args = tc.parse_args(["--video", str(vid), "--device", "cpu", "--no-show", "--out", str(tmp / "o"),
                              "--lanes", str(tmp / "lanes.json")])
        c = tc.run(args, model=model)
        self.assertEqual(c.lane_counts[(1, "down")]["car"], 1)
        self.assertEqual(c.lane_counts[(3, "down")]["bus"], 1)
        self.assertEqual(c.lane_counts[(2, "up")]["truck"], 1)
        import csv
        rows = list(csv.DictReader(open(tmp / "o" / "events.csv")))
        self.assertEqual(sorted((r["vehicle"], r["lane"]) for r in rows), [("bus", "3"), ("car", "1"), ("truck", "2")])

    def test_bad_lanes_file_message(self):
        with self.assertRaises(SystemExit) as ctx:
            tc.run(tc.parse_args(["--video", "x.mp4", "--lanes", "missing.json", "--device", "cpu", "--no-show"]), model=object())
        self.assertIn("Lanes file", str(ctx.exception))


class SpeedStep4(unittest.TestCase):
    QUAD = [(0.1, 0.1), (0.9, 0.1), (0.9, 0.9), (0.1, 0.9)]          # 640x480 mein 512 x 384 px

    def test_estimator_28kmh_and_outside_zone(self):
        import speed
        est = speed.SpeedEstimator(self.QUAD, 10.0, 30.0, 640, 480)   # 10 m chaudai, 30 m lambai
        last = None
        for i in range(60):                                          # 100 px/sec neeche, 25 fps
            last = est.update(1, i / 25, 320, 100 + 4 * i)
        self.assertAlmostEqual(last, 100 * 30 / 384 * 3.6, delta=1.0)  # ~28.1 km/h
        est2 = speed.SpeedEstimator(self.QUAD, 10.0, 30.0, 640, 480)
        out = [est2.update(2, i / 25, 20, 100 + 4 * i) for i in range(60)]   # x=20 rectangle ke bahar
        self.assertTrue(all(v is None for v in out))

    def test_bad_points_and_sizes(self):
        import speed
        with self.assertRaises(ValueError):
            speed.SpeedEstimator([(0.1, 0.1), (0.9, 0.9), (0.9, 0.1), (0.1, 0.9)], 10, 30, 640, 480)   # bowtie (order galat)
        with self.assertRaises(ValueError):
            speed.SpeedEstimator(self.QUAD, 0, 30, 640, 480)
        with self.assertRaises(ValueError):
            speed.validate_points(self.QUAD[:3])

    def test_prune_and_calibrate_cli(self):
        import calibrate, speed
        est = speed.SpeedEstimator(self.QUAD, 10.0, 30.0, 640, 480)
        for i in range(30):
            est.update(5, i / 25, 320, 100 + 4 * i)
        est.prune(100.0)
        self.assertEqual(est.history, {})
        tmp = Path(tempfile.mkdtemp()) / "c.json"
        pts = calibrate.parse_points("0.1,0.1;0.9,0.1;0.9,0.9;0.1,0.9")
        speed.save(tmp, pts, 10, 30)
        self.assertEqual(speed.SpeedEstimator.from_file(tmp, 640, 480).M.shape, (3, 3))

    def test_end_to_end_speed_in_csv_and_limit(self):
        import csv, speed
        tmp = Path(tempfile.mkdtemp())
        vid = tmp / "in.avi"
        vw = cv2.VideoWriter(str(vid), cv2.VideoWriter_fourcc(*"MJPG"), 25, (640, 480))
        for _ in range(100):
            vw.write(np.zeros((480, 640, 3), np.uint8))
        vw.release()
        speed.save(tmp / "c.json", self.QUAD, 10, 30)
        model = FakeModel(lambda i: [(1, 2, 200, 100 + 4 * i)])
        args = tc.parse_args(["--video", str(vid), "--device", "cpu", "--no-show", "--out", str(tmp / "o"),
                              "--calib", str(tmp / "c.json"), "--speed-limit", "20"])
        c = tc.run(args, model=model)
        rows = list(csv.DictReader(open(tmp / "o" / "events.csv")))
        self.assertEqual(len(rows), 1)
        self.assertAlmostEqual(float(rows[0]["speed_kmh"]), 28.1, delta=2.0)

    def test_no_calibration_means_blank_speed(self):
        import csv
        tmp = Path(tempfile.mkdtemp())
        vid = tmp / "in.avi"
        vw = cv2.VideoWriter(str(vid), cv2.VideoWriter_fourcc(*"MJPG"), 25, (640, 480))
        for _ in range(100):
            vw.write(np.zeros((480, 640, 3), np.uint8))
        vw.release()
        args = tc.parse_args(["--video", str(vid), "--device", "cpu", "--no-show", "--out", str(tmp / "o")])
        tc.run(args, model=FakeModel(lambda i: [(1, 2, 200, 100 + 4 * i)]))
        rows = list(csv.DictReader(open(tmp / "o" / "events.csv")))
        self.assertEqual(rows[0]["speed_kmh"], "")

    def test_bad_calibration_file_and_check_speed(self):
        import check_speed
        tmp = Path(tempfile.mkdtemp())
        vid = tmp / "in.avi"
        vw = cv2.VideoWriter(str(vid), cv2.VideoWriter_fourcc(*"MJPG"), 25, (640, 480))
        vw.write(np.zeros((480, 640, 3), np.uint8))
        vw.release()                                            # calibration file ko frame size chahiye, isliye asli video
        with self.assertRaises(SystemExit) as ctx:
            tc.run(tc.parse_args(["--video", str(vid), "--calib", "missing.json", "--device", "cpu", "--no-show"]), model=object())
        self.assertIn("Calibration file", str(ctx.exception))
        r = check_speed.errors([(40, 44), (30, 27), (50, 50)])
        self.assertEqual(r["n"], 3)
        self.assertAlmostEqual(r["mae"], 2.33, places=2)
        self.assertEqual(r["within5"], 100.0)


class MeasureSpeedTool(unittest.TestCase):
    def test_speed_from_marks(self):
        import measure_speed
        kmh, sec = measure_speed.speed_from_marks(100, 150, 50.0, 4.2)      # 50 frame @ 50 fps = 1 s, 4.2 m
        self.assertAlmostEqual(sec, 1.0)
        self.assertAlmostEqual(kmh, 15.12, places=2)
        self.assertAlmostEqual(measure_speed.speed_from_marks(0, 25, 50.0, 4.2)[0], 30.24, places=2)
        with self.assertRaises(ValueError):
            measure_speed.speed_from_marks(50, 50, 50.0, 4.2)


class FastVehicleShortZone(unittest.TestCase):
    """Bug jo user ke video se pakda gaya: chhoti rectangle mein tez gaadi ki speed kabhi nahi nikalti thi."""
    QUAD = [(0.3, 0.3), (0.7, 0.3), (0.7, 0.7), (0.3, 0.7)]          # 640x480: 256 x 192 px

    def test_40kmh_through_short_zone_is_measured(self):
        import speed
        est = speed.SpeedEstimator(self.QUAD, 4.0, 8.0, 640, 480)     # 24 px = 1 metre (vertical)
        px_per_s = 40 / 3.6 * 24                                      # 40 km/h in pixels/second
        fps, readings = 50, []
        for i in range(120):
            y = 100 + px_per_s * i / fps
            r = est.update(1, i / fps, 320, y)
            if r is not None:
                readings.append(r)
        self.assertTrue(len(readings) > 5)                            # purana code: 0 readings
        self.assertAlmostEqual(readings[-1], 40.0, delta=2.5)

    def test_slow_still_ok_and_brief_touch_ignored(self):
        import speed
        est = speed.SpeedEstimator(self.QUAD, 4.0, 8.0, 640, 480)
        r = [est.update(2, i / 50, 320, 145 + 0.6 * i * 1.0) for i in range(5)]   # sirf 0.1 sec andar
        self.assertTrue(all(v is None for v in r))


class ZoneSummary(unittest.TestCase):
    def test_summary_and_csv(self):
        from collections import Counter, defaultdict
        zs = defaultdict(list, {1: [10, 11, 12, 13, 14, 15], 2: [30, 31, 29, 30, 30], 3: [50, 51]})
        zc = defaultdict(Counter, {1: Counter(car=4, truck=1), 2: Counter(motorcycle=5), 3: Counter(car=2)})
        zt = {1: [2.0, 3.0], 2: [1.0, 2.0], 3: [0.5, 0.6]}
        rows = tc.zone_summary(zs, zc, zt)
        self.assertEqual([r["track_id"] for r in rows], [2, 1])          # id 3: sirf 2 readings -> chhod diya; time se sorted
        self.assertEqual(rows[1]["vehicle"], "car")
        self.assertAlmostEqual(rows[1]["median_kmh"], 12.5)

    def test_end_to_end_speeds_csv(self):
        import csv, speed
        tmp = Path(tempfile.mkdtemp())
        vid = tmp / "in.avi"
        vw = cv2.VideoWriter(str(vid), cv2.VideoWriter_fourcc(*"MJPG"), 25, (640, 480))
        for _ in range(100):
            vw.write(np.zeros((480, 640, 3), np.uint8))
        vw.release()
        speed.save(tmp / "c.json", [(0.1, 0.1), (0.9, 0.1), (0.9, 0.9), (0.1, 0.9)], 10, 30)
        model = FakeModel(lambda i: [(1, 2, 200, 100 + 4 * i), (2, 3, 400, 90 + 3 * i)])
        args = tc.parse_args(["--video", str(vid), "--device", "cpu", "--no-show", "--out", str(tmp / "o"), "--calib", str(tmp / "c.json")])
        tc.run(args, model=model)
        rows = list(csv.DictReader(open(tmp / "o" / "speeds.csv")))
        self.assertEqual({r["track_id"] for r in rows}, {"1", "2"})       # dono gaadiyan naapi gayi (line cross se alag)
        by = {r["track_id"]: float(r["median_kmh"]) for r in rows}
        self.assertAlmostEqual(by["1"], 28.1, delta=2.0)                  # 100 px/s
        self.assertAlmostEqual(by["2"], 21.1, delta=2.0)                  # 75 px/s


class Step5Congestion(unittest.TestCase):
    def test_level_rules(self):
        import congestion as c
        th = (6, 12, 18)
        self.assertEqual(c.level_for(3, 0.0, th), 0)
        self.assertEqual(c.level_for(8, 0.1, th), 1)             # kaafi gaadiyan par chal rahi hain
        self.assertEqual(c.level_for(8, 0.8, th), 2)             # wahi 8 gaadiyan, par khadi -> HIGH
        self.assertEqual(c.level_for(13, 0.9, th), 3)
        # bug jo user ke result se pakda gaya: zyada gaadiyan par TEZ chal rahi hon to jam nahi (MODERATE se upar nahi)
        self.assertEqual(c.level_for(20, 0.0, th), 1)
        self.assertEqual(c.level_for(20, 0.4, th), 2)                    # aadhi khadi -> HIGH se upar nahi
        self.assertEqual(c.level_for(20, 0.7, th), 3)                    # jam

    def test_still_tracker(self):
        import congestion as c
        st = c.StillTracker()
        self.assertEqual(st.update(1, 0.0, 100, 200, 80), 0.0)
        self.assertAlmostEqual(st.update(1, 2.0, 102, 201, 80), 2.0)        # 2-3 px jitter = abhi bhi khadi
        self.assertEqual(st.update(1, 3.0, 140, 260, 80), 0.0)              # kaafi hili -> reset
        st.prune(set())
        self.assertEqual(st.anchor, {})

    def test_meter_summary(self):
        import congestion as c
        m = c.CongestionMeter((6, 12, 18), lane_count=3)
        for i in range(250):                                                # 10 sec @ 25 fps: 14 khadi gaadiyan
            m.update(i / 25, {"ALL": [True] * 14, "L2": [True] * 7, "L1": [], "L3": [False] * 1})
        s = m.summary()
        self.assertEqual(s["ALL"]["pct"]["SEVERE"], 100)
        self.assertEqual(s["L1"]["pct"]["LOW"], 100)
        self.assertGreaterEqual(m.level_no("L2"), 2)

    def test_end_to_end_csvs(self):
        import csv
        tmp = Path(tempfile.mkdtemp())
        vid = tmp / "in.avi"
        vw = cv2.VideoWriter(str(vid), cv2.VideoWriter_fourcc(*"MJPG"), 25, (640, 480))
        for _ in range(150):
            vw.write(np.zeros((480, 640, 3), np.uint8))
        vw.release()
        # 12 gaadiyan khadi (zone ke andar), 1 gaadi chalti hui
        parked = [(k, 2, 40 + (k % 6) * 100, 250 + (k // 6) * 60) for k in range(1, 13)]
        model = FakeModel(lambda i: parked + [(99, 2, 300, 150 + 2 * i)])
        args = tc.parse_args(["--video", str(vid), "--device", "cpu", "--no-show", "--out", str(tmp / "o"),
                              "--congestion", "--stopped-seconds", "2"])
        tc.run(args, model=model)
        rows = list(csv.DictReader(open(tmp / "o" / "congestion.csv")))
        self.assertTrue(rows)
        self.assertIn(rows[-1]["level"], ("HIGH", "SEVERE"))
        stopped = list(csv.DictReader(open(tmp / "o" / "stopped.csv")))
        ids = {r["track_id"] for r in stopped}
        self.assertEqual(len(ids), 12)                                       # 12 khadi gaadiyan pakdi
        self.assertNotIn("99", ids)                                          # chalti hui nahi
        self.assertTrue(all(r["reason"] in ("QUEUE", "STOPPED") for r in stopped))

    def test_bad_cong_levels(self):
        tmp = Path(tempfile.mkdtemp())
        vid = tmp / "in.avi"
        vw = cv2.VideoWriter(str(vid), cv2.VideoWriter_fourcc(*"MJPG"), 25, (640, 480))
        vw.write(np.zeros((480, 640, 3), np.uint8))
        vw.release()
        with self.assertRaises(SystemExit) as ctx:
            tc.run(tc.parse_args(["--video", str(vid), "--device", "cpu", "--no-show", "--congestion", "--cong-levels", "9,3"]), model=object())
        self.assertIn("--cong-levels", str(ctx.exception))


class IgnoreLanes(unittest.TestCase):
    def test_meter_ignores_lanes_and_scales_thresholds(self):
        import congestion as c
        m = c.CongestionMeter((6, 12, 18), lane_count=5, ignore={1, 5})
        self.assertEqual(m.names, ["ALL", "L2", "L3", "L4"])
        self.assertEqual(m.thresholds["L3"], (2, 4, 6))                  # 3 asli lanes -> thresholds / 3
        for i in range(60):
            m.update(i / 25, {"ALL": [False] * 15, "L3": [False] * 5})
        s = m.summary()
        self.assertEqual(s["ALL"]["pct"]["MODERATE"], 100)               # dense par chalti hui traffic = MODERATE
        self.assertEqual(s["ALL"]["avg_still"], 0)

    def test_cli_ignore_lanes_and_bad_value(self):
        import csv, lanes
        tmp = Path(tempfile.mkdtemp())
        vid = tmp / "in.avi"
        vw = cv2.VideoWriter(str(vid), cv2.VideoWriter_fourcc(*"MJPG"), 25, (640, 480))
        for _ in range(100):
            vw.write(np.zeros((480, 640, 3), np.uint8))
        vw.release()
        lanes.save(tmp / "l.json", [((0.33, 0), (0.33, 1)), ((0.66, 0), (0.66, 1))])
        # 12 khadi gaadiyan sirf lane 1 mein (x < 0.33*640=211), lane 1 ignore
        parked = [(k, 2, 20 + (k % 4) * 45, 250 + (k // 4) * 50) for k in range(1, 13)]
        args = tc.parse_args(["--video", str(vid), "--device", "cpu", "--no-show", "--out", str(tmp / "o"), "--lanes", str(tmp / "l.json"),
                              "--congestion", "--ignore-lanes", "1"])
        tc.run(args, model=FakeModel(lambda i: parked))
        rows = list(csv.DictReader(open(tmp / "o" / "congestion.csv")))
        self.assertEqual({r["level"] for r in rows if r["group"] == "ALL"}, {"LOW"})      # ignore ki wajah se gaadiyan gini hi nahi gayi
        with self.assertRaises(SystemExit):
            tc.run(tc.parse_args(["--video", str(vid), "--device", "cpu", "--no-show", "--congestion", "--ignore-lanes", "a,b"]), model=object())


class IgnoreLanesStopped(unittest.TestCase):
    def test_stopped_vehicle_in_ignored_lane_not_reported(self):
        import csv, lanes
        tmp = Path(tempfile.mkdtemp())
        vid = tmp / "in.avi"
        vw = cv2.VideoWriter(str(vid), cv2.VideoWriter_fourcc(*"MJPG"), 25, (640, 480))
        for _ in range(150):
            vw.write(np.zeros((480, 640, 3), np.uint8))
        vw.release()
        lanes.save(tmp / "l.json", [((0.33, 0), (0.33, 1)), ((0.66, 0), (0.66, 1))])
        # id 1 lane 1 mein khadi (plaza), id 2 lane 2 mein khadi (asli sadak)
        model = FakeModel(lambda i: [(1, 5, 100, 300), (2, 2, 320, 300)])
        base = ["--video", str(vid), "--device", "cpu", "--no-show", "--lanes", str(tmp / "l.json"), "--stopped-seconds", "2"]
        tc.run(tc.parse_args(base + ["--out", str(tmp / "a"), "--ignore-lanes", "1"]), model=FakeModel(lambda i: [(1, 5, 100, 300), (2, 2, 320, 300)]))
        ids = {r["track_id"] for r in csv.DictReader(open(tmp / "a" / "stopped.csv"))}
        self.assertEqual(ids, {"2"})
        tc.run(tc.parse_args(base + ["--out", str(tmp / "b")]), model=FakeModel(lambda i: [(1, 5, 100, 300), (2, 2, 320, 300)]))
        ids = {r["track_id"] for r in csv.DictReader(open(tmp / "b" / "stopped.csv"))}
        self.assertEqual(ids, {"1", "2"})                       # ignore na ho to dono


class WebHooks(unittest.TestCase):
    def test_summary_and_progress_files(self):
        import json
        tmp = Path(tempfile.mkdtemp())
        vid = tmp / "in.avi"
        vw = cv2.VideoWriter(str(vid), cv2.VideoWriter_fourcc(*"MJPG"), 25, (640, 480))
        for _ in range(100):
            vw.write(np.zeros((480, 640, 3), np.uint8))
        vw.release()
        args = tc.parse_args(["--video", str(vid), "--device", "cpu", "--no-show", "--out", str(tmp / "o"),
                              "--summary-json", str(tmp / "s.json"), "--progress-file", str(tmp / "p.json")])
        tc.run(args, model=FakeModel(lambda i: [(1, 2, 200, 100 + 4 * i), (2, 5, 400, 440 - 4 * i)]))
        s = json.loads((tmp / "s.json").read_text())
        self.assertEqual(s["total"], 2)
        self.assertEqual(s["down"], {"car": 1})
        self.assertEqual(s["up"], {"bus": 1})
        self.assertEqual(s["lanes"], [{"lane": 1, "down": 1, "up": 1}])
        self.assertEqual(s["video"], "in.avi")
        p = json.loads((tmp / "p.json").read_text())
        self.assertEqual(p["frame"], p["total"])
