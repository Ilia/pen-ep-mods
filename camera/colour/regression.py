"""Check one held-out repeat against a frozen control. No device access."""

import json
import math
from pathlib import Path
import sys

from jsonschema import Draft7Validator, ValidationError
from chart import errors


SCHEMA = Draft7Validator(json.loads((Path(__file__).with_name("gate") / "run.schema.json").read_bytes()))


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key or patch")
        result[key] = value
    return result


def read(path):
    return json.loads(Path(path).read_bytes().decode(), object_pairs_hook=unique)


def patches(run):
    SCHEMA.validate(run)
    rows = unique((p["id"], p) for p in run["patches"])
    if rows.keys() & run["exclusions"].keys() or any(p["split"] != "test" for p in rows.values()):
        raise ValueError("expected only held-out, non-excluded patches")
    return rows


def check_case(control, run):
    reference, candidate = control["reference"], control["candidate"]
    if set(candidate) != {"runId", "firmwareSha256", "lookSha256"} or reference["runId"] == run["runId"]:
        raise ValueError("invalid candidate identity")
    for key, expected in (reference | candidate).items():
        if key not in ("patches", "evidence") and run[key] != expected:
            raise ValueError(f"case differs: {key}")
    if run["kind"] == "camera" and run["evidence"]["image"] == reference["evidence"]["image"]:
        raise ValueError("camera image reused")


def summarise(rows, limit):
    if type(limit) not in (float, int) or not math.isfinite(limit) or limit < 0:
        raise ValueError("invalid group limit")
    ordered = sorted(rows)
    worst, key, _ = ordered[-1]
    n = len(rows)
    return {"count": n, "mean": math.fsum(row[0] for row in rows) / n,
            "p95": ordered[math.floor(0.95 * n)][0], "max": worst, "worstId": key,
            "clipped": sum(row[2] for row in rows), "passed": worst <= limit}


def compare(control, run):
    json.dumps([control, run], allow_nan=False)
    left, right = patches(control["reference"]), patches(run)
    check_case(control, run)
    if left.keys() != right.keys():
        raise ValueError("patch membership differs")
    distances = errors({k: p["rgb"] for k, p in left.items()}, {k: p["rgb"] for k, p in right.items()})
    groups = {}
    for key, distance in distances.items():
        group = left[key]["group"]
        if group != right[key]["group"]:
            raise ValueError("patch group differs")
        groups.setdefault(group, []).append((distance, key, right[key]["clipped"]))
    limits = control["limits"]
    if not isinstance(limits, dict) or groups.keys() != limits.keys():
        raise ValueError("group limits differ")
    return {group: summarise(rows, limits[group]) for group, rows in groups.items()}


def main(control_path, run_path):
    try:
        run = read(run_path)
        groups = compare(read(control_path), run)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError, ValidationError) as exc:
        print(f"invalid evidence: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({"kind": run["kind"], "runId": run["runId"], "groups": groups,
                      "excluded": len(run["exclusions"])}))
    return 0 if all(g["passed"] for g in groups.values()) else 1


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("usage: regression.py CONTROL RUN", file=sys.stderr)
        sys.exit(2)
    raise SystemExit(main(*sys.argv[1:]))
