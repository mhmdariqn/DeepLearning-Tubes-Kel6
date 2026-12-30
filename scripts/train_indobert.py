"""Fine-tune IndoBERT, analisis triase pada validasi, dan ekspor model untuk Flask."""

import argparse
import json
import platform
import random
import sys
from collections import Counter
from contextlib import nullcontext
from hashlib import sha256
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory
from time import perf_counter

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

# Dukung pemanggilan langsung dari root repo dan melalui python -m scripts.train_indobert.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.train_baseline import (
    LABELS,
    RANDOM_STATE,
    REVIEW_COLUMN,
    REPO_ROOT,
    SENTIMENT_COLUMN,
    classification_metrics,
    load_splits,
)


MODEL_ID = "indobenchmark/indobert-base-p1"
MODEL_REVISION = "c2cd0b51ddce6580eb35263b39b0a1e5fb0a39e2"
MODEL_WEIGHTS_SHA256 = "725fead20c01d47e0192426ac1474eff19e993b52b971c05bca5e96054be41f8"
MODEL_DIR = Path("models/indobert_sentiment")
REPORT_PATH = Path("reports/indobert_metrics.json")
MAX_LENGTH = 128
MAX_EPOCHS = 5
PATIENCE = 2
TARGET_MACRO_F1 = 0.85
INITIAL_THRESHOLD = 0.75
ID_TO_LABEL = {0: "Negative", 1: "Positive"}
LABEL_TO_ID = {label: index for index, label in ID_TO_LABEL.items()}


def tokenize(split, tokenizer):
    encoded = tokenizer(
        split[REVIEW_COLUMN].tolist(), truncation=True, max_length=MAX_LENGTH
    )
    return [
        ({key: values[index] for key, values in encoded.items()}, LABEL_TO_ID[label])
        for index, label in enumerate(split[SENTIMENT_COLUMN])
    ]


def batches(rows, tokenizer, batch_size, device, shuffle_seed=None):
    indices = list(range(len(rows)))
    if shuffle_seed is not None:
        # Gabungkan teks berukuran mirip agar padding dan biaya komputasi berkurang.
        indices.sort(key=lambda index: len(rows[index][0]["input_ids"]))
        # Acak urutan dalam blok panjang yang mirip untuk mengubah anggota tiap batch.
        rng = random.Random(shuffle_seed)
        block_size = batch_size * 8
        for start in range(0, len(indices), block_size):
            block = indices[start:start + block_size]
            rng.shuffle(block)
            indices[start:start + block_size] = block

    groups = [indices[start:start + batch_size] for start in range(0, len(indices), batch_size)]
    if shuffle_seed is not None:
        rng.shuffle(groups)

    for group in groups:
        padded = tokenizer.pad([rows[index][0] for index in group], return_tensors="pt")
        inputs = {key: tensor.to(device) for key, tensor in padded.items()}
        labels = torch.tensor([rows[index][1] for index in group], device=device)
        yield inputs, labels


def evaluate(model, rows, tokenizer, batch_size, device):
    model.eval()
    predicted, confidence = [], []
    with torch.inference_mode():
        for inputs, _ in batches(rows, tokenizer, batch_size, device):
            probabilities = model(**inputs).logits.float().softmax(dim=-1)
            scores, indices = probabilities.max(dim=-1)
            predicted.extend(ID_TO_LABEL[index] for index in indices.tolist())
            # Gunakan pembulatan confidence yang sama dengan layanan sentimen.
            confidence.extend(round(score, 4) for score in scores.tolist())
    return predicted, confidence


def train(model, tokenizer, train_rows, validation_rows, validation_labels, args, device, checkpoint):
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.learning_rate, weight_decay=0.01)
    mixed_precision = device.type == "cuda"
    scaler = torch.cuda.amp.GradScaler() if mixed_precision else None
    best_score, best_epoch = -1.0, 0
    history = []
    for epoch in range(1, args.epochs + 1):
        model.train()
        loss_total = 0.0
        epoch_start = perf_counter()
        for step, (inputs, labels) in enumerate(
            batches(train_rows, tokenizer, args.batch_size, device, RANDOM_STATE + epoch), start=1
        ):
            optimizer.zero_grad(set_to_none=True)
            autocast = torch.autocast(device_type="cuda", dtype=torch.float16) if mixed_precision else nullcontext()
            with autocast:
                loss = model(**inputs, labels=labels).loss
            if not torch.isfinite(loss):
                raise RuntimeError(f"Loss tidak finite pada epoch {epoch}, batch {step}.")
            if scaler is None:
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                optimizer.step()
            else:
                scaler.scale(loss).backward()
                scaler.unscale_(optimizer)
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                scaler.step(optimizer)
                scaler.update()
            loss_total += float(loss.detach()) * len(labels)
            if step == 1 or step % 25 == 0:
                print(f"Epoch {epoch}, batch {step}: {perf_counter() - epoch_start:.1f} detik", flush=True)

        predictions, _ = evaluate(model, validation_rows, tokenizer, args.batch_size, device)
        metrics = classification_metrics(validation_labels, predictions)
        score = metrics["macro_f1"]
        history.append({"epoch": epoch, "train_loss": loss_total / len(train_rows), "val_macro_f1": score})
        print(f"Epoch {epoch}: Macro F1 validasi {score:.4f}", flush=True)

        if score > best_score:
            best_score, best_epoch = score, epoch
            model.save_pretrained(checkpoint, safe_serialization=True)
        elif epoch - best_epoch >= PATIENCE:
            print(f"Early stopping setelah epoch {epoch}.", flush=True)
            break

    return history, best_epoch


