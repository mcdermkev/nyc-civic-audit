"""RT-4 Blind Gold-Set Unsealing & Deterministic Statute Classifier Baseline Evaluator."""

from __future__ import annotations

import argparse
import json
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from src.receipts import make_entry, sha256_file, utc_now_iso, verify_manifest
from src.statute_classifier import CATEGORIES, classify_hmc_violation

REPO_ROOT = Path(__file__).resolve().parent.parent
EXPECTED_LABELED_SHA256 = "2853011b4140eb8db161a7ff9179beb1af571bc7d9048a51a4ea8f676ccc73cb"
GUIDANCE_GOLD_IDS = ("1", "3", "146", "147", "148")
THERMAL_CATEGORIES = frozenset(("heating_hot_water", "envelope_moisture_mold"))
BOOTSTRAP_B = 2000
BOOTSTRAP_SEED = 42


def _git_head() -> str:
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=True,
        )
        return proc.stdout.strip()
    except Exception:
        return "UNKNOWN"


def _compute_metrics_from_indices(
    y_true_idx: np.ndarray,
    y_pred_idx: np.ndarray,
    n_classes: int,
) -> tuple[np.ndarray, list[dict[str, Any]], float, float, float, float]:
    """Compute confusion matrix, per-class P/R/F1, accuracy, macro-F1, weighted-F1, and Cohen's kappa."""
    cm = np.zeros((n_classes, n_classes), dtype=np.int64)
    np.add.at(cm, (y_true_idx, y_pred_idx), 1)

    total = int(cm.sum())
    tp = np.diag(cm).astype(np.float64)
    support = cm.sum(axis=1).astype(np.float64)
    predicted = cm.sum(axis=0).astype(np.float64)
    fp = predicted - tp
    fn = support - tp

    precision = np.divide(tp, predicted, out=np.zeros(n_classes, dtype=np.float64), where=predicted > 0)
    recall = np.divide(tp, support, out=np.zeros(n_classes, dtype=np.float64), where=support > 0)
    denom = precision + recall
    f1 = np.divide(2.0 * precision * recall, denom, out=np.zeros(n_classes, dtype=np.float64), where=denom > 0)

    accuracy = float(tp.sum() / total) if total > 0 else 0.0
    macro_f1 = float(np.mean(f1))
    weighted_f1 = float(np.sum(f1 * support) / total) if total > 0 else 0.0

    p_e = float(np.sum(support * predicted) / (total * total)) if total > 0 else 0.0
    cohens_kappa = float((accuracy - p_e) / (1.0 - p_e)) if (1.0 - p_e) > 0 else 0.0

    per_cat: list[dict[str, Any]] = []
    for idx, cat in enumerate(CATEGORIES[:n_classes]):
        per_cat.append(
            {
                "category": cat,
                "support": int(support[idx]),
                "predicted": int(predicted[idx]),
                "tp": int(tp[idx]),
                "fp": int(fp[idx]),
                "fn": int(fn[idx]),
                "precision": float(precision[idx]),
                "recall": float(recall[idx]),
                "f1": float(f1[idx]),
            }
        )

    return cm, per_cat, accuracy, macro_f1, weighted_f1, cohens_kappa


def _bootstrap_ci(
    y_true_idx: np.ndarray,
    y_pred_idx: np.ndarray,
    n_classes: int,
    n_boot: int = BOOTSTRAP_B,
    seed: int = BOOTSTRAP_SEED,
) -> dict[str, dict[str, float]]:
    """Bootstrap 95% CIs (B=2000, seed=42) for macro-F1 and Cohen's kappa."""
    rng = np.random.default_rng(seed)
    n = len(y_true_idx)
    macro_f1_draws = np.empty(n_boot, dtype=np.float64)
    kappa_draws = np.empty(n_boot, dtype=np.float64)

    for b in range(n_boot):
        sample_idx = rng.integers(0, n, size=n)
        _, _, _, mf1, _, kappa = _compute_metrics_from_indices(
            y_true_idx[sample_idx],
            y_pred_idx[sample_idx],
            n_classes=n_classes,
        )
        macro_f1_draws[b] = mf1
        kappa_draws[b] = kappa

    return {
        "macro_f1": {
            "ci95_low": float(np.percentile(macro_f1_draws, 2.5)),
            "ci95_high": float(np.percentile(macro_f1_draws, 97.5)),
            "boot_mean": float(np.mean(macro_f1_draws)),
            "boot_sd": float(np.std(macro_f1_draws, ddof=1)),
        },
        "cohens_kappa": {
            "ci95_low": float(np.percentile(kappa_draws, 2.5)),
            "ci95_high": float(np.percentile(kappa_draws, 97.5)),
            "boot_mean": float(np.mean(kappa_draws)),
            "boot_sd": float(np.std(kappa_draws, ddof=1)),
        },
    }


