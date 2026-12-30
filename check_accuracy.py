"""Program ka count vs aapka HAATH se kiya count.

1) Video ke pehle 60 second khud dekh kar gino (pause karke).
2) python traffic_counter.py --video videos\\traffic.mp4 --max-seconds 60 --save-crops
3) python check_accuracy.py --car 41 --motorcycle 12 --bus 2 --truck 5
Sirf ek direction ginte ho to:  --direction down   (ya up)
"""
import argparse
import csv
import sys
from collections import Counter

CLASSES = ["car", "motorcycle", "bus", "truck"]


def compare(truth, measured):
    """-> dict with rows, total accuracy, strict accuracy."""
    t_total = sum(truth.values())
    rows, abs_sum = [], 0
    for c in CLASSES:
        diff = measured.get(c, 0) - truth.get(c, 0)
        abs_sum += abs(diff)
        rows.append((c, truth.get(c, 0), measured.get(c, 0), diff))
    m_total = sum(measured.get(c, 0) for c in CLASSES)
    total_acc = 100 * (1 - abs(m_total - t_total) / t_total)
    strict_acc = max(0.0, 100 * (1 - abs_sum / t_total))
    return {"rows": rows, "truth_total": t_total, "measured_total": m_total,
            "total_acc": round(total_acc, 1), "strict_acc": round(strict_acc, 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default="outputs/events.csv")
    ap.add_argument("--direction", choices=["all", "down", "up"], default="all")
    ap.add_argument("--lane", type=int, default=0, help="sirf is lane ko compare karo (0 = sab)")
    for c in CLASSES:
        ap.add_argument(f"--{c}", type=int, default=0, help=f"aapne haath se kitni {c} gini")
    a = ap.parse_args()
    truth = {c: getattr(a, c) for c in CLASSES}
    if sum(truth.values()) == 0:
        sys.exit("Apni haath ki ginti do, jaise:  --car 41 --motorcycle 12 --bus 2 --truck 5")
    try:
        rows = list(csv.DictReader(open(a.csv, encoding="utf-8")))
    except OSError:
        sys.exit(f"{a.csv} nahi mili. Pehle traffic_counter.py chalao.")
    if a.lane and rows and "lane" not in rows[0]:
        sys.exit("Is events.csv mein lane column nahi hai. traffic_counter.py ko --lanes lanes.json ke saath dobara chalao.")
    measured = Counter(r["vehicle"] for r in rows
                       if (a.direction == "all" or r["direction"] == a.direction) and (not a.lane or int(r["lane"]) == a.lane))
    r = compare(truth, measured)
    print(f"\n{'type':<12}{'haath':>8}{'program':>10}{'fark':>8}")
    for c, t, m, d in r["rows"]:
        print(f"{c:<12}{t:>8}{m:>10}{d:>+8}")
    print(f"{'TOTAL':<12}{r['truth_total']:>8}{r['measured_total']:>10}{r['measured_total'] - r['truth_total']:>+8}")
    print(f"\nTotal accuracy : {r['total_acc']}%   (ek galti + ek extra ho to ye chhup jata hai)")
    print(f"Strict accuracy: {r['strict_acc']}%   (class ki galtiyan bhi giniti hain - ye zyada imaandar hai)")
    diff = r["measured_total"] - r["truth_total"]
    print("\nIska matlab:")
    if diff > 0:
        print(" - Program ne ZYADA ginti ki: ek gaadi ko 2 ID mil gayi (ID switch) ya line ke paas gaadiyan atak rahi hain.")
        print("   Try: line ko aisi jagah rakho jahan gaadiyan saaf dikhti hon; --model yolo26m.pt; --conf 0.3")
    elif diff < 0:
        print(" - Program ne KAM ginti ki: gaadiyan detect nahi hui ya track toot gayi.")
        print("   Try: --conf 0.2; --imgsz 1280 (GPU memory ho to); --model yolo26m.pt; line door/chhoti gaadiyon se hatao")
    else:
        print(" - Total barabar hai. Strict accuracy dekho: kam ho to class galat ho rahi hai (car <-> truck).")
    print("Galti dhoondne ke liye outputs\\counted\\ folder ki photos dekho (--save-crops se banti hain).")


if __name__ == "__main__":
    main()