def analyze_thresholds(reviews, actual, predicted, confidences, determine_priority, initial_threshold):
    candidates = sorted({0.65, 0.70, 0.75, 0.80, 0.85, 0.90, initial_threshold})
    rows = list(zip(reviews, actual, predicted, confidences, strict=True))
    results = []
    for threshold in candidates:
        priorities = Counter()
        errors_in_low = 0
        errors_in_review = 0
        for text, true_label, label, confidence in rows:
            priority = determine_priority(text, label, confidence, threshold=threshold)["prioritas"]
            priorities[priority] += 1
            if true_label != label:
                if priority == "LOW":
                    errors_in_low += 1
                else:
                    errors_in_review += 1
        results.append({
            "threshold": threshold,
            "high": priorities["HIGH"],
            "medium": priorities["MEDIUM"],
            "low": priorities["LOW"],
            "admin_review": priorities["HIGH"] + priorities["MEDIUM"],
            "classification_errors_in_low": errors_in_low,
            "classification_errors_in_review": errors_in_review,
        })

    initial = next(result for result in results if result["threshold"] == initial_threshold)
    eligible = [
        result for result in results
        if result["classification_errors_in_low"] <= initial["classification_errors_in_low"]
    ]
    recommended = min(eligible, key=lambda result: (
        result["admin_review"],
        result["classification_errors_in_low"],
        abs(result["threshold"] - initial_threshold),
    ))
    return {
        "initial_threshold": initial_threshold,
        "recommended_threshold": recommended["threshold"],
        "criterion": "Minimize HIGH + MEDIUM without increasing classification errors routed to LOW versus the initial threshold.",
        "validation_results": results,
    }


def measure_cpu_latency(sentiment_service, model_dir, reviews, sample_size):
    loader = sentiment_service(backend="indobert", model_dir=str(model_dir), max_length=MAX_LENGTH)
    if loader.model.config.id2label != ID_TO_LABEL or loader.model.config.label2id != LABEL_TO_ID:
        raise RuntimeError("Pemetaan label model hasil ekspor berbeda dari kontrak backend.")

    samples = reviews.sample(n=min(sample_size, len(reviews)), random_state=RANDOM_STATE).tolist()
    warmup = min(5, len(samples))
    for text in samples[:warmup]:
        loader.predict(text)

    timings_ms = []
    for text in samples:
        start = perf_counter()
        result = loader.predict(text)
        timings_ms.append((perf_counter() - start) * 1000)
        if result["sentiment"] not in LABELS or not 0.0 <= result["confidence"] <= 1.0:
            raise RuntimeError("Loader backend menghasilkan label atau confidence yang tidak valid.")

    return {
        "mean_ms_per_text": mean(timings_ms),
        "sample_count": len(samples),
        "warmup_count": warmup,
        "device": "cpu",
        "torch_threads": torch.get_num_threads(),
        "platform": platform.platform(),
        "includes": "SentimentService.predict: tokenization, forward pass, softmax, and result formatting",
    }


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pretrained-dir", type=Path, help="Salinan lokal bobot resmi IndoBERT.")
    parser.add_argument("--device", choices=("auto", "cuda", "cpu"), default="auto")
    parser.add_argument("--cpu-threads", type=int, default=6)
    parser.add_argument("--epochs", type=int, choices=range(1, MAX_EPOCHS + 1), default=MAX_EPOCHS)
    parser.add_argument("--batch-size", type=int, choices=(16, 32), default=16)
    parser.add_argument("--learning-rate", type=float, default=2e-5)
    parser.add_argument("--initial-threshold", type=float, default=INITIAL_THRESHOLD)
    parser.add_argument("--latency-samples", type=int, default=100)
    args = parser.parse_args()
    if not 2e-5 <= args.learning_rate <= 3e-5:
        parser.error("--learning-rate harus berada pada rentang 2e-5 hingga 3e-5.")
    if not 0.0 <= args.initial_threshold <= 1.0:
        parser.error("--initial-threshold harus berada pada skala 0.0 hingga 1.0.")
    if args.cpu_threads < 1 or args.latency_samples < 1:
        parser.error("--cpu-threads dan --latency-samples harus bernilai positif.")
    return args


