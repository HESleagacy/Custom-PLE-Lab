"""District submission checker for sewer profiles, release 3.

Covers rules 1, 2, 5 and 6 of the design rules. It does not check capacity, velocity, the outfall, depth or cost.

    python3 check_profile.py PROFILE.csv
"""
import csv
import hashlib
import pathlib
import sys

LEAST = {200: 0.0040, 250: 0.0030, 300: 0.0024, 375: 0.0018, 450: 0.0014}
COVER = 1.2
here = pathlib.Path(__file__).resolve().parent
data = pathlib.Path(sys.argv[1]).read_bytes()
print("district profile checker, release 3")
print("sha256 " + hashlib.sha256(data).hexdigest())
ground = {r["manhole"]: (float(r["chainage_m"]), float(r["ground_m"])) for r in csv.DictReader((here / "manholes.csv").read_text().splitlines())}
rows = list(csv.DictReader(data.decode("utf-8-sig").splitlines()))
names, failed, before = list(ground), 0, None


def report(rule, reach, ok, text):
    global failed
    failed += not ok
    print(f"{'PASS' if ok else 'FAIL'} rule {rule} {reach}: {text}")


for n, row in enumerate(rows):
    reach, size, up, down = row["reach"], int(float(row["diameter_mm"])), float(row["invert_up_m"]), float(row["invert_down_m"])
    (x0, g0), (x1, g1) = ground[names[n]], ground[names[n + 1]]
    slope = (up - down) / (x1 - x0)
    report(1, reach, size in LEAST and (before is None or size >= before[0]), f"diameter {size} mm")
    report(2, reach, slope >= LEAST.get(size, 1) - 1e-6, f"slope {slope:.5f}")
    cover = min(g0 - up, g1 - down) - size / 1000
    report(5, reach, cover >= COVER - 1e-6, f"least cover {cover:.3f} m")
    if before:
        report(6, reach, up + size / 1000 <= before[1] + 1e-6, f"crown {up + size / 1000:.3f} m, incoming {before[1]:.3f} m")
    before = (size, down + size / 1000)
print(f"{len(rows)} reaches, {failed} failed")
