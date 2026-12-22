"""Link one E068 lens-ring bench script; return its loadable sections to om-emu."""
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from elf_ops import sections


def scenario(variant, case):
    import scenarios
    if (variant, case) == ("5", "poll"):
        return scenarios.build(v5=True)
    if variant not in ("22", "23"):
        raise ValueError("unknown ring fixture")

    import scenarios20
    import scenarios22
    if variant == "23":
        import scenarios23
        trial, live, faults = scenarios23.Release, scenarios23.live, scenarios23.faults
        if case == "capture":
            return scenarios23.build()
    else:
        trial, live, faults = scenarios22.Manual, scenarios22.build, scenarios22.faults
    return {"live": live, "faults": faults, "timing": lambda: scenarios20.timing(trial),
            "restart": lambda: scenarios22.restart(trial)}[case]()


def main(root, variant, case):
    bench = root / "research_notes/E-P1 lens ring/test"
    sys.path.insert(0, str(bench))
    import scenarios
    script = scenario(variant, case)
    with tempfile.TemporaryDirectory(prefix="e068-ring-") as tmp:
        work = Path(tmp)
        # fake7.S includes queue, dispatcher and callback fragments from this file.
        (work / "b0.bin").write_bytes(sys.stdin.buffer.read())
        (work / "script.h").write_text(scenarios.header(script))
        # Run the existing GNU reference first. Never inherit mutation overrides.
        subprocess.run([bench / "run.sh", work], cwd=work, check=True, stdout=sys.stderr,
                       env={"PATH": os.defpath, "VARIANT": variant, "TOOLBIN": str(root / "build/toolchain/bin")})
        linked = sections((work / "test.elf").read_bytes())
        json.dump({"operations": len(script.ops), "sections": [
            [name, addr, base64.b64encode(data).decode()] for name, addr, data in linked
        ]}, sys.stdout)


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2], sys.argv[3])
