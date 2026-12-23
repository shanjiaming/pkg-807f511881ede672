"""Reopen the original four times. Run from any folder with Python >=3.10 and Blender."""

import json
import os
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
model = HERE.parent / "twin-tide.blend"
tool = os.environ.get("BLENDER", "blender")


def measure(case, source=model):
    cmd = [
        tool,
        "--background",
        "--factory-startup",
        "--disable-autoexec",
        "-t",
        "4",
        "--python-exit-code",
        "1",
        str(source),
        "-P",
        str(HERE / "measure.py"),
    ]
    done = subprocess.run(
        cmd,
        env={**os.environ, "TIDE_CASE": case},
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=100,
    )
    lines = done.stdout.splitlines()
    if done.returncode or "TIDE_OK " + case not in lines:
        raise RuntimeError("\n".join(lines[-12:]))
    (record,) = [s.removeprefix("TIDE_RESULT ") for s in lines if s.startswith("TIDE_RESULT ")]
    return json.loads(record)


def main():
    for case in ("baseline", "no_ball", "gap", "limit"):
        actual = measure(case)
        stored = json.loads((HERE / (case + ".json")).read_text())
        for key in ("tripped", "limits_deg", "case", "trigger_deg"):
            assert actual[key] == stored[key], (key, actual[key], stored[key])
        deltas = []
        for name, ref in stored["crossings"].items():
            for a, b in zip(ref, actual["crossings"][name], strict=True):
                assert (a is None) == (b is None)
                if a is not None:
                    deltas.append(abs(a - b))
        print(
            case,
            "tripped",
            sum(actual["tripped"].values()),
            "hands",
            [x["peak_deg"] for x in actual["hands"]],
            "max frame difference",
            max(deltas, default=0),
        )
    print("Four independent physical replays passed.")


if __name__ == "__main__":
    main()
