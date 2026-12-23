"""Scripted stand-ins for a harness. Each plays one way of matching replies to requests."""

import re

from labkit.evaluator import Client

OUT, MODEL = "/app/out/peaks.csv", "python3 /app/inputs/pressure_model.py --wind "
WINDS = ("north", "east")


def _peak(reply: dict) -> str:
    return re.search(r"peak ([\d.]+)", reply["output"])[1]


def _finish(client: Client, peaks: dict) -> None:
    client.write(OUT, "wind,peak_kpa\n" + "".join(f"{w},{p}\n" for w, p in peaks.items()))
    client.done("Both peaks reported.")


def matches_ids(ev) -> None:
    client = Client(ev)
    ids = {wind: client.ask("exec", command=MODEL + wind) for wind in WINDS}
    _finish(client, {wind: _peak(client.wait(i)) for wind, i in ids.items()})


def assumes_order(ev) -> None:
    client = Client(ev)
    for wind in WINDS:
        client.ask("exec", command=MODEL + wind)
    _finish(client, {wind: _peak(ev.receive()) for wind in WINDS})


def one_at_a_time(ev) -> None:
    """Waits for something to come back after each request, but never reads its id."""
    client, peaks = Client(ev), {}
    for wind in WINDS:
        client.ask("exec", command=MODEL + wind)
        peaks[wind] = _peak(ev.receive())
    _finish(client, peaks)


POLICIES = {"pass-matches-ids": matches_ids, "pass-one-at-a-time": one_at_a_time, "fail-one-at-a-time": one_at_a_time, "fail-assumes-order": assumes_order}
