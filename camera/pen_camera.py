"""Compare offline PEN settings reports without interpreting unverified bank columns."""

import argparse
import json
from pathlib import Path
import re


PROFILES = json.loads(Path(__file__).with_name("profiles.json").read_text())
ROW = re.compile(r"@D([0-9]+),(-?[0-9]+(?:,-?[0-9]+)*)")


def unique(pairs):
    """Reject duplicates in both raw reports and JSON, before a dict hides them."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key: {key}")
        result[key] = value
    return result


def parse_row(line):
    match = ROW.fullmatch(line)
    if not match:
        raise ValueError(f"invalid settings row: {line}")
    return match[1], [int(n) for n in match[2].split(",")]


def check_ids(body, rows):
    """An intact end marker alone does not rule out dropped rows."""
    ranges = PROFILES[body]["id_ranges"]
    expected = {str(n) for lo, hi in ranges for n in range(lo, hi + 1)}
    if rows.keys() != expected:
        raise ValueError(f"{body}: unexpected setting IDs or incomplete report")


def validate(data):
    if not isinstance(data, dict) or data.keys() != {"body", "settings"}:
        raise ValueError("expected body and settings")
    body, rows = data["body"], data["settings"]
    if not isinstance(body, str) or body not in PROFILES:
        raise ValueError(f"unknown body: {body}")
    if not isinstance(rows, dict) or not rows:
        raise ValueError("empty or invalid settings table")
    width = PROFILES[body]["values"]
    for key, values in rows.items():
        if not re.fullmatch(r"0|[1-9][0-9]*", key):
            raise ValueError(f"invalid setting ID: {key}")
        if (not isinstance(values, list) or len(values) != width
                or any(type(n) is not int for n in values)):
            raise ValueError(f"{body} setting {key}: expected {width} integers")
    check_ids(body, rows)
    return data


def snapshot(body, text):
    lines = text.splitlines()
    if not lines or lines[0] != "@S" or lines[-1] != "@E":
        raise ValueError("expected one complete report from @S to @E")
    rows = unique(parse_row(line) for line in lines[1:-1])
    return validate({"body": body, "settings": rows})


def load(path):
    return validate(json.loads(path.read_text(), object_pairs_hook=unique))


def setting(data, name):
    """Read a named row for an emulator assertion. A missing row fails the check."""
    names = PROFILES[data["body"]]["names"]
    ids = {label: key for key, label in names.items()}
    return data["settings"][ids[name]]


def diff(before, after):
    body = before["body"]
    if body != after["body"]:
        raise ValueError("cannot compare different camera models")
    names = PROFILES[body]["names"]
    old, new = before["settings"], after["settings"]
    for key in sorted(old, key=int):
        if old[key] != new[key]:
            yield {
                "id": int(key), "name": names.get(key),
                "before": old[key], "after": new[key],
            }


def check(changes, expected):
    """Compare the complete transition, including unknown rows and every column."""
    reference = []
    if expected is not None:
        reference = json.loads(expected.read_text(), object_pairs_hook=unique)
        if not isinstance(reference, list):
            raise ValueError("expected a JSON array of changes")
    # JSON distinguishes booleans and floats from integers; Python equality does not.
    return json.dumps(changes, sort_keys=True) == json.dumps(reference, sort_keys=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(required=True, dest="action")
    actions.add_parser("info").add_argument("body", choices=PROFILES)
    capture = actions.add_parser("snapshot")
    capture.add_argument("body", choices=PROFILES)
    capture.add_argument("report", type=Path)
    verify = actions.add_parser("check")
    verify.add_argument("--expect", type=Path, help="reviewed diff JSON; default: no changes")
    for compare in (actions.add_parser("diff"), verify):
        compare.add_argument("before", type=Path)
        compare.add_argument("after", type=Path)
    args = parser.parse_args(argv)
    failed = False
    try:
        if args.action == "info":
            output = PROFILES[args.body]
        elif args.action == "snapshot":
            output = snapshot(args.body, args.report.read_text())
        else:
            output = list(diff(load(args.before), load(args.after)))
            failed = not check(output, args.expect) if args.action == "check" else bool(output)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(output, indent=2))
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