def _evaluate_cohort(df: pl.DataFrame, cohort_name: str) -> dict[str, Any]:
    """Compute all multiclass, bootstrap, stratum, and binary thermal metrics for a cohort."""
    cat_to_idx = {cat: idx for idx, cat in enumerate(CATEGORIES)}
    y_true_list = df["human_label"].to_list()
    y_pred_list = df["deterministic_label"].to_list()

    y_true_idx = np.array([cat_to_idx[c] for c in y_true_list], dtype=np.int64)
    y_pred_idx = np.array([cat_to_idx[c] for c in y_pred_list], dtype=np.int64)

    n_classes = len(CATEGORIES)
    cm, per_cat, accuracy, macro_f1, weighted_f1, kappa = _compute_metrics_from_indices(
        y_true_idx, y_pred_idx, n_classes=n_classes
    )
    boot = _bootstrap_ci(y_true_idx, y_pred_idx, n_classes=n_classes)

    # Stratum accuracy breakdown
    stratum_rows: list[dict[str, Any]] = []
    for stratum_val in sorted(df["stratum"].unique().to_list()):
        sub = df.filter(pl.col("stratum") == stratum_val)
        matches = int((sub["human_label"] == sub["deterministic_label"]).sum())
        stratum_rows.append(
            {
                "stratum": stratum_val,
                "n": int(sub.height),
                "correct": matches,
                "accuracy": float(matches / sub.height) if sub.height > 0 else 0.0,
            }
        )

    # Collapsed binary thermal (heating_hot_water + envelope_moisture_mold) vs non-thermal/other
    t_true = np.array([1 if c in THERMAL_CATEGORIES else 0 for c in y_true_list], dtype=np.int64)
    t_pred = np.array([1 if c in THERMAL_CATEGORIES else 0 for c in y_pred_list], dtype=np.int64)
    t_cm, _, t_acc, _, _, t_kappa = _compute_metrics_from_indices(t_true, t_pred, n_classes=2)
    t_tp = int(t_cm[1, 1])
    t_fp = int(t_cm[0, 1])
    t_fn = int(t_cm[1, 0])
    t_tn = int(t_cm[0, 0])
    t_prec = float(t_tp / (t_tp + t_fp)) if (t_tp + t_fp) > 0 else 0.0
    t_rec = float(t_tp / (t_tp + t_fn)) if (t_tp + t_fn) > 0 else 0.0
    t_f1 = float(2.0 * t_prec * t_rec / (t_prec + t_rec)) if (t_prec + t_rec) > 0 else 0.0

    return {
        "cohort": cohort_name,
        "n": int(df.height),
        "n_correct": int((y_true_idx == y_pred_idx).sum()),
        "n_errors": int((y_true_idx != y_pred_idx).sum()),
        "accuracy": accuracy,
        "macro_f1": macro_f1,
        "macro_f1_ci95_low": boot["macro_f1"]["ci95_low"],
        "macro_f1_ci95_high": boot["macro_f1"]["ci95_high"],
        "macro_f1_boot_mean": boot["macro_f1"]["boot_mean"],
        "macro_f1_boot_sd": boot["macro_f1"]["boot_sd"],
        "weighted_f1": weighted_f1,
        "cohens_kappa": kappa,
        "cohens_kappa_ci95_low": boot["cohens_kappa"]["ci95_low"],
        "cohens_kappa_ci95_high": boot["cohens_kappa"]["ci95_high"],
        "bootstrap_b": BOOTSTRAP_B,
        "bootstrap_seed": BOOTSTRAP_SEED,
        "categories": list(CATEGORIES),
        "confusion_matrix": cm.tolist(),
        "per_category": per_cat,
        "stratum_accuracy": stratum_rows,
        "thermal_binary_collapse": {
            "thermal_categories": sorted(THERMAL_CATEGORIES),
            "tp": t_tp,
            "fp": t_fp,
            "fn": t_fn,
            "tn": t_tn,
            "accuracy": t_acc,
            "precision": t_prec,
            "recall": t_rec,
            "f1": t_f1,
            "cohens_kappa": t_kappa,
        },
    }


