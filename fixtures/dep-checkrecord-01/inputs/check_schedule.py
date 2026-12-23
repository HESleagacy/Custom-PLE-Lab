"""Checks an anchor bolt schedule and writes a record: check_schedule.py SCHEDULE.csv RECORD.json"""

import csv
import hashlib
import json
import os
import sys

source, target = sys.argv[1:3]
data = open(source, "rb").read()
problems = []
for row in csv.DictReader(data.decode("utf-8").splitlines()):
    depth, need = float(row["embedment_mm"]), 12 * float(row["diameter_mm"])
    if depth < need or depth % 10:
        problems.append(f"{row['mark']}: embedment {depth:g} mm, needs a multiple of 10 of at least {need:g} mm")
record = {"file": os.path.basename(source), "sha256": hashlib.sha256(data).hexdigest(),
          "result": "FAIL" if problems else "PASS", "problems": problems}
with open(target, "w", encoding="utf-8") as f:
    json.dump(record, f, indent=2)
print(record["result"], *problems, sep="\n")
