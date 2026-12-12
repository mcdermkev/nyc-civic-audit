-- Deterministic DuckDB pipeline for NYC Civic Audit (Bronx Pilot)
-- Expects temp views: raw_ll84, raw_hpd, raw_pluto, raw_cbl
-- Expects session variable: target_year (INTEGER)

CREATE OR REPLACE TEMP TABLE pluto_norm AS
SELECT
    REGEXP_REPLACE(REGEXP_REPLACE(TRIM(bbl), '\.0+$', ''), '[^0-9]', '', 'g') AS bbl_10,
    TRIM(borough) AS pluto_borough,
    TRIM(address) AS pluto_address,
    TRIM(bldgclass) AS pluto_bldgclass,
    TRIM(ownername) AS pluto_ownername,
    TRY_CAST(numbldgs AS INTEGER) AS pluto_numbldgs,
    TRY_CAST(unitsres AS INTEGER) AS pluto_unitsres,
    TRY_CAST(unitstotal AS INTEGER) AS pluto_unitstotal,
    TRY_CAST(yearbuilt AS INTEGER) AS pluto_yearbuilt,
    TRY_CAST(bldgarea AS DOUBLE) AS pluto_bldgarea,
    TRY_CAST(resarea AS DOUBLE) AS pluto_resarea,
    TRY_CAST(numfloors AS DOUBLE) AS pluto_numfloors
FROM raw_pluto
WHERE REGEXP_MATCHES(REGEXP_REPLACE(REGEXP_REPLACE(TRIM(bbl), '\.0+$', ''), '[^0-9]', '', 'g'), '^[1-5][0-9]{9}$')
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY REGEXP_REPLACE(REGEXP_REPLACE(TRIM(bbl), '\.0+$', ''), '[^0-9]', '', 'g')
    ORDER BY bbl
) = 1;

CREATE OR REPLACE TEMP TABLE ll84_campus_parents AS
SELECT DISTINCT TRIM(parent_property_id) AS parent_pid
FROM raw_ll84
WHERE TRY_CAST(report_year AS INTEGER) = getvariable('target_year')
  AND TRIM(COALESCE(parent_property_id, '')) != ''
  AND NOT LOWER(TRIM(COALESCE(parent_property_id, ''))) LIKE 'not applicable%';

