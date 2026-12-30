"""Latih dan evaluasi baseline TF-IDF + Logistic Regression."""

import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from sklearn.pipeline import Pipeline


REPO_ROOT = Path(__file__).resolve().parents[1]
SPLIT_DIR = Path("data/processed")
REPORT_PATH = Path("reports/baseline_metrics.json")
SPLIT_NAMES = ("train", "val", "test")
REVIEW_COLUMN = "Customer Review"
SENTIMENT_COLUMN = "Sentiment"
LABELS = ("Negative", "Positive")
CANDIDATE_C = (0.1, 1.0, 10.0)
RANDOM_STATE = 42


def load_splits(repo_root: Path) -> tuple[dict[str, pd.DataFrame], dict]:
    splits = {}
    split_info = {}
    for name in SPLIT_NAMES:
        relative_path = SPLIT_DIR / f"{name}.csv"
        path = repo_root / relative_path
        frame = pd.read_csv(path, dtype="string", keep_default_na=False)
        if not {REVIEW_COLUMN, SENTIMENT_COLUMN}.issubset(frame.columns):
            raise ValueError(f"{relative_path}: kolom ulasan atau label tidak ditemukan.")
        if frame[REVIEW_COLUMN].str.strip().eq("").any():
            raise ValueError(f"{relative_path}: ada ulasan kosong.")
        if set(frame[SENTIMENT_COLUMN]) != set(LABELS):
            raise ValueError(f"{relative_path}: harus berisi label Negative dan Positive.")
        splits[name] = frame
        split_info[name] = {
            "path": relative_path.as_posix(),
            "rows": len(frame),
            "sha256": sha256(path.read_bytes()).hexdigest(),
        }
    if not pd.concat(splits.values())[REVIEW_COLUMN].is_unique:
        raise ValueError("Ada teks ulasan yang berulang di hasil pembagian data.")
    return splits, split_info


def select_model(train: pd.DataFrame, validation: pd.DataFrame) -> tuple[Pipeline, list, float]:
    candidates = []
    for c_value in CANDIDATE_C:
        pipeline = Pipeline(
            [
                (
                    "tfidf",
                    TfidfVectorizer(
                        lowercase=False, ngram_range=(1, 2), min_df=2, sublinear_tf=True
                    ),
                ),
                (
                    "classifier",
                    LogisticRegression(C=c_value, max_iter=1000, random_state=RANDOM_STATE),
                ),
            ]
        )
        pipeline.fit(train[REVIEW_COLUMN], train[SENTIMENT_COLUMN])
        predictions = pipeline.predict(validation[REVIEW_COLUMN])
        score = f1_score(
            validation[SENTIMENT_COLUMN], predictions, labels=LABELS, average="macro", zero_division=0
        )
        candidates.append((pipeline, c_value, float(score)))

    model, selected_c, _ = max(candidates, key=lambda candidate: candidate[2])
    results = [{"C": c_value, "macro_f1": score} for _, c_value, score in candidates]
    return model, results, selected_c


def classification_metrics(actual, predictions) -> dict:
    """Metrik bersama untuk membandingkan baseline dan IndoBERT."""
    report = classification_report(actual, predictions, labels=LABELS, output_dict=True, zero_division=0)
    return {
        "accuracy": report["accuracy"],
        "macro_f1": report["macro avg"]["f1-score"],
        "per_class": {
            label: {
                "precision": report[label]["precision"],
                "recall": report[label]["recall"],
                "f1": report[label]["f1-score"],
                "support": int(report[label]["support"]),
            }
            for label in LABELS
        },
        "confusion_matrix": {
            "labels": list(LABELS),
            "rows": "actual",
            "columns": "predicted",
            "values": confusion_matrix(actual, predictions, labels=LABELS).tolist(),
        },
    }


def main() -> None:
    try:
        splits, split_info = load_splits(REPO_ROOT)
    except FileNotFoundError as error:
        raise SystemExit("Pembagian data belum lengkap. Jalankan scripts/prepare_dataset.py.") from error

    model, validation_results, selected_c = select_model(splits["train"], splits["val"])
    summary = {
        "model": "TF-IDF + Logistic Regression",
        "random_state": RANDOM_STATE,
        "splits": split_info,
        "tfidf": {"ngram_range": [1, 2], "min_df": 2, "sublinear_tf": True, "lowercase": False},
        "selection": {
            "metric": "Macro F1",
            "validation_results": validation_results,
            "selected_C": selected_c,
            "tie_breaker": "smallest C",
        },
        "test": classification_metrics(
            splits["test"][SENTIMENT_COLUMN], model.predict(splits["test"][REVIEW_COLUMN])
        ),
    }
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
