"""Hitung ringkasan kualitas dataset PRDECT-ID sebelum preprocessing."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd


REPO_ROOT = Path(__file__).resolve().parents[1]
DATASET_PATH = Path("data/PRDECT-ID Dataset.csv")
REPORT_PATH = Path("reports/audit_summary.json")
REVIEW_COLUMN = "Customer Review"
SENTIMENT_COLUMN = "Sentiment"
SENTIMENTS = ("Negative", "Positive")


def audit_dataset(dataset_path: Path) -> dict:
    data = pd.read_csv(
        dataset_path,
        dtype={REVIEW_COLUMN: "string", SENTIMENT_COLUMN: "string"},
        keep_default_na=False,
        na_values=[""],
    )
    missing_columns = {REVIEW_COLUMN, SENTIMENT_COLUMN} - set(data.columns)
    if missing_columns:
        raise ValueError(f"Kolom wajib tidak ditemukan: {', '.join(sorted(missing_columns))}")

    reviews = data[REVIEW_COLUMN]
    sentiments = data[SENTIMENT_COLUMN].str.strip().str.title()
    blank_reviews = reviews.fillna("").str.strip().eq("")
    missing_sentiments = sentiments.fillna("").eq("")
    valid_sentiments = sentiments.isin(SENTIMENTS)

    eligible = pd.DataFrame({"review": reviews, "sentiment": sentiments}).loc[
        ~blank_reviews & valid_sentiments
    ]
    labels_per_review = eligible.groupby("review")["sentiment"].nunique()
    conflicting_reviews = labels_per_review[labels_per_review > 1].index
    consistent = eligible.loc[~eligible["review"].isin(conflicting_reviews)]
    deduplicated = consistent.drop_duplicates(subset="review")

    return {
        "raw": {
            "rows": len(data),
            "columns": len(data.columns),
            "null_values_by_column": {
                column: int(count) for column, count in data.isna().sum().items()
            },
            "blank_reviews": int(blank_reviews.sum()),
            "missing_sentiments": int(missing_sentiments.sum()),
            "invalid_sentiments": int((~missing_sentiments & ~valid_sentiments).sum()),
            "sentiment_distribution": {
                label: int(sentiments.eq(label).sum()) for label in SENTIMENTS
            },
            "exact_duplicate_rows": int(reviews.loc[~blank_reviews].duplicated().sum()),
            "conflicting_review_texts": len(conflicting_reviews),
        },
        "exact_deduplication_preview": {
            "rows": len(deduplicated),
            "excluded_blank_reviews_or_invalid_sentiments": len(data) - len(eligible),
            "excluded_conflicting_rows": len(eligible) - len(consistent),
            "duplicate_rows_removed": len(consistent) - len(deduplicated),
            "sentiment_distribution": {
                label: int(deduplicated["sentiment"].eq(label).sum()) for label in SENTIMENTS
            },
        },
    }


def main() -> None:
    dataset_path = REPO_ROOT / DATASET_PATH
    if not dataset_path.is_file():
        raise SystemExit(f"Dataset tidak ditemukan. Letakkan CSV di {DATASET_PATH.as_posix()}.")

    summary = {"dataset": DATASET_PATH.as_posix(), **audit_dataset(dataset_path)}
    output = json.dumps(summary, ensure_ascii=False, indent=2) + "\n"
    report_path = REPO_ROOT / REPORT_PATH
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=report_path.parent) as temp_dir:
        temporary_report = Path(temp_dir) / report_path.name
        temporary_report.write_text(output, encoding="utf-8", newline="\n")
        temporary_report.replace(report_path)

    print(output, end="")
    print(f"Laporan disimpan ke {REPORT_PATH.as_posix()}.")


if __name__ == "__main__":
    main()
