"""Deterministic NYC DOB Local Law 97 (1 RCNY § 103-14, 2024-2029) fuel-factor emissions math."""

from __future__ import annotations

import math
from typing import Any

# Statutory 2024-2029 GHG emission coefficients (1 RCNY § 103-14 / Admin Code § 28-320.3.1.1)
COEFF_ELECTRICITY_KWH_2024_2029 = 0.000288962  # tCO2e / kWh
KBTU_PER_KWH = 3.412141633

COEFF_NATURAL_GAS_KBTU = 0.00005311  # tCO2e / kBtu
COEFF_FUEL_OIL_2_KBTU = 0.00007421  # tCO2e / kBtu
COEFF_FUEL_OIL_4_KBTU = 0.00007529  # tCO2e / kBtu
COEFF_DISTRICT_STEAM_KBTU = 0.00004493  # tCO2e / kBtu

# Documented minor-fuel fallback coefficients (EPA / DOB lifecycle factors, tCO2e / kBtu)
COEFF_FUEL_OIL_1_KBTU = 0.00007325
COEFF_FUEL_OIL_5_6_KBTU = 0.00007510
COEFF_DIESEL_2_KBTU = 0.00007396
COEFF_PROPANE_KBTU = 0.00006287
COEFF_KEROSENE_KBTU = 0.00007520

# Multifamily Housing / ESPM limit for 2024-2029 compliance period
MULTIFAMILY_LIMIT_2024_2029_TCO2E_PER_SQFT = 0.00675


def _clean_num(val: float | int | None) -> float | None:
    if val is None:
        return None
    fval = float(val)
    if math.isnan(fval) or math.isinf(fval):
        return None
    return fval


def compute_ll97_emissions(
    *,
    electricity_kwh: float | None = None,
    electricity_kbtu: float | None = None,
    natural_gas_kbtu: float | None = None,
    fuel_oil_2_kbtu: float | None = None,
    fuel_oil_4_kbtu: float | None = None,
    district_steam_kbtu: float | None = None,
    fuel_oil_1_kbtu: float | None = None,
    fuel_oil_5_6_kbtu: float | None = None,
    diesel_2_kbtu: float | None = None,
    propane_kbtu: float | None = None,
    kerosene_kbtu: float | None = None,
    gfa_sqft: float | None = None,
) -> dict[str, Any]:
    """Deterministically recompute LL97 2024-2029 emissions from raw LL84 fuel fields."""
    elec_kwh = _clean_num(electricity_kwh)
    elec_kbtu = _clean_num(electricity_kbtu)
    if elec_kwh is None and elec_kbtu is not None:
        elec_kwh = elec_kbtu / KBTU_PER_KWH

    fuels = {
        "electricity": elec_kwh * COEFF_ELECTRICITY_KWH_2024_2029 if elec_kwh is not None else None,
        "natural_gas": (
            _clean_num(natural_gas_kbtu) * COEFF_NATURAL_GAS_KBTU
            if _clean_num(natural_gas_kbtu) is not None
            else None
        ),
        "fuel_oil_2": (
            _clean_num(fuel_oil_2_kbtu) * COEFF_FUEL_OIL_2_KBTU
            if _clean_num(fuel_oil_2_kbtu) is not None
            else None
        ),
        "fuel_oil_4": (
            _clean_num(fuel_oil_4_kbtu) * COEFF_FUEL_OIL_4_KBTU
            if _clean_num(fuel_oil_4_kbtu) is not None
            else None
        ),
        "district_steam": (
            _clean_num(district_steam_kbtu) * COEFF_DISTRICT_STEAM_KBTU
            if _clean_num(district_steam_kbtu) is not None
            else None
        ),
        "fuel_oil_1": (
            _clean_num(fuel_oil_1_kbtu) * COEFF_FUEL_OIL_1_KBTU
            if _clean_num(fuel_oil_1_kbtu) is not None
            else None
        ),
        "fuel_oil_5_6": (
            _clean_num(fuel_oil_5_6_kbtu) * COEFF_FUEL_OIL_5_6_KBTU
            if _clean_num(fuel_oil_5_6_kbtu) is not None
            else None
        ),
        "diesel_2": (
            _clean_num(diesel_2_kbtu) * COEFF_DIESEL_2_KBTU
            if _clean_num(diesel_2_kbtu) is not None
            else None
        ),
        "propane": (
            _clean_num(propane_kbtu) * COEFF_PROPANE_KBTU
            if _clean_num(propane_kbtu) is not None
            else None
        ),
        "kerosene": (
            _clean_num(kerosene_kbtu) * COEFF_KEROSENE_KBTU
            if _clean_num(kerosene_kbtu) is not None
            else None
        ),
    }

    present_terms = [v for v in fuels.values() if v is not None]
    recomputed_ghg = sum(present_terms) if present_terms else None

    clean_gfa = _clean_num(gfa_sqft)
    if clean_gfa is not None and clean_gfa > 0:
        limit_tco2e = clean_gfa * MULTIFAMILY_LIMIT_2024_2029_TCO2E_PER_SQFT
        intensity = recomputed_ghg / clean_gfa if recomputed_ghg is not None else None
        overshoot_tco2e = max(0.0, recomputed_ghg - limit_tco2e) if recomputed_ghg is not None else None
        overshoot_intensity = (
            intensity - MULTIFAMILY_LIMIT_2024_2029_TCO2E_PER_SQFT
            if intensity is not None
            else None
        )
    else:
        limit_tco2e = None
        intensity = None
        overshoot_tco2e = None
        overshoot_intensity = None

    return {
        "recomputed_ghg_tco2e": recomputed_ghg,
        "intensity_tco2e_sqft": intensity,
        "limit_2024_2029_tco2e": limit_tco2e,
        "overshoot_2024_2029_tco2e": overshoot_tco2e,
        "overshoot_intensity_tco2e_sqft": overshoot_intensity,
        "fuel_breakdown_tco2e": fuels,
    }