def _analyze_misclassifications(df: pl.DataFrame) -> dict[str, Any]:
    """Summarize systematic misclassifications by (human_label, deterministic_label) pair."""
    errors_df = df.filter(pl.col("human_label") != pl.col("deterministic_label"))
    guidance_set = set(GUIDANCE_GOLD_IDS)

    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in errors_df.iter_rows(named=True):
        key = (row["human_label"], row["deterministic_label"])
        grouped.setdefault(key, []).append(row)

    total_err = errors_df.height
    pairs_summary: list[dict[str, Any]] = []
    for (h_lbl, d_lbl), rows in sorted(grouped.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        n_full = len(rows)
        n_excl = sum(1 for r in rows if r["gold_id"] not in guidance_set)
        ord_counts = Counter(r["ordernumber"] for r in rows)
        h_therm = h_lbl in THERMAL_CATEGORIES
        d_therm = d_lbl in THERMAL_CATEGORIES
        examples = []
        for r in rows[:3]:
            desc = (r["novdescription"] or "").replace("\r", " ").replace("\n", " ").strip()
            if len(desc) > 120:
                desc = desc[:117] + "..."
            examples.append(
                {
                    "gold_id": r["gold_id"],
                    "ordernumber": r["ordernumber"],
                    "stratum": r["stratum"],
                    "matched_categories": r["matched_categories"],
                    "is_guidance_row": r["gold_id"] in guidance_set,
                    "novdescription_excerpt": desc,
                }
            )
        pairs_summary.append(
            {
                "human_label": h_lbl,
                "deterministic_label": d_lbl,
                "count_full_150": n_full,
                "count_excl_guidance_145": n_excl,
                "share_of_errors_full_150": float(n_full / total_err) if total_err > 0 else 0.0,
                "crosses_thermal_boundary": h_therm != d_therm,
                "thermal_direction": (
                    f"{'thermal' if h_therm else 'non_thermal'} -> {'thermal' if d_therm else 'non_thermal'}"
                ),
                "ordernumbers": [{"ordernumber": k, "count": v} for k, v in ord_counts.most_common()],
                "examples": examples,
            }
        )

    return {
        "total_errors_full_150": int(total_err),
        "total_errors_excl_guidance_145": int(
            sum(1 for r in errors_df.iter_rows(named=True) if r["gold_id"] not in guidance_set)
        ),
        "cross_thermal_boundary_errors_full_150": int(
            sum(p["count_full_150"] for p in pairs_summary if p["crosses_thermal_boundary"])
        ),
        "pairs": pairs_summary,
    }


def _format_confusion_matrix_md(cm: list[list[int]]) -> list[str]:
    short_names = {
        "heating_hot_water": "heat_hw",
        "envelope_moisture_mold": "env_mold",
        "electrical_fire": "elec_fire",
        "pest_sanitation": "pest_san",
        "lead_asbestos_structural": "lead_str",
        "other_ambiguous": "other_amb",
    }
    headers = [short_names[c] for c in CATEGORIES]
    lines = [
        "| Human \\ Deterministic | " + " | ".join(headers) + " | Row Sum |",
        "|---|" + "|".join(["---:"] * (len(headers) + 1)) + "|",
    ]
    for i, cat in enumerate(CATEGORIES):
        row = cm[i]
        lines.append(f"| `{cat}` | " + " | ".join(str(v) for v in row) + f" | **{sum(row)}** |")
    col_sums = [sum(cm[r][c] for r in range(len(CATEGORIES))) for c in range(len(CATEGORIES))]
    lines.append("| **Col Sum** | " + " | ".join(f"**{v}**" for v in col_sums) + f" | **{sum(col_sums)}** |")
    return lines


def _format_per_cat_md(per_cat: list[dict[str, Any]]) -> list[str]:
    lines = [
        "| Category | Support | Predicted | TP | FP | FN | Precision | Recall | F1 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in per_cat:
        lines.append(
            f"| `{r['category']}` | {r['support']} | {r['predicted']} | {r['tp']} | {r['fp']} | {r['fn']} "
            f"| {r['precision']:.4f} | {r['recall']:.4f} | {r['f1']:.4f} |"
        )
    return lines


def _render_markdown(payload: dict[str, Any]) -> str:
    full = payload["cohorts"]["full_150"]
    excl = payload["cohorts"]["excl_guidance_145"]
    mis = payload["misclassifications"]
    prov = payload["provenance"]

    lines = [
        "# NYC Civic Audit — RT-4 Gold Set Evaluation (Deterministic Baseline)",
        "",
        f"- **Generated UTC:** `{payload['generated_utc']}`",
        f"- **Pre-Unseal Lock Git Commit:** `{prov['pre_unseal_git_commit']}`",
        f"- **`gold_set_150_labeled.csv` SHA-256:** `{prov['labeled_csv_sha256']}`",
        f"- **`gold_set_150_key_sealed.csv` SHA-256:** `{prov['sealed_key_sha256']}`",
        f"- **Protocol Constraints:** Zero LLM calls (`llm_calls = 0`), zero edits to `src/statute_classifier.py`, live deterministic reproduction verified on `150 / 150` rows.",
        f"- **Bootstrap Spec:** `B = {BOOTSTRAP_B}` item resamples with replacement, fixed `seed = {BOOTSTRAP_SEED}`.",
        "",
        "## 1. Headline Metrics (Full n=150 vs. Excluding 5 Guidance Rows n=145)",
        "",
        "Excluded guidance rows (`gold_id`): `1, 3, 146, 147, 148`.",
        "",
        "| Metric | Full Set (`n = 150`) | Excl. 5 Guidance Rows (`n = 145`) |",
        "|---|---:|---:|",
        f"| Correct / Total | {full['n_correct']} / {full['n']} | {excl['n_correct']} / {excl['n']} |",
        f"| Accuracy | {full['accuracy']:.4f} ({full['accuracy']:.1%}) | {excl['accuracy']:.4f} ({excl['accuracy']:.1%}) |",
        f"| **Macro-F1** | **{full['macro_f1']:.4f}** | **{excl['macro_f1']:.4f}** |",
        f"| Macro-F1 95% Bootstrap CI (`B=2000`, `seed=42`) | [{full['macro_f1_ci95_low']:.4f}, {full['macro_f1_ci95_high']:.4f}] | [{excl['macro_f1_ci95_low']:.4f}, {excl['macro_f1_ci95_high']:.4f}] |",
        f"| Weighted-F1 | {full['weighted_f1']:.4f} | {excl['weighted_f1']:.4f} |",
        f"| **Cohen's Kappa** | **{full['cohens_kappa']:.4f}** | **{excl['cohens_kappa']:.4f}** |",
        f"| Cohen's Kappa 95% Bootstrap CI | [{full['cohens_kappa_ci95_low']:.4f}, {full['cohens_kappa_ci95_high']:.4f}] | [{excl['cohens_kappa_ci95_low']:.4f}, {excl['cohens_kappa_ci95_high']:.4f}] |",
        f"| Thermal vs. Non-Thermal Binary F1 | {full['thermal_binary_collapse']['f1']:.4f} | {excl['thermal_binary_collapse']['f1']:.4f} |",
        f"| Thermal vs. Non-Thermal Binary Kappa | {full['thermal_binary_collapse']['cohens_kappa']:.4f} | {excl['thermal_binary_collapse']['cohens_kappa']:.4f} |",
        "",
        "## 2. Per-Category Precision, Recall, and F1",
        "",
        "### Full Set (`n = 150`)",
        "",
        *_format_per_cat_md(full["per_category"]),
        "",
        "### Excluding 5 Guidance Rows (`n = 145`)",
        "",
        *_format_per_cat_md(excl["per_category"]),
        "",
        "## 3. Confusion Matrices (Rows = `human_label`, Cols = `deterministic_label`)",
        "",
        "### Full Set (`n = 150`)",
        "",
        *_format_confusion_matrix_md(full["confusion_matrix"]),
        "",
        "### Excluding 5 Guidance Rows (`n = 145`)",
        "",
        *_format_confusion_matrix_md(excl["confusion_matrix"]),
        "",
        "## 4. Accuracy by Sampling Stratum (`n = 150`)",
        "",
        "| Stratum | N | Correct | Accuracy |",
        "|---|---:|---:|---:|",
    ]
    for s in full["stratum_accuracy"]:
        lines.append(f"| `{s['stratum']}` | {s['n']} | {s['correct']} | {s['accuracy']:.4f} |")

    lines.extend(
        [
            "",
            "## 5. Systematic Misclassifications & Documented Measurement Bound",
            "",
            f"- **Total disagreements:** `{mis['total_errors_full_150']} / 150` (`{mis['total_errors_excl_guidance_145']} / 145` excluding guidance rows).",
            f"- **Cross-thermal-boundary errors:** `{mis['cross_thermal_boundary_errors_full_150']} / {mis['total_errors_full_150']}` errors cross between thermal (`heating_hot_water`, `envelope_moisture_mold`) and non-thermal/other categories.",
            "",
            "| Human Label -> Deterministic Label | Count (150) | Count (145) | Share of Errors | Crosses Thermal? | Top Order Numbers |",
            "|---|---:|---:|---:|---|---|",
        ]
    )
    for p in mis["pairs"]:
        ords = ", ".join(f"`{o['ordernumber']}` ({o['count']})" for o in p["ordernumbers"][:4])
        lines.append(
            f"| `{p['human_label']}` -> `{p['deterministic_label']}` | {p['count_full_150']} | {p['count_excl_guidance_145']} "
            f"| {p['share_of_errors_full_150']:.1%} | {'YES' if p['crosses_thermal_boundary'] else 'NO'} | {ords} |"
        )

    lines.extend(["", "### Representative Misclassification Examples", ""])
    for p in mis["pairs"]:
        lines.append(f"- **`{p['human_label']}` -> `{p['deterministic_label']}`** (`n={p['count_full_150']}`):")
        for ex in p["examples"]:
            g_tag = " [guidance]" if ex["is_guidance_row"] else ""
            lines.append(
                f"  - `gold_id={ex['gold_id']}`{g_tag} (`order={ex['ordernumber']}`, `stratum={ex['stratum']}`, "
                f"`matched={ex['matched_categories']}`): \"{ex['novdescription_excerpt']}\""
            )

    lines.append("")
    return "\n".join(lines)


def run_eval_gold_set(*, v2_out_dir: Path) -> Path:
    """Verify labeled SHA-256, unseal key, score deterministic classifier, write outputs, and sign manifest."""
    manifest_path = v2_out_dir / "manifest.json"
    manifest_payload = verify_manifest(manifest_path, base_dir=v2_out_dir)

    labeled_path = v2_out_dir / "gold_set_150_labeled.csv"
    key_path = v2_out_dir / "gold_set_150_key_sealed.csv"

    manifest_entries = {e["path"]: e for e in manifest_payload["entries"]}
    if "gold_set_150_labeled.csv" not in manifest_entries:
        raise RuntimeError("gold_set_150_labeled.csv missing from data/out/v2/manifest.json")

    manifest_sha = manifest_entries["gold_set_150_labeled.csv"]["sha256"]
    live_sha = sha256_file(labeled_path)
    if manifest_sha != EXPECTED_LABELED_SHA256 or live_sha != EXPECTED_LABELED_SHA256:
        raise RuntimeError(
            f"SHA-256 lock mismatch for gold_set_150_labeled.csv: "
            f"manifest={manifest_sha}, live={live_sha}, expected={EXPECTED_LABELED_SHA256}"
        )

    sealed_key_sha = sha256_file(key_path)
    pre_unseal_commit = _git_head()

    labeled_df = pl.read_csv(labeled_path, infer_schema_length=0)
    key_df = pl.read_csv(key_path, infer_schema_length=0)

    if labeled_df.height != 150 or labeled_df["gold_id"].n_unique() != 150:
        raise RuntimeError(f"Expected 150 unique rows in labeled CSV, got {labeled_df.height}")
    if key_df.height != 150 or key_df["gold_id"].n_unique() != 150:
        raise RuntimeError(f"Expected 150 unique rows in sealed key CSV, got {key_df.height}")

    joined = labeled_df.join(key_df, on="gold_id", how="inner", suffix="_key")
    if joined.height != 150 or joined["gold_id"].n_unique() != 150:
        raise RuntimeError(f"Join on gold_id failed 150/150 match: got {joined.height}")
    if (joined["violationid"] != joined["violationid_key"]).any():
        raise RuntimeError("violationid mismatch between labeled CSV and sealed key CSV")

    valid_cats = set(CATEGORIES)
    for row in joined.iter_rows(named=True):
        if row["human_label"] not in valid_cats:
            raise RuntimeError(f"Invalid human_label at gold_id={row['gold_id']}: {row['human_label']!r}")
        if row["deterministic_label"] not in valid_cats:
            raise RuntimeError(f"Invalid deterministic_label at gold_id={row['gold_id']}: {row['deterministic_label']!r}")
        live_pred, _, _ = classify_hmc_violation(row["ordernumber"], row["novdescription"])
        if live_pred != row["deterministic_label"]:
            raise RuntimeError(
                f"Live classify_hmc_violation diverged at gold_id={row['gold_id']}: "
                f"live={live_pred!r} != sealed={row['deterministic_label']!r}"
            )

    excl_df = joined.filter(~pl.col("gold_id").is_in(list(GUIDANCE_GOLD_IDS)))
    if excl_df.height != 145:
        raise RuntimeError(f"Expected 145 rows after excluding guidance IDs, got {excl_df.height}")

    payload: dict[str, Any] = {
        "generated_utc": utc_now_iso(),
        "provenance": {
            "pre_unseal_git_commit": pre_unseal_commit,
            "labeled_csv_sha256": live_sha,
            "sealed_key_sha256": sealed_key_sha,
            "guidance_gold_ids_excluded": list(GUIDANCE_GOLD_IDS),
            "llm_calls": 0,
            "classifier_tuned": False,
        },
        "cohorts": {
            "full_150": _evaluate_cohort(joined, "full_150"),
            "excl_guidance_145": _evaluate_cohort(excl_df, "excl_guidance_145"),
        },
        "misclassifications": _analyze_misclassifications(joined),
    }

    json_path = v2_out_dir / "gold_set_evaluation.json"
    md_path = v2_out_dir / "gold_set_evaluation.md"
    json_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    md_path.write_text(_render_markdown(payload), encoding="utf-8")

    # Sign new artifacts into data/out/v2/manifest.json without touching existing entries
    eval_paths = {"gold_set_evaluation.json", "gold_set_evaluation.md"}
    entries = [e for e in manifest_payload["entries"] if e.get("path") not in eval_paths]
    entries.append(make_entry(json_path, v2_out_dir, source="v2_gold_set_evaluation"))
    entries.append(make_entry(md_path, v2_out_dir, source="v2_gold_set_evaluation"))
    manifest_payload["entries"] = sorted(entries, key=lambda item: str(item.get("path", "")))
    manifest_payload["generated_utc"] = utc_now_iso()
    manifest_path.write_text(json.dumps(manifest_payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    verify_manifest(manifest_path, base_dir=v2_out_dir)

    f150 = payload["cohorts"]["full_150"]
    e145 = payload["cohorts"]["excl_guidance_145"]
    print(
        f"[OK] Unsealed 150/150 gold set: "
        f"full_150 macro_f1={f150['macro_f1']:.4f} [{f150['macro_f1_ci95_low']:.4f}, {f150['macro_f1_ci95_high']:.4f}], "
        f"kappa={f150['cohens_kappa']:.4f}; "
        f"excl_145 macro_f1={e145['macro_f1']:.4f} [{e145['macro_f1_ci95_low']:.4f}, {e145['macro_f1_ci95_high']:.4f}], "
        f"kappa={e145['cohens_kappa']:.4f}"
    )
    return md_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Unseal RT-4 gold set and evaluate deterministic statute classifier.")
    parser.add_argument("--v2-out-dir", type=Path, default=REPO_ROOT / "data" / "out" / "v2")
    args = parser.parse_args(argv)
    run_eval_gold_set(v2_out_dir=args.v2_out_dir.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
