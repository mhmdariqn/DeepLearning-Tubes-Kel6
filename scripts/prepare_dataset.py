"""Bersihkan PRDECT-ID dan buat pembagian data berstrata 80/10/10."""

import json
import re
from html import unescape
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
from sklearn.model_selection import train_test_split


REPO_ROOT = Path(__file__).resolve().parents[1]
DATASET_PATH = Path("data/PRDECT-ID Dataset.csv")
SPLIT_DIR = Path("data/processed")
REPORT_PATH = Path("reports/preprocessing_summary.json")
REVIEW_COLUMN = "Customer Review"
SENTIMENT_COLUMN = "Sentiment"
SENTIMENTS = ("Negative", "Positive")
SPLIT_RATIOS = {"train": 0.8, "val": 0.1, "test": 0.1}
RANDOM_STATE = 42

HTML_TAG = re.compile(r"</?[a-zA-Z][^<>]*>")
URL = re.compile(r"(?:https?://|www\.)[^\s<>]+", re.IGNORECASE)


def clean_review(text: str) -> str:
    """Hilangkan tag dan URL sambil menjaga kata negasi, emoji, dan tanda baca."""
    text = HTML_TAG.sub(" ", unescape(text))
    text = URL.sub(" ", text)
    return " ".join(text.lower().split())


def prepare_dataset(dataset_path: Path) -> tuple[dict[str, pd.DataFrame], dict]:
    data = pd.read_csv(
        dataset_path,
        dtype={REVIEW_COLUMN: "string", SENTIMENT_COLUMN: "string"},
        keep_default_na=False,
        na_values=[""],
    )
    missing_columns = {REVIEW_COLUMN, SENTIMENT_COLUMN} - set(data.columns)
    if missing_columns:
        raise ValueError(f"Kolom wajib tidak ditemukan: {', '.join(sorted(missing_columns))}")

    reviews = data[REVIEW_COLUMN].fillna("").map(clean_review)
    sentiments = data[SENTIMENT_COLUMN].str.strip().str.title()
    nonblank_reviews = reviews.ne("")
    valid_sentiments = sentiments.isin(SENTIMENTS)
    eligible = pd.DataFrame({REVIEW_COLUMN: reviews, SENTIMENT_COLUMN: sentiments}).loc[
        nonblank_reviews & valid_sentiments
    ]
    # Jika satu teks bersih memiliki dua label, keluarkan seluruh grup dari eksperimen.
    labels_per_review = eligible.groupby(REVIEW_COLUMN)[SENTIMENT_COLUMN].nunique()
    conflicting_reviews = labels_per_review[labels_per_review > 1].index
    consistent = eligible.loc[~eligible[REVIEW_COLUMN].isin(conflicting_reviews)]
    cleaned = consistent.drop_duplicates(subset=REVIEW_COLUMN)

    if set(cleaned[SENTIMENT_COLUMN]) != set(SENTIMENTS):
        raise ValueError("Kedua kelas sentimen harus tersedia setelah pembersihan.")

    train, remaining = train_test_split(
        cleaned,
        test_size=SPLIT_RATIOS["val"] + SPLIT_RATIOS["test"],
        stratify=cleaned[SENTIMENT_COLUMN],
        random_state=RANDOM_STATE,
    )
    validation, test = train_test_split(
        remaining,
        test_size=SPLIT_RATIOS["test"] / (SPLIT_RATIOS["val"] + SPLIT_RATIOS["test"]),
        stratify=remaining[SENTIMENT_COLUMN],
        random_state=RANDOM_STATE,
    )
    splits = {"train": train, "val": validation, "test": test}
    if any(set(split[SENTIMENT_COLUMN]) != set(SENTIMENTS) for split in splits.values()):
        raise ValueError("Jumlah data tiap kelas tidak cukup untuk mengisi ketiga set.")

    summary = {
        "dataset": DATASET_PATH.as_posix(),
        "random_state": RANDOM_STATE,
        "target_split_ratios": SPLIT_RATIOS,
        "raw_rows": len(data),
        "removed_rows": {
            "blank_after_cleaning": int((~nonblank_reviews).sum()),
            "missing_or_invalid_sentiment": int((nonblank_reviews & ~valid_sentiments).sum()),
            "conflicting_labels": len(eligible) - len(consistent),
            "duplicate_cleaned_review": len(consistent) - len(cleaned),
        },
        "conflicting_review_texts": len(conflicting_reviews),
        "clean_rows": len(cleaned),
        "clean_sentiment_distribution": {
            label: int(cleaned[SENTIMENT_COLUMN].eq(label).sum()) for label in SENTIMENTS
        },
        "splits": {
            name: {
                "path": (SPLIT_DIR / f"{name}.csv").as_posix(),
                "rows": len(split),
                "sentiment_distribution": {
                    label: int(split[SENTIMENT_COLUMN].eq(label).sum()) for label in SENTIMENTS
                },
            }
            for name, split in splits.items()
        },
    }
    return splits, summary


def main() -> None:
    dataset_path = REPO_ROOT / DATASET_PATH
    if not dataset_path.is_file():
        raise SystemExit(f"Dataset tidak ditemukan. Letakkan CSV di {DATASET_PATH.as_posix()}.")

    splits, summary = prepare_dataset(dataset_path)
    split_dir = REPO_ROOT / SPLIT_DIR
    report_path = REPO_ROOT / REPORT_PATH
    output = json.dumps(summary, ensure_ascii=False, indent=2) + "\n"

    with TemporaryDirectory(dir=REPO_ROOT) as temp_dir:
        staging_dir = Path(temp_dir)
        for name, split in splits.items():
            split.to_csv(staging_dir / f"{name}.csv", index=False, lineterminator="\n")
        staged_report = staging_dir / report_path.name
        staged_report.write_text(output, encoding="utf-8", newline="\n")

        split_dir.mkdir(parents=True, exist_ok=True)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        for name in splits:
            filename = f"{name}.csv"
            (staging_dir / filename).replace(split_dir / filename)
        staged_report.replace(report_path)

    print(output, end="")
    print(f"Split disimpan ke {SPLIT_DIR.as_posix()} dan laporan ke {REPORT_PATH.as_posix()}.")


if __name__ == "__main__":
    main()