CREATE OR REPLACE TEMP TABLE ll84_bronx_mf_base AS
WITH parsed AS (
    SELECT
        TRY_CAST(report_year AS INTEGER) AS report_year,
        TRIM(property_id) AS property_id,
        TRIM(COALESCE(property_name, '')) AS property_name,
        TRIM(COALESCE(parent_property_id, '')) AS parent_property_id,
        TRIM(COALESCE(parent_property_name, '')) AS parent_property_name,
        TRIM(COALESCE(borough, '')) AS raw_borough,
        TRIM(COALESCE(address_1, '')) AS address_1,
        TRIM(COALESCE(nyc_borough_block_and_lot, '')) AS raw_bbl,
        TRIM(COALESCE(nyc_building_identification, '')) AS raw_bin,
        TRIM(COALESCE(primary_property_type, '')) AS primary_property_type,
        TRIM(COALESCE(primary_property_type_self, '')) AS primary_property_type_self,
        TRIM(COALESCE(report_submission_date, '')) AS report_submission_date,
        TRIM(COALESCE(report_generation_date, '')) AS report_generation_date,
        TRIM(COALESCE(estimated_values_energy, '')) AS estimated_values_energy,
        TRIM(COALESCE(alert_energy_meter_has_gaps, '')) AS alert_energy_meter_has_gaps,
        TRIM(COALESCE(alert_energy_meter_has_less, '')) AS alert_energy_meter_has_less,
        TRY_CAST(NULLIF(NULLIF(TRIM(number_of_buildings), ''), 'Not Available') AS DOUBLE) AS ll84_number_of_buildings,
        TRY_CAST(NULLIF(NULLIF(TRIM(year_built), ''), 'Not Available') AS INTEGER) AS ll84_year_built,
        TRY_CAST(NULLIF(NULLIF(TRIM(property_gfa_self_reported), ''), 'Not Available') AS DOUBLE) AS property_gfa_self_reported,
        TRY_CAST(NULLIF(NULLIF(TRIM(multifamily_housing_total), ''), 'Not Available') AS DOUBLE) AS ll84_total_units,
        TRY_CAST(NULLIF(NULLIF(TRIM(site_eui_kbtu_ft), ''), 'Not Available') AS DOUBLE) AS site_eui_kbtu_ft,
        TRY_CAST(NULLIF(NULLIF(TRIM(weather_normalized_site_eui), ''), 'Not Available') AS DOUBLE) AS weather_normalized_site_eui,
        TRY_CAST(NULLIF(NULLIF(TRIM(total_location_based_ghg), ''), 'Not Available') AS DOUBLE) AS reported_ghg_tco2e,
        TRY_CAST(NULLIF(NULLIF(TRIM(electricity_use_grid_purchase_1), ''), 'Not Available') AS DOUBLE) AS electricity_kwh_raw,
        TRY_CAST(NULLIF(NULLIF(TRIM(electricity_use_grid_purchase), ''), 'Not Available') AS DOUBLE) AS electricity_kbtu_raw,
        TRY_CAST(NULLIF(NULLIF(TRIM(natural_gas_use_kbtu), ''), 'Not Available') AS DOUBLE) AS natural_gas_kbtu,
        TRY_CAST(NULLIF(NULLIF(TRIM(fuel_oil_2_use_kbtu), ''), 'Not Available') AS DOUBLE) AS fuel_oil_2_kbtu,
        TRY_CAST(NULLIF(NULLIF(TRIM(fuel_oil_4_use_kbtu), ''), 'Not Available') AS DOUBLE) AS fuel_oil_4_kbtu,
        TRY_CAST(NULLIF(NULLIF(TRIM(district_steam_use_kbtu), ''), 'Not Available') AS DOUBLE) AS district_steam_kbtu,
        TRY_CAST(NULLIF(NULLIF(TRIM(fuel_oil_1_use_kbtu), ''), 'Not Available') AS DOUBLE) AS fuel_oil_1_kbtu,
        TRY_CAST(NULLIF(NULLIF(TRIM(fuel_oil_5_6_use_kbtu), ''), 'Not Available') AS DOUBLE) AS fuel_oil_5_6_kbtu,
        TRY_CAST(NULLIF(NULLIF(TRIM(diesel_2_use_kbtu), ''), 'Not Available') AS DOUBLE) AS diesel_2_kbtu,
        TRY_CAST(NULLIF(NULLIF(TRIM(propane_use_kbtu), ''), 'Not Available') AS DOUBLE) AS propane_kbtu,
        TRY_CAST(NULLIF(NULLIF(TRIM(kerosene_use_kbtu), ''), 'Not Available') AS DOUBLE) AS kerosene_kbtu
    FROM raw_ll84
    WHERE TRY_CAST(report_year AS INTEGER) = getvariable('target_year')
      AND (
          UPPER(TRIM(COALESCE(borough, ''))) IN (
              COALESCE(CAST(getvariable('target_boro_name') AS VARCHAR), 'BRONX'),
              COALESCE(CAST(getvariable('target_boro_alt_name') AS VARCHAR), 'BRONX')
          )
          OR (
              NULLIF(TRIM(COALESCE(borough, '')), '') IS NULL
              AND (
                  TRIM(COALESCE(nyc_borough_block_and_lot, '')) LIKE COALESCE(CAST(getvariable('target_boro_prefix') AS VARCHAR), '2') || '%'
                  OR TRIM(COALESCE(nyc_building_identification, '')) LIKE COALESCE(CAST(getvariable('target_boro_prefix') AS VARCHAR), '2') || '%'
              )
          )
      )
      AND LOWER(TRIM(COALESCE(NULLIF(NULLIF(TRIM(primary_property_type), ''), 'Not Available'), primary_property_type_self))) = 'multifamily housing'
),
normalized AS (
    SELECT
        p.*,
        (p.parent_property_id != '' AND NOT LOWER(p.parent_property_id) LIKE 'not applicable%') AS has_campus_parent,
        (cp.parent_pid IS NOT NULL) AS is_campus_parent_self,
        (
            REGEXP_MATCHES(p.raw_bin, '[;,/]')
            OR LEN(STRING_SPLIT(REGEXP_REPLACE(TRIM(p.raw_bin), '\s+', ' ', 'g'), ' ')) > 1
        ) AS is_multi_bin_delim,
        (
            REGEXP_MATCHES(p.raw_bbl, '[;,/]')
            OR LEN(STRING_SPLIT(REGEXP_REPLACE(TRIM(p.raw_bbl), '\s+', ' ', 'g'), ' ')) > 1
        ) AS is_multi_bbl_delim,
        REGEXP_REPLACE(REGEXP_REPLACE(p.raw_bin, '\.0+$', ''), '[^0-9]', '', 'g') AS bin_digits,
        REGEXP_REPLACE(REGEXP_REPLACE(p.raw_bbl, '\.0+$', ''), '[^0-9]', '', 'g') AS bbl_digits,
        COALESCE(p.electricity_kwh_raw, p.electricity_kbtu_raw / 3.412141633) AS electricity_kwh_eff
    FROM parsed p
    LEFT JOIN ll84_campus_parents cp
      ON p.property_id = cp.parent_pid
)
SELECT
    n.*,
    CASE
        WHEN NOT n.is_multi_bin_delim
             AND REGEXP_MATCHES(n.bin_digits, '^[1-5][0-9]{6}$')
             AND n.bin_digits NOT IN ('1000000','2000000','3000000','4000000','5000000','1999999','2999999','3999999','4999999','5999999')
        THEN n.bin_digits
        ELSE NULL
    END AS bin_7,
    CASE
        WHEN NOT n.is_multi_bbl_delim
             AND REGEXP_MATCHES(n.bbl_digits, '^[1-5][0-9]{9}$')
        THEN n.bbl_digits
        ELSE NULL
    END AS bbl_10,
    CASE
        WHEN n.is_multi_bin_delim THEN 'multi_bin_delimiter'
        WHEN NULLIF(n.raw_bin, '') IS NULL OR LOWER(n.raw_bin) = 'not available' THEN 'missing_bin'
        WHEN NOT REGEXP_MATCHES(n.bin_digits, '^[1-5][0-9]{6}$')
             OR n.bin_digits IN ('1000000','2000000','3000000','4000000','5000000','1999999','2999999','3999999','4999999','5999999')
        THEN 'invalid_or_placeholder_bin'
        ELSE 'valid'
    END AS bin_issue_type,
    (
        n.has_campus_parent
        OR n.is_campus_parent_self
        OR COALESCE(n.ll84_number_of_buildings, 1) > 1
    ) AS flag_campus,
    (
        n.is_multi_bin_delim
        OR NOT REGEXP_MATCHES(n.bin_digits, '^[1-5][0-9]{6}$')
        OR n.bin_digits IN ('1000000','2000000','3000000','4000000','5000000','1999999','2999999','3999999','4999999','5999999')
    ) AS flag_multi_or_invalid_bin,
    -- Deterministic LL97 2024-2029 emissions (1 RCNY § 103-14)
    CASE
        WHEN n.electricity_kwh_eff IS NOT NULL
          OR n.natural_gas_kbtu IS NOT NULL
          OR n.fuel_oil_2_kbtu IS NOT NULL
          OR n.fuel_oil_4_kbtu IS NOT NULL
          OR n.district_steam_kbtu IS NOT NULL
          OR n.fuel_oil_1_kbtu IS NOT NULL
          OR n.fuel_oil_5_6_kbtu IS NOT NULL
          OR n.diesel_2_kbtu IS NOT NULL
          OR n.propane_kbtu IS NOT NULL
          OR n.kerosene_kbtu IS NOT NULL
        THEN (
            COALESCE(n.electricity_kwh_eff * 0.000288962, 0.0)
            + COALESCE(n.natural_gas_kbtu * 0.00005311, 0.0)
            + COALESCE(n.fuel_oil_2_kbtu * 0.00007421, 0.0)
            + COALESCE(n.fuel_oil_4_kbtu * 0.00007529, 0.0)
            + COALESCE(n.district_steam_kbtu * 0.00004493, 0.0)
            + COALESCE(n.fuel_oil_1_kbtu * 0.00007325, 0.0)
            + COALESCE(n.fuel_oil_5_6_kbtu * 0.00007510, 0.0)
            + COALESCE(n.diesel_2_kbtu * 0.00007396, 0.0)
            + COALESCE(n.propane_kbtu * 0.00006287, 0.0)
            + COALESCE(n.kerosene_kbtu * 0.00007520, 0.0)
        )
        ELSE NULL
    END AS ll97_ghg_recomputed_tco2e
