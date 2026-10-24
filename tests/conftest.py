import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent))
from fixtures import COLUMN_TYPES, ROOT  # noqa: E402

from dq_agent.profiler import ColumnProfile, Profile, TableProfile  # noqa: E402


def local_profile() -> Profile:
    """Profile built from the local CSVs (offline stand-in for profiler.profile; same shape)."""
    tables = {}
    for t, cols in COLUMN_TYPES.items():
        df = pd.read_csv(ROOT / "data" / f"{t}.csv", dtype=str, keep_default_na=False, na_values=[r"\N"])
        out = {}
        for c, typ in cols.items():
            s = df[c]
            nn = s.dropna()
            mn = mx = None
            if typ in ("INT64", "FLOAT64"):
                v = pd.to_numeric(nn)
                mn, mx = str(v.min()), str(v.max())
            elif typ == "DATE":
                mn, mx = nn.min(), nn.max()
            out[c] = ColumnProfile(name=c, type=typ, null_count=int(s.isna().sum()),
                                   null_pct=round(100 * s.isna().mean(), 2),
                                   blank_count=int((nn.str.strip() == "").sum()) if typ == "STRING" else 0,
                                   distinct_count=int(nn.nunique()), min=mn, max=mx)
        tables[t] = TableProfile(name=t, row_count=len(df), columns=out)
    return Profile(dataset="local_csv", masking_mode="none", tables=tables)


@pytest.fixture(scope="session")
def profile() -> Profile:
    return local_profile()