def main() -> None:
    args = parse_args()
    try:
        from app.sentiment import SentimentService
        from app.triage import determine_priority
    except ImportError as error:
        raise SystemExit(f"Backend atau dependensinya belum siap di checkout ini: {error}") from error

    try:
        splits, split_info = load_splits(REPO_ROOT)
    except (FileNotFoundError, ValueError) as error:
        raise SystemExit(str(error)) from error

    if args.device == "cuda" and not torch.cuda.is_available():
        raise SystemExit("CUDA tidak tersedia pada runtime ini.")
    device_name = args.device if args.device != "auto" else "cuda" if torch.cuda.is_available() else "cpu"
    device = torch.device(device_name)
    torch.set_num_threads(args.cpu_threads)
    torch.manual_seed(RANDOM_STATE)
    if device.type == "cuda":
        torch.cuda.manual_seed_all(RANDOM_STATE)

    model_dir = REPO_ROOT / MODEL_DIR
    report_path = REPO_ROOT / REPORT_PATH
    if model_dir.exists() or report_path.exists():
        raise SystemExit(f"Ekspor atau laporan sudah ada: {MODEL_DIR} / {REPORT_PATH}. Simpan hasil tersebut sebelum melatih ulang.")

    source = str(args.pretrained_dir) if args.pretrained_dir else MODEL_ID
    source_options = (
        {"local_files_only": True} if args.pretrained_dir else {"revision": MODEL_REVISION}
    )
    if args.pretrained_dir:
        digest = sha256()
        with (args.pretrained_dir / "pytorch_model.bin").open("rb") as weights:
            for chunk in iter(lambda: weights.read(1024 * 1024), b""):
                digest.update(chunk)
        if digest.hexdigest() != MODEL_WEIGHTS_SHA256:
            raise SystemExit("Bobot lokal tidak cocok dengan versi resmi IndoBERT base p1 yang digunakan.")
    tokenizer = AutoTokenizer.from_pretrained(source, **source_options)
    model = AutoModelForSequenceClassification.from_pretrained(
        source,
        num_labels=len(LABELS),
        id2label=ID_TO_LABEL,
        label2id=LABEL_TO_ID,
        use_safetensors=False,
        **source_options,
    ).to(device)
    encoded = {name: tokenize(frame, tokenizer) for name, frame in splits.items()}
    validation = splits["val"]
    test = splits["test"]

    print(f"Fine-tuning {MODEL_ID} pada {device}, batch size {args.batch_size}", flush=True)
    stage_root = REPO_ROOT / "data/processed"
    with TemporaryDirectory(prefix=".indobert-training-", dir=stage_root) as stage:
        checkpoint = Path(stage) / "best"
        history, best_epoch = train(
            model, tokenizer, encoded["train"], encoded["val"], validation[SENTIMENT_COLUMN], args, device, checkpoint
        )
        del model
        model = AutoModelForSequenceClassification.from_pretrained(checkpoint, local_files_only=True).to(device)
        val_predictions, val_scores = evaluate(model, encoded["val"], tokenizer, args.batch_size, device)
        threshold_analysis = analyze_thresholds(
            validation[REVIEW_COLUMN], validation[SENTIMENT_COLUMN], val_predictions, val_scores,
            determine_priority, args.initial_threshold,
        )
        test_predictions, _ = evaluate(model, encoded["test"], tokenizer, args.batch_size, device)
        metrics = classification_metrics(test[SENTIMENT_COLUMN], test_predictions)
        del model

        tokenizer.model_max_length = MAX_LENGTH
        tokenizer.save_pretrained(checkpoint)
        latency = measure_cpu_latency(SentimentService, checkpoint, test[REVIEW_COLUMN], args.latency_samples)
        summary = {
            "model": MODEL_ID,
            "pretrained_source": {
                "kind": "local_copy" if args.pretrained_dir else "huggingface",
                "revision": MODEL_REVISION,
                "weights_sha256": MODEL_WEIGHTS_SHA256,
            },
            "export_path": MODEL_DIR.as_posix(),
            "id2label": ID_TO_LABEL,
            "label2id": LABEL_TO_ID,
            "max_length": MAX_LENGTH,
            "splits": split_info,
            "backend_source_sha256": {
                name: sha256((REPO_ROOT / "app" / name).read_bytes()).hexdigest()
                for name in ("sentiment.py", "triage.py")
            },
            "training": {
                "optimizer": "AdamW",
                "weight_decay": 0.01,
                "learning_rate": args.learning_rate,
                "batch_size": args.batch_size,
                "max_epochs": args.epochs,
                "patience": PATIENCE,
                "device": str(device),
                "random_state": RANDOM_STATE,
                "best_epoch": best_epoch,
                "history": history,
            },
            "threshold_analysis": threshold_analysis,
            "test": {**metrics, "target_macro_f1": TARGET_MACRO_F1, "meets_target": metrics["macro_f1"] >= TARGET_MACRO_F1},
            "cpu_latency": latency,
        }
        output = json.dumps(summary, ensure_ascii=False, indent=2) + "\n"
        staged_report = Path(stage) / report_path.name
        staged_report.write_text(output, encoding="utf-8", newline="\n")

        model_dir.parent.mkdir(parents=True, exist_ok=True)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        checkpoint.rename(model_dir)
        staged_report.replace(report_path)

    print(output, end="")
    print(f"Model tersedia di {MODEL_DIR.as_posix()}. Laporan tersedia di {REPORT_PATH.as_posix()}.")


if __name__ == "__main__":
    main()
