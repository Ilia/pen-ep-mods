"""Synthetic offline reports. No camera, stock image or emulator required."""

import json

import pytest

import pen_camera as pen


def report_for(body, rows):
    # Count the two blocks separately to catch accidentally accepting gap IDs.
    low, high = {"e-p1": (431, 27), "e-p2": (452, 28), "e-p3": (581, 35),
                 "e-p5": (786, 35), "e-pl8": (852, 17)}[body]
    filler = "0," * (10 if body in ("e-p1", "e-p2") else 4) + "0"
    rows = {n: rows.get(n, filler) for n in (*range(low), *range(1000, 1000 + high))}
    return "\r\n".join(["@S", *(f"@D{k},{v}" for k, v in rows.items()), "@E", ""])


@pytest.mark.parametrize("body,stock,picture,aspect,width", [
    ("e-p1", "E068 1.4", 174, 396, 11),
    ("e-p2", "E070 1.3", 175, 398, 11),
    ("e-p3", "E085 1.6", 169, 392, 5),
    ("e-p5", "E108 1.8", 111, 271, 5),
    ("e-pl8", "E126 1.1", 111, 270, 5),
])
def test_profiles(body, stock, picture, aspect, width, capsys):
    assert pen.main(["info", body]) == 0
    profile = json.loads(capsys.readouterr().out)
    assert profile["stock"] == stock
    assert profile["values"] == width
    assert len(set(profile["names"].values())) == len(profile["names"])
    row = list(range(width))
    fields = ",".join(map(str, row))
    report = report_for(body, {picture: fields, aspect: "-12," + fields[2:]})
    data = pen.snapshot(body, report)
    assert profile["names"].keys() <= data["settings"].keys()
    assert pen.setting(data, "Picture Mode") == row
    assert pen.setting(data, "Image Aspect") == [-12, *row[1:]]
    with pytest.raises(KeyError):
        pen.setting(data, "not mapped")
    del data["settings"][str(picture)]
    with pytest.raises(KeyError):
        pen.setting(data, "Picture Mode")


def test_legacy_membership_and_collision():
    # The same row changes Auto ISO on E068 but Picture Mode on E070.
    for body, label in [("e-p1", "Auto ISO High Limit"), ("e-p2", "Picture Mode")]:
        report = report_for(body, {})
        before = pen.snapshot(body, report)
        after = pen.snapshot(body, report.replace("@D175,0,", "@D175,2,"))
        change, = pen.diff(before, after)
        assert change["name"] == label
        with pytest.raises(ValueError, match=f"^{body}: unexpected setting IDs or incomplete report$"):
            pen.snapshot(body, report.replace("@D202,", "@D999,"))
        del after["settings"]["1001"]
        with pytest.raises(ValueError):
            pen.validate(after)
    with pytest.raises(ValueError):
        pen.snapshot("e-p1", report_for("e-p2", {}))


def test_cli_round_trip(tmp_path, capsys):
    def save(name, rows):
        raw, saved = tmp_path / name, tmp_path / (name + ".json")
        raw.write_text(report_for("e-pl8", rows))
        assert pen.main(["snapshot", "e-pl8", str(raw)]) == 0
        output = capsys.readouterr().out
        assert output.startswith('{\n  "body": "e-pl8",\n')
        saved.write_text(output)
        return str(saved)

    before = save("before", {662: "0,1,2,3,4", 0: "1,2,3,4,5", 90: "5,4,3,2,1"})
    after = save("after", {90: "5,4,3,2,1", 662: "0,1,2,3,-4", 8: "1,0,0,0,0"})
    assert pen.main(["diff", before, after]) == 1
    assert json.loads(capsys.readouterr().out) == [
        {"id": 0, "name": None, "before": [1, 2, 3, 4, 5], "after": [0] * 5},
        {"id": 8, "name": None, "before": [0] * 5, "after": [1, 0, 0, 0, 0]},
        {"id": 662, "name": "ART14 Hue", "before": [0, 1, 2, 3, 4],
         "after": [0, 1, 2, 3, -4]},
    ]
    assert pen.main(["diff", before, before]) == 0
    assert json.loads(capsys.readouterr().out) == []


