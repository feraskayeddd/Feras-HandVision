from pathlib import Path

from flask import Flask, jsonify, request, send_file, send_from_directory
from flask_cors import CORS

from detecting import FRONTEND_DIR, LIVE_VIEW_PATH, PREVIEW_PATH, capture_preview, detect_cards, load_config, monitors, save_training_snapshot, update_config

app = Flask(__name__)
CORS(app)


@app.get("/")
def index():
    return send_file(FRONTEND_DIR / "index.html")


@app.get("/assets/<path:filename>")
def assets(filename):
    return send_from_directory(FRONTEND_DIR, filename)


@app.get("/api/config")
def get_config():
    return jsonify({"config": load_config(), "monitors": monitors()})


@app.post("/api/config")
def set_config():
    try:
        return jsonify({"config": update_config(request.get_json(force=True))})
    except (TypeError, ValueError) as error:
        return jsonify({"error": str(error)}), 400


@app.post("/api/preview")
def preview():
    try:
        return jsonify(capture_preview())
    except Exception as error:
        return jsonify({"error": str(error)}), 500


@app.get("/api/preview-image")
def preview_image():
    if not PREVIEW_PATH.exists():
        return "No preview yet", 404
    return send_file(PREVIEW_PATH, mimetype="image/jpeg")


@app.get("/api/live-view")
def live_view():
    if not LIVE_VIEW_PATH.exists():
        return "No capture yet", 404
    return send_file(LIVE_VIEW_PATH, mimetype="image/png")


@app.post("/api/snapshots")
def snapshot():
    try:
        return jsonify({"filename": save_training_snapshot()})
    except Exception as error:
        return jsonify({"error": str(error)}), 500


@app.get("/api/cards")
def cards():
    try:
        return jsonify({"cards": detect_cards()})
    except Exception as error:
        app.logger.exception("Card detection failed")
        return jsonify({"cards": [], "error": str(error)}), 500


@app.get("/health")
def health():
    return jsonify({"status": "healthy", "model_exists": Path("best.pt").exists(), "config": load_config()})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5001, debug=False)