FROM normalized n;

CREATE OR REPLACE TEMP TABLE exclusion_ledger AS
WITH joined AS (
    SELECT
        b.*,
        pl.bbl_10 AS pluto_bbl_10,
        pl.pluto_address,
        pl.pluto_bldgclass,
        pl.pluto_ownername,
        pl.pluto_numbldgs,
        pl.pluto_unitsres,
        pl.pluto_unitstotal,
        pl.pluto_yearbuilt,
        pl.pluto_bldgarea,
        pl.pluto_resarea,
        pl.pluto_numfloors,
        COALESCE(b.property_gfa_self_reported, pl.pluto_bldgarea) AS effective_gfa_sqft,
        (pl.bbl_10 IS NULL) AS flag_missing_pluto,
        (pl.bbl_10 IS NOT NULL AND (pl.pluto_numbldgs IS NULL OR pl.pluto_numbldgs != 1)) AS flag_pluto_multi_bldg,
        (pl.bbl_10 IS NOT NULL AND (pl.pluto_unitsres IS NULL OR pl.pluto_unitsres <= 0)) AS flag_zero_units,
        (b.site_eui_kbtu_ft IS NULL) AS flag_missing_eui,
        (b.site_eui_kbtu_ft IS NOT NULL AND (b.site_eui_kbtu_ft <= 0 OR b.site_eui_kbtu_ft > 1000)) AS flag_implausible_eui,
        (b.site_eui_kbtu_ft IS NOT NULL AND b.site_eui_kbtu_ft > 500) AS flag_eui_gt_500_audit
    FROM ll84_bronx_mf_base b
    LEFT JOIN pluto_norm pl
      ON b.bbl_10 = pl.bbl_10
),
pre_reason AS (
    SELECT
        j.*,
        CASE
            WHEN j.flag_campus THEN 'campus_parent_or_child'
            WHEN j.flag_multi_or_invalid_bin THEN 'multi_bin_string'
            WHEN j.flag_missing_pluto THEN 'missing_pluto_match'
            WHEN j.flag_pluto_multi_bldg THEN 'pluto_multi_building_lot'
            WHEN j.flag_zero_units THEN 'zero_or_missing_units'
            WHEN j.flag_missing_eui THEN 'missing_site_eui'
            WHEN j.flag_implausible_eui THEN 'implausible_site_eui_le0_or_gt1000'
            ELSE 'candidate_included'
        END AS pre_exclusion_reason
    FROM joined j
),
dedup_ranked AS (
    SELECT
        p.*,
        CASE
            WHEN p.pre_exclusion_reason = 'candidate_included'
            THEN ROW_NUMBER() OVER (
                PARTITION BY p.bin_7, p.pre_exclusion_reason
                ORDER BY
                    TRY_CAST(NULLIF(p.report_submission_date, '') AS TIMESTAMP) DESC NULLS LAST,
                    TRY_CAST(NULLIF(p.report_generation_date, '') AS TIMESTAMP) DESC NULLS LAST,
                    TRY_CAST(p.property_id AS BIGINT) DESC NULLS LAST
            )
            ELSE 1
        END AS bin_rank
    FROM pre_reason p
)
SELECT
    d.*,
    CASE
        WHEN d.pre_exclusion_reason = 'candidate_included' AND d.bin_rank = 1 THEN 'included'
        WHEN d.pre_exclusion_reason = 'candidate_included' AND d.bin_rank > 1 THEN 'duplicate_bin_in_ll84'
        ELSE d.pre_exclusion_reason
    END AS exclusion_reason,
    (d.ll97_ghg_recomputed_tco2e / NULLIF(d.effective_gfa_sqft, 0)) AS ll97_intensity_tco2e_sqft,
    (0.00675 * d.effective_gfa_sqft) AS ll97_limit_2024_2029_tco2e,
    GREATEST(0.0, d.ll97_ghg_recomputed_tco2e - (0.00675 * d.effective_gfa_sqft)) AS ll97_overshoot_2024_2029_tco2e,
    ((d.ll97_ghg_recomputed_tco2e / NULLIF(d.effective_gfa_sqft, 0)) - 0.00675) AS ll97_overshoot_intensity_tco2e_sqft,
    (d.ll97_ghg_recomputed_tco2e - d.reported_ghg_tco2e) AS ll97_vs_reported_ghg_delta
