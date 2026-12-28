"""Three helpers that everything else needs."""

import gzip
import json
from pathlib import Path

import numpy as np
import pandas as pd


def read_json(folder, name):
    """Read name.json, or name.json.gz when only the compressed file is there."""
    plain = Path(folder) / f"{name}.json"
    if plain.exists():
        return json.loads(plain.read_text(encoding="utf-8"))
    return json.loads(gzip.decompress((Path(folder) / f"{name}.json.gz").read_bytes()))


def day_number(s):
    """Days since 1970 for a date as text."""
    return int((pd.Timestamp(s) - pd.Timestamp(0)).days)


def clean_json(x):
    """Plain numbers with six digits, so result files stay small and readable."""
    if isinstance(x, dict):
        return {str(k): clean_json(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean_json(v) for v in x]
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else float(f"{float(x):.6g}")
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, np.ndarray):
        return clean_json(x.tolist())
    return x
