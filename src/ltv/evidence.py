"""What a strategy may see: plain data, no methods, no derived views."""

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True, eq=False)
class Evidence:
    """The whole of Market C as a Cohort, and the A/B reference frame unchanged."""

    cohort: pd.DataFrame
    reference: pd.DataFrame
