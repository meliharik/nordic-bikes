"""Add the height of every station and the likely route between every pair of stations.

python -m bikelab.prepare oslo bergen trondheim --data data --context context
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from .context import Dem
from .streets import load_streets, routes_between


def run(key, data, context):
    folder = Path(data) / key
    st = pd.read_csv(folder / "stations.csv", dtype={"id": str})
    st["elev"] = np.maximum(0, Dem(context, key)(st["lat"], st["lon"])).round(1)
    st.to_csv(folder / "stations.csv", index=False)
    feats, node, _ = routes_between(load_streets(context, key), st["lat"].to_numpy(), st["lon"].to_numpy())
    np.savez_compressed(folder / "routes.npz", **feats, node=node)
    print(key, len(st), "stations,", f"{feats['reachable'].mean():.1%} of the pairs are connected by streets")


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("city", nargs="+")
    a.add_argument("--data", default="data")
    a.add_argument("--context", default="context")
    a = a.parse_args()
    for c in a.city:
        run(c, a.data, a.context)
