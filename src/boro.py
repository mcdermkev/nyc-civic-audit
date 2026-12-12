"""Borough parameterization registry for citywide NYC civic audit (1=MN, 2=BX, 3=BK, 4=QN, 5=SI)."""

from __future__ import annotations

import argparse
from dataclasses import dataclass

ALL_SENTINEL_BINS: tuple[str, ...] = (
    "1000000",
    "2000000",
    "3000000",
    "4000000",
    "5000000",
    "1999999",
    "2999999",
    "3999999",
    "4999999",
    "5999999",
)


@dataclass(frozen=True)
class BoroughSpec:
    """Canonical NYC borough identifiers, Socrata/PLUTO filters, and artifact filenames."""

    code: int
    code_str: str
    slug: str
    name_upper: str
    name_alt_upper: str
    name_title: str
    pluto_code: str
    dob_jobs_upper: str

    @property
    def sentinel_bins(self) -> tuple[str, str]:
        return (f"{self.code}000000", f"{self.code}999999")

    @property
    def sentinel_bins_sql(self) -> str:
        lo, hi = self.sentinel_bins
        return f"('{lo}', '{hi}')"

    @property
    def bin_regex(self) -> str:
        return f"^{self.code}[0-9]{{6}}$"

    @property
    def bbl_regex(self) -> str:
        return f"^{self.code}[0-9]{{9}}$"

    @property
    def bin_like(self) -> str:
        return f"{self.code}%"

    @property
    def bbl_like(self) -> str:
        return f"{self.code}%"

    @property
    def ll84_socrata_where(self) -> str:
        if self.name_alt_upper == self.name_upper:
            return (
                f"upper(borough)='{self.name_upper}' "
                f"OR nyc_borough_block_and_lot like '{self.code}%' "
                f"OR nyc_building_identification like '{self.code}%'"
            )
        return (
            f"upper(borough) IN ('{self.name_upper}','{self.name_alt_upper}') "
            f"OR nyc_borough_block_and_lot like '{self.code}%' "
            f"OR nyc_building_identification like '{self.code}%'"
        )

    @property
    def ll84_filename(self) -> str:
        return f"ll84_{self.slug}.parquet"

    @property
    def hpd_filename(self) -> str:
        return f"hpd_{self.slug}.parquet"

    @property
    def pluto_filename(self) -> str:
        return f"pluto_{self.slug}.parquet"

    @property
    def reg_filename(self) -> str:
        return f"hpd_registrations_{self.slug}.parquet"

    @property
    def comp_filename(self) -> str:
        return f"hpd_complaints_{self.slug}.parquet"

    @property
    def vac_filename(self) -> str:
        return f"hpd_vacate_orders_{self.slug}.parquet"

    @property
    def dob_jobs_filename(self) -> str:
        return f"dob_major_jobs_{self.slug}.parquet"

    @property
    def audit_filename(self) -> str:
        return f"{self.slug}_bin_audit.parquet"

    @property
    def campus_ledger_filename(self) -> str:
        return f"{self.slug}_campus_ledger.parquet"

    @property
    def briefing_filename(self) -> str:
        return f"{self.slug}_briefing.md"

    @property
    def cbl_nonfilers_filename(self) -> str:
        return f"cbl_nonfilers_{self.slug}.parquet"


BOROUGHS: dict[int, BoroughSpec] = {
    1: BoroughSpec(
        code=1,
        code_str="1",
        slug="manhattan",
        name_upper="MANHATTAN",
        name_alt_upper="MANHATTAN",
        name_title="Manhattan",
        pluto_code="MN",
        dob_jobs_upper="MANHATTAN",
    ),
    2: BoroughSpec(
        code=2,
        code_str="2",
        slug="bronx",
        name_upper="BRONX",
        name_alt_upper="BRONX",
        name_title="Bronx",
        pluto_code="BX",
        dob_jobs_upper="BRONX",
    ),
    3: BoroughSpec(
        code=3,
        code_str="3",
        slug="brooklyn",
        name_upper="BROOKLYN",
        name_alt_upper="BROOKLYN",
        name_title="Brooklyn",
        pluto_code="BK",
        dob_jobs_upper="BROOKLYN",
    ),
    4: BoroughSpec(
        code=4,
        code_str="4",
        slug="queens",
        name_upper="QUEENS",
        name_alt_upper="QUEENS",
        name_title="Queens",
        pluto_code="QN",
        dob_jobs_upper="QUEENS",
    ),
    5: BoroughSpec(
        code=5,
        code_str="5",
        slug="staten_island",
        name_upper="STATEN ISLAND",
        name_alt_upper="STATEN IS",
        name_title="Staten Island",
        pluto_code="SI",
        dob_jobs_upper="STATEN ISLAND",
    ),
}


def get_borough(boro: int | str) -> BoroughSpec:
    """Return BoroughSpec for integer/string borough code 1..5, raising ValueError if invalid."""
    try:
        code = int(boro)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid borough code: {boro!r} (expected 1..5)") from exc
    if code not in BOROUGHS:
        raise ValueError(f"Unsupported borough code: {code} (expected 1..5)")
    return BOROUGHS[code]


def add_boro_argument(parser: argparse.ArgumentParser) -> None:
    """Register standard --boro CLI option (1=MN, 2=BX, 3=BK, 4=QN, 5=SI; default=2)."""
    parser.add_argument(
        "--boro",
        type=int,
        choices=(1, 2, 3, 4, 5),
        default=2,
        help="NYC borough code: 1=Manhattan, 2=Bronx (default), 3=Brooklyn, 4=Queens, 5=Staten Island",
    )