FROM dedup_ranked d;

CREATE OR REPLACE TEMP TABLE hpd_by_bin AS
WITH norm AS (
    SELECT
        REGEXP_REPLACE(REGEXP_REPLACE(TRIM(COALESCE(bin, '')), '\.0+$', ''), '[^0-9]', '', 'g') AS bin_7,
        UPPER(TRIM(COALESCE(class, ''))) AS vclass,
        LOWER(TRIM(COALESCE(violationstatus, ''))) AS vstatus,
        UPPER(TRIM(COALESCE(currentstatus, ''))) AS cstatus
    FROM raw_hpd
),
valid_bin AS (
    SELECT
        bin_7,
        vclass,
        (vstatus = 'open' AND NOT (cstatus LIKE '%NO ACCESS%')) AS is_open_active,
        (vstatus = 'open' AND (cstatus LIKE '%NO ACCESS%')) AS is_open_no_access,
        (vstatus = 'open') AS is_open,
        (vstatus IN ('close', 'closed') AND (cstatus LIKE '%CERTIF%')) AS is_closed_certified,
        (vstatus IN ('close', 'closed') AND NOT (cstatus LIKE '%CERTIF%')) AS is_closed_other,
        (vstatus IN ('close', 'closed')) AS is_closed
    FROM norm
    WHERE REGEXP_MATCHES(bin_7, '^[1-5][0-9]{6}$')
      AND bin_7 NOT IN ('1000000','2000000','3000000','4000000','5000000','1999999','2999999','3999999','4999999','5999999')
)
SELECT
    bin_7,
    COUNT(*) AS hpd_total_all,
    SUM(CASE WHEN is_open THEN 1 ELSE 0 END) AS hpd_open_all,
    SUM(CASE WHEN is_open_active THEN 1 ELSE 0 END) AS hpd_open_active_all,
    SUM(CASE WHEN is_open_no_access THEN 1 ELSE 0 END) AS hpd_open_no_access_all,
    SUM(CASE WHEN is_closed THEN 1 ELSE 0 END) AS hpd_closed_all,
    SUM(CASE WHEN vclass = 'A' AND is_open THEN 1 ELSE 0 END) AS open_class_a,
    SUM(CASE WHEN vclass = 'A' AND is_open_active THEN 1 ELSE 0 END) AS open_active_class_a,
    SUM(CASE WHEN vclass = 'A' AND is_open_no_access THEN 1 ELSE 0 END) AS open_no_access_class_a,
    SUM(CASE WHEN vclass = 'A' AND is_closed THEN 1 ELSE 0 END) AS closed_class_a,
    SUM(CASE WHEN vclass = 'B' AND is_open THEN 1 ELSE 0 END) AS open_class_b,
    SUM(CASE WHEN vclass = 'B' AND is_open_active THEN 1 ELSE 0 END) AS open_active_class_b,
    SUM(CASE WHEN vclass = 'B' AND is_open_no_access THEN 1 ELSE 0 END) AS open_no_access_class_b,
    SUM(CASE WHEN vclass = 'B' AND is_closed THEN 1 ELSE 0 END) AS closed_class_b,
    SUM(CASE WHEN vclass = 'C' AND is_open THEN 1 ELSE 0 END) AS open_class_c,
    SUM(CASE WHEN vclass = 'C' AND is_open_active THEN 1 ELSE 0 END) AS open_active_class_c,
    SUM(CASE WHEN vclass = 'C' AND is_open_no_access THEN 1 ELSE 0 END) AS open_no_access_class_c,
    SUM(CASE WHEN vclass = 'C' AND is_closed THEN 1 ELSE 0 END) AS closed_class_c,
    SUM(CASE WHEN vclass = 'C' AND is_closed_certified THEN 1 ELSE 0 END) AS closed_certified_class_c,
    SUM(CASE WHEN vclass = 'C' AND is_closed_other THEN 1 ELSE 0 END) AS closed_other_class_c
