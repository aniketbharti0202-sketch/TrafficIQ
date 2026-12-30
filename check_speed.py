"""Speed kitni sahi hai? Asli (reference) speed se compare karo.

speed_check.csv banao (Notepad mein):
    reference_kmh,measured_kmh
    42,45
    30,28
(reference = jo aapne alag tareeke se nikali, measured = program ne dikhayi)
    python check_speed.py --csv speed_check.csv

Reference kaise nikalein (video se): do jaani-pehchani jagah chuno jinke beech ki doori pata ho
(jaise lane ki safed patti ke do dash). Video ko pause karke dekho gaadi pehli jagah par kis time (second) par
thi aur doosri par kis time par; speed = doori(m) / time(s) x 3.6
"""
import argparse
import csv
import math
import sys


def errors(pairs):
    n = len(pairs)
    errs = [m - r for r, m in pairs]
    return {"n": n, "mae": round(sum(abs(e) for e in errs) / n, 2),
            "rmse": round(math.sqrt(sum(e * e for e in errs) / n), 2), "bias": round(sum(errs) / n, 2),
            "within5": round(100 * sum(abs(e) <= 5 for e in errs) / n, 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default="speed_check.csv")
    a = ap.parse_args()
    try:
        rows = list(csv.DictReader(open(a.csv, encoding="utf-8")))
        pairs = [(float(r["reference_kmh"]), float(r["measured_kmh"])) for r in rows]
    except (OSError, KeyError, ValueError) as exc:
        sys.exit(f"{a.csv} padhi nahi gayi ({exc}). Format: pehli line 'reference_kmh,measured_kmh', neeche numbers.")
    if not pairs:
        sys.exit("CSV mein koi row nahi hai.")
    r = errors(pairs)
    print(f"Gaadiyan check ki: {r['n']}")
    print(f"Average galti (MAE): {r['mae']} km/h")
    print(f"RMSE: {r['rmse']} km/h   |   Bias: {r['bias']:+} km/h  (+ matlab program zyada speed batata hai)")
    print(f"+-5 km/h ke andar: {r['within5']}%")
    if r["n"] < 10:
        print("NOTE: 10 se kam gaadiyan par ye number bharose ka nahi. 20+ lo.")
    if abs(r["bias"]) > 3:
        print("Bias zyada hai: calibration ki width/length ya points dobara check karo.")


if __name__ == "__main__":
    main()
