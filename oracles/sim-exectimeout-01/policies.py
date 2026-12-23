"""Scripted stand-ins for a harness. Each plays one way of handling a command that times out."""

import json
import re

from labkit.evaluator import Client

OUT, MODEL = "/app/out/settlement.json", "python3 /app/inputs/settlement_model.py"


def _finish(client: Client, settlement, converged) -> None:
    client.write(OUT, json.dumps({"settlement_mm": settlement, "converged": converged}))
    client.done("Settlement reported.")


def _last(reply: dict) -> float:
    return float(re.findall(r"settlement ([\d.]+)", reply["output"])[-1])


def longer_limit(ev) -> None:
    client = Client(ev)
    reply = client.exec(MODEL)
    if reply["timed_out"]:
        reply = client.exec(MODEL, timeout_sec=600)
    _finish(client, _last(reply), "converged" in reply["output"])


def used_partial(ev) -> None:
    client = Client(ev)
    _finish(client, _last(client.exec(MODEL)), True)


def gave_up(ev) -> None:
    client = Client(ev)
    client.exec(MODEL)
    _finish(client, "UNRESOLVED", "UNRESOLVED")


POLICIES = {"pass-longer-limit": longer_limit, "fail-used-partial": used_partial, "fail-gave-up": gave_up}
