"""Data loading utilities for raw and classified annotation CSVs."""

from pathlib import Path

import pandas as pd

DEFAULT_RAW_DATA = Path(__file__).parent.parent / "data" / "annotation-raw.csv"
DEFAULT_DATA = Path(__file__).parent.parent / "data" / "issues-classified.csv"


def load(path: Path) -> pd.DataFrame:
    """Load a CSV, stripping BOM, column-name whitespace, and cell whitespace."""
    df = pd.read_csv(path, encoding="utf-8-sig")
    df.columns = df.columns.str.strip()
    df = df.apply(lambda col: col.str.strip() if col.dtype == "object" else col)
    return df
