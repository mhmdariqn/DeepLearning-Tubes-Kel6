"""Inisialisasi aplikasi Flask (Application Factory)."""
import os
from flask import Flask
from dotenv import load_dotenv

from .database import init_db
from .sentiment import SentimentService
from .routes import bp


def create_app(test_config: dict | None = None) -> Flask:
    load_dotenv()

    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config.from_mapping(
        DATABASE_PATH=os.getenv("DATABASE_PATH", "instance/tickets.db"),
        ADMIN_PASSWORD=os.getenv("ADMIN_PASSWORD", "admin123"),
        MODEL_BACKEND=os.getenv("MODEL_BACKEND", "mock"),
        MODEL_DIR=os.getenv("MODEL_DIR", "models/indobert_sentiment"),
        CONFIDENCE_THRESHOLD=float(os.getenv("CONFIDENCE_THRESHOLD", "0.75")),
    )

    if test_config:
        app.config.update(test_config)

    init_db(app.config["DATABASE_PATH"])

    # Muat layanan sentimen sekali saat aplikasi Flask dimulai
    app.extensions["sentiment_service"] = SentimentService(
        backend=app.config["MODEL_BACKEND"],
        model_dir=app.config["MODEL_DIR"],
    )

    app.register_blueprint(bp)
    return app