def test_check_requires_the_exact_reviewed_transition(tmp_path, capsys):
    def save(filename, rows):
        path = tmp_path / filename
        path.write_text(json.dumps(pen.snapshot("e-p3", report_for("e-p3", rows))))
        return str(path)

    start = save("start", {169: "2,2,2,2,0"})
    end = save("end", {169: "100,100,2,2,0"})
    extra = save("extra", {169: "100,100,2,2,0", 500: "1,0,0,0,0"})
    expected = tmp_path / "reviewed.json"
    change = {"before": [2, 2, 2, 2, 0], "after": [100, 100, 2, 2, 0],
              "id": 169, "name": "Picture Mode"}
    expected.write_text(json.dumps([change]))
    option = ["--expect", str(expected)]
    assert pen.main(["check", start, end, *option]) == 0
    assert json.loads(capsys.readouterr().out) == [change]
    assert pen.main(["check", start, extra, *option]) == 1
    assert json.loads(capsys.readouterr().out)[1]["id"] == 500
    assert pen.main(["check", start, start, *option]) == 1
    assert pen.main(["check", end, start, *option]) == 1
    assert pen.main(["check", start, end]) == 1
    assert pen.main(["check", start, start]) == 0
    change["after"][-1] = False
    expected.write_text(json.dumps([change]))
    assert pen.main(["check", start, end, *option]) == 1
    expected.write_text('[{"id":1,"id":2}]')
    with pytest.raises(SystemExit):
        pen.main(["check", start, end, *option])
    assert "duplicate key: id" in capsys.readouterr().err
    expected.write_text("{}")
    with pytest.raises(SystemExit) as exc:
        pen.main(["check", start, end, *option])
    assert exc.value.code == 2
    assert capsys.readouterr().err.endswith("error: expected a JSON array of changes\n")


def test_check_help(capsys):
    with pytest.raises(SystemExit) as exc:
        pen.main(["check", "--help"])
    assert exc.value.code == 0
    help_text = " ".join(capsys.readouterr().out.split())
    assert help_text.endswith("--expect EXPECT reviewed diff JSON; default: no changes")


GOOD = "@D169,100,100,2,0,0"


@pytest.mark.parametrize("report,reason", [
    ("", "expected one complete report from @S to @E"),
    (f"@S\n{GOOD}", "expected one complete report from @S to @E"),
    (f"{GOOD}\n@E", "expected one complete report from @S to @E"),
    ("@S\n@E", "empty or invalid settings table"),
    (f"@S\n{GOOD}\n{GOOD}\n@E", "duplicate key: 169"),
    (f"@S\n{GOOD}\n@E\n@S\n{GOOD}\n@E", "invalid settings row: @E"),
    (f"@S\n{GOOD}!\n@E", f"invalid settings row: {GOOD}!"),
    ("@S\n@D00,1,2,3,4,5\n@E", "invalid setting ID: 00"),
    ("@S\n@D1,0,1\n@E", "e-p3 setting 1: expected 5 integers"),
    ("@S\n@D1,0,1,2,3,4,5\n@E", "e-p3 setting 1: expected 5 integers"),
])
def test_bad_capture(report, reason):
    with pytest.raises(ValueError) as exc:
        pen.snapshot("e-p3", report)
    assert str(exc.value) == reason


@pytest.mark.parametrize("text,reason", [
    ("[]", "expected body and settings"),
    ('{"body":"e-p3"}', "expected body and settings"),
    ('{"body":[],"settings":{}}', "unknown body: []"),
    ('{"body":"E101","settings":{}}', "unknown body: E101"),
    ('{"body":"e-p3","settings":[1]}', "empty or invalid settings table"),
    ('{"body":"e-p3","settings":{"9":1,"9":2}}', "duplicate key: 9"),
    ('{"body":"e-p3","settings":{"-1":[]}}', "invalid setting ID: -1"),
    ('{"body":"e-p3","settings":{"1":5}}', "e-p3 setting 1: expected 5 integers"),
    ('{"body":"e-p3","settings":{"1":[1,2,3,4,true]}}', "e-p3 setting 1: expected 5 integers"),
    ('{"body":"e-p3","settings":{"1":[1,2,3,4,5.0]}}', "e-p3 setting 1: expected 5 integers"),
])
def test_bad_json(tmp_path, text, reason):
    path = tmp_path / "bad.json"
    path.write_text(text)
    with pytest.raises(ValueError) as exc:
        pen.load(path)
    assert str(exc.value) == reason


def test_different_models(tmp_path, capsys):
    files = []
    for body in ("e-p5", "e-pl8"):
        path = tmp_path / body
        path.write_text(json.dumps(pen.snapshot(body, report_for(body, {}))))
        files.append(str(path))
    with pytest.raises(SystemExit) as exc:
        pen.main(["diff", *files])
    assert exc.value.code == 2
    result = capsys.readouterr()
    assert result.err.endswith("error: cannot compare different camera models\n")
    assert not result.out


@pytest.mark.parametrize("args", [
    [], ["info", "e-pm2"], ["snapshot", "e-p1", "missing.txt"],
    ["diff", "missing.json", "other.json"],
])
def test_bad_command(args, capsys):
    with pytest.raises(SystemExit) as exc:
        pen.main(args)
    assert exc.value.code == 2
    result = capsys.readouterr()
    assert "error:" in result.err
    assert not result.out


def test_help_and_model_check_before_opening_report(capsys):
    with pytest.raises(SystemExit) as exc:
        pen.main(["--help"])
    assert exc.value.code == 0
    assert "Compare offline PEN settings reports" in capsys.readouterr().out
    with pytest.raises(SystemExit) as exc:
        pen.main(["snapshot", "e-pm2", "missing.txt"])
    assert exc.value.code == 2
    assert "invalid choice" in capsys.readouterr().err