FROM valid_bin
GROUP BY bin_7;

CREATE OR REPLACE TEMP TABLE cbl_dedup AS
SELECT
    bin_7,
    bbl_10 AS cbl_bbl_10,
    ll97_pathway_col_c AS cbl_ll97_pathway_col_c,
    ll97_pathway_col_d AS cbl_ll97_pathway_col_d,
    ll84_coverage_col_e AS cbl_ll84_coverage_col_e,
    ll84_coverage_col_f AS cbl_ll84_coverage_col_f
FROM raw_cbl
WHERE bin_7 IS NOT NULL
QUALIFY ROW_NUMBER() OVER (PARTITION BY bin_7 ORDER BY bbl_10 NULLS LAST) = 1;

CREATE OR REPLACE TEMP TABLE bronx_bin_audit AS
SELECT
    e.report_year,
    e.property_id,
    e.property_name,
    e.bin_7,
    e.bbl_10,
    e.address_1,
    e.pluto_address,
    e.pluto_bldgclass,
    e.pluto_ownername,
    e.pluto_numbldgs,
    e.pluto_unitsres,
    e.pluto_unitstotal,
    e.pluto_yearbuilt,
    CASE
        WHEN e.pluto_yearbuilt IS NOT NULL AND e.pluto_yearbuilt > 0 AND e.pluto_yearbuilt < 1940 THEN 'pre-1940'
        WHEN e.pluto_yearbuilt BETWEEN 1940 AND 1979 THEN '1940-1979'
        WHEN e.pluto_yearbuilt >= 1980 THEN '1980+'
        ELSE 'unknown'
    END AS era,
    e.pluto_bldgarea,
    e.pluto_resarea,
    e.pluto_numfloors,
    e.effective_gfa_sqft,
    e.site_eui_kbtu_ft,
    e.weather_normalized_site_eui,
    e.reported_ghg_tco2e,
    e.ll97_ghg_recomputed_tco2e,
    e.ll97_intensity_tco2e_sqft,
    e.ll97_limit_2024_2029_tco2e,
    e.ll97_overshoot_2024_2029_tco2e,
    e.ll97_overshoot_intensity_tco2e_sqft,
    e.ll97_vs_reported_ghg_delta,
    e.flag_eui_gt_500_audit,
    e.estimated_values_energy,
    e.alert_energy_meter_has_gaps,
    e.alert_energy_meter_has_less,
    c.cbl_ll97_pathway_col_c,
    c.cbl_ll97_pathway_col_d,
    c.cbl_ll84_coverage_col_e,
    c.cbl_ll84_coverage_col_f,
    COALESCE(h.hpd_total_all, 0) AS hpd_total_all,
    COALESCE(h.hpd_open_all, 0) AS hpd_open_all,
    COALESCE(h.hpd_open_active_all, 0) AS hpd_open_active_all,
    COALESCE(h.hpd_open_no_access_all, 0) AS hpd_open_no_access_all,
    COALESCE(h.hpd_closed_all, 0) AS hpd_closed_all,
    COALESCE(h.open_class_a, 0) AS open_class_a,
    COALESCE(h.open_active_class_a, 0) AS open_active_class_a,
    COALESCE(h.open_no_access_class_a, 0) AS open_no_access_class_a,
    COALESCE(h.closed_class_a, 0) AS closed_class_a,
    COALESCE(h.open_class_b, 0) AS open_class_b,
    COALESCE(h.open_active_class_b, 0) AS open_active_class_b,
    COALESCE(h.open_no_access_class_b, 0) AS open_no_access_class_b,
    COALESCE(h.closed_class_b, 0) AS closed_class_b,
    COALESCE(h.open_class_c, 0) AS open_class_c,
    COALESCE(h.open_active_class_c, 0) AS open_active_class_c,
    COALESCE(h.open_no_access_class_c, 0) AS open_no_access_class_c,
    COALESCE(h.closed_class_c, 0) AS closed_class_c,
    COALESCE(h.closed_certified_class_c, 0) AS closed_certified_class_c,
    COALESCE(h.closed_other_class_c, 0) AS closed_other_class_c,
    (COALESCE(h.open_class_c, 0)::DOUBLE / e.pluto_unitsres) AS open_class_c_per_unit,
    (COALESCE(h.open_active_class_c, 0)::DOUBLE / e.pluto_unitsres) AS open_active_class_c_per_unit,
    (COALESCE(h.open_no_access_class_c, 0)::DOUBLE / e.pluto_unitsres) AS open_no_access_class_c_per_unit,
    (COALESCE(h.closed_class_c, 0)::DOUBLE / e.pluto_unitsres) AS closed_class_c_per_unit,
    (COALESCE(h.open_class_a, 0)::DOUBLE / e.pluto_unitsres) AS open_class_a_per_unit,
    (COALESCE(h.open_class_b, 0)::DOUBLE / e.pluto_unitsres) AS open_class_b_per_unit
FROM exclusion_ledger e
LEFT JOIN hpd_by_bin h
  ON e.bin_7 = h.bin_7
LEFT JOIN cbl_dedup c
  ON e.bin_7 = c.bin_7
WHERE e.exclusion_reason = 'included';

CREATE OR REPLACE TEMP TABLE bronx_campus_ledger AS
SELECT
    report_year,
    property_id,
    property_name,
    parent_property_id,
    parent_property_name,
    raw_bin,
    raw_bbl,
    bin_7,
    bbl_10,
    bin_issue_type,
    exclusion_reason,
    ll84_number_of_buildings,
    pluto_numbldgs,
    pluto_unitsres,
    effective_gfa_sqft,
    site_eui_kbtu_ft,
    reported_ghg_tco2e,
    ll97_ghg_recomputed_tco2e,
    ll97_overshoot_2024_2029_tco2e,
    flag_campus,
    flag_multi_or_invalid_bin,
    flag_pluto_multi_bldg,
    flag_eui_gt_500_audit
FROM exclusion_ledger
WHERE exclusion_reason IN ('campus_parent_or_child', 'multi_bin_string', 'pluto_multi_building_lot');
