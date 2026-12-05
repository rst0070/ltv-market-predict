"""The 17 VTD horizons, in days."""

HORIZONS = (7, 14, 20, 30, 40, 50, 60, 90, 120, 150, 180, 210, 240, 270, 300, 330, 360)


def vtd_col(n: int) -> str:
    """The Cohort column holding cumulative VTD at horizon n."""
    return f"vtd_d{n}"
