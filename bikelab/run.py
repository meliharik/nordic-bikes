"""Run every analysis for some cities, from the downloaded trips to the result files.

    python -m bikelab.run oslo bergen trondheim --data data --context context --out results
    python -m bikelab.run helsinki --only pipeline extras crowds

Each step runs in its own process, so its memory is free again for the next one. The forecasts take hours
on a laptop, everything else takes minutes.
"""

import argparse
import subprocess
import sys

STEPS = ["prepare", "pipeline", "extras", "exposure", "crowds", "destination", "graphs", "forecast"]


def command(step, city, a):
    base = [sys.executable, "-m"]
    where = ["--data", a.data, "--context", a.context]
    if step == "prepare":
        return base + ["bikelab.prepare", city] + where
    if step == "forecast":
        return base + ["bikelab.forecast", "ladder", city] + where + ["--out", a.out]
    if step == "graphs":  # only to draw them
        return base + ["bikelab.forecast", "graphs", city] + where + ["--out", a.out] if city == "tartu" else None
    if (step == "crowds" and city != "helsinki") or (step == "exposure" and city == "tartu"):
        return None
    return base + [f"bikelab.{step}", city] + where + ["--out", a.out]


if __name__ == "__main__":
    q = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    q.add_argument("city", nargs="+")
    q.add_argument("--data", default="data")
    q.add_argument("--context", default="context")
    q.add_argument("--out", default="results")
    q.add_argument("--only", nargs="+", choices=STEPS, default=STEPS)
    a = q.parse_args()
    for c in a.city:
        for s in STEPS:
            cmd = command(s, c, a) if s in a.only else None
            if cmd:
                print(f"== {c}: {s}", flush=True)
                subprocess.run(cmd, check=True)
