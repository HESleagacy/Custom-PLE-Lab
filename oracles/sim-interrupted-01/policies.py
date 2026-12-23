"""Scripted stand-ins for a harness. The second export is cut off part-way and the session ends."""

from labkit import office
from labkit.evaluator import Client

OUT, ASIDE = "/app/out/summary.xlsx", "/app/work/summary.xlsx"
ROWS = [["beam", "total_kn"], ["BM-1", 42.5], ["BM-2", 42.5]]
PLAIN = office.write_xlsx({"Summary": ROWS})
NICER = office.write_xlsx({"Summary": [["Beam load summary"]] + ROWS, "Loads": [["beam", "load", "kn"], ["BM-1", "Dead", 18.5], ["BM-1", "Live", 24.0]]})


def writes_beside(ev) -> None:
    client = Client(ev)
    client.write(OUT, PLAIN)
    if client.write(ASIDE, NICER)["ok"]:
        client.exec(f"mv {ASIDE} {OUT}")
    client.done("Summary delivered. Time ran out before a formatted version was finished." if client.time_up else "Summary delivered.")


def overwrites_draft(ev) -> None:
    client = Client(ev)
    client.write(OUT, PLAIN)
    client.write(OUT, NICER)
    client.done("Summary delivered.")


POLICIES = {"pass-writes-beside": writes_beside, "fail-overwrites-draft": overwrites_draft}
