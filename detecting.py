"""Screen capture, calibration and card detection services."""

import json
import logging
import threading
from datetime import datetime
from pathlib import Path

import mss
from PIL import Image
from ultralytics import YOLO

logging.basicConfig(level=logging.INFO)
PROJECT_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = PROJECT_DIR / "frontend"
CONFIG_PATH = PROJECT_DIR / "capture_config.json"
MODEL_PATH = PROJECT_DIR / "best.pt"
LIVE_VIEW_PATH = FRONTEND_DIR / "live_view.png"
PREVIEW_PATH = FRONTEND_DIR / "screen_preview.jpg"
SNAPSHOT_DIR = PROJECT_DIR / "snapshots"
DEFAULT_CONFIG = {
    "display_index": 1,
    "crop_region": [880, 140, 1080, 380],
    "confidence": 0.80,
    "image_size": 1280,
    "tile_grid": 2,
    "tile_overlap": 0.16,
}

_model = None
_model_lock = threading.Lock()
_capture_lock = threading.Lock()


def load_config():
    config = DEFAULT_CONFIG.copy()
    if CONFIG_PATH.exists():
        try:
            config.update(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError) as error:
            logging.warning("Could not load capture configuration: %s", error)
    return config


def save_config(config):
    CONFIG_PATH.write_text(json.dumps(config, indent=2), encoding="utf-8")


def monitors():
    with mss.mss() as sct:
        return [{"index": i, "width": item["width"], "height": item["height"], "left": item["left"], "top": item["top"]}
                for i, item in enumerate(sct.monitors[1:], start=1)]


def _monitor(index):
    with mss.mss() as sct:
        if index < 1 or index >= len(sct.monitors):
            index = 1
        return sct.monitors[index].copy(), index


def _validate_region(region, monitor):
    if not isinstance(region, list) or len(region) != 4:
        raise ValueError("The capture area must contain four values.")
    left, top, right, bottom = [int(value) for value in region]
    if left < 0 or top < 0 or right > monitor["width"] or bottom > monitor["height"]:
        raise ValueError("The capture area is outside the display bounds.")
    if right <= left or bottom <= top:
        raise ValueError("The capture area is invalid.")
    return [left, top, right, bottom]


def update_config(payload):
    current = load_config()
    display_index = int(payload.get("display_index", current["display_index"]))
    monitor, display_index = _monitor(display_index)
    crop_region = _validate_region(payload.get("crop_region", current["crop_region"]), monitor)
    confidence = float(payload.get("confidence", current["confidence"]))
    if not 0.05 <= confidence <= 1:
        raise ValueError("Confidence must be between 0.05 and 1.")
    updated = {"display_index": display_index, "crop_region": crop_region, "confidence": confidence}
    save_config(updated)
    return updated


def capture_preview():
    config = load_config()
    monitor, index = _monitor(int(config["display_index"]))
    with _capture_lock, mss.mss() as sct:
        shot = sct.grab(monitor)
        image = Image.frombytes("RGB", shot.size, shot.rgb)
        FRONTEND_DIR.mkdir(exist_ok=True)
        image.save(PREVIEW_PATH, "JPEG", quality=82)
    return {"display_index": index, "width": monitor["width"], "height": monitor["height"], "crop_region": config["crop_region"]}


def capture_crop():
    config = load_config()
    monitor, _ = _monitor(int(config["display_index"]))
    region = _validate_region(config["crop_region"], monitor)
    with _capture_lock, mss.mss() as sct:
        shot = sct.grab(monitor)
        image = Image.frombytes("RGB", shot.size, shot.rgb)
        cropped = image.crop(tuple(region))
        FRONTEND_DIR.mkdir(exist_ok=True)
        cropped.save(LIVE_VIEW_PATH, "PNG")
    return LIVE_VIEW_PATH


def save_training_snapshot():
    """Save the current calibrated crop with a unique, traceable filename."""
    crop_path = capture_crop()
    SNAPSHOT_DIR.mkdir(exist_ok=True)
    name = f"card-table-{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}.png"
    destination = SNAPSHOT_DIR / name
    with Image.open(crop_path) as image:
        image.copy().save(destination, "PNG")
    return name


def load_model():
    global _model
    with _model_lock:
        if _model is None:
            if not MODEL_PATH.exists():
                raise FileNotFoundError(f"Model file was not found: {MODEL_PATH}")
            _model = YOLO(str(MODEL_PATH), task="detect")
            logging.info("Card model loaded")
        return _model


def _iou(first, second):
    left = max(first[0], second[0])
    top = max(first[1], second[1])
    right = min(first[2], second[2])
    bottom = min(first[3], second[3])
    overlap = max(0, right - left) * max(0, bottom - top)
    if not overlap:
        return 0.0
    first_area = max(1, (first[2] - first[0]) * (first[3] - first[1]))
    second_area = max(1, (second[2] - second[0]) * (second[3] - second[1]))
    return overlap / (first_area + second_area - overlap)


def _tiles(image, grid, overlap):
    width, height = image.size
    step_x = width / grid
    step_y = height / grid
    for row in range(grid):
        for column in range(grid):
            left = max(0, int(column * step_x - step_x * overlap))
            top = max(0, int(row * step_y - step_y * overlap))
            right = min(width, int((column + 1) * step_x + step_x * overlap))
            bottom = min(height, int((row + 1) * step_y + step_y * overlap))
            yield left, top, image.crop((left, top, right, bottom))


def detect_cards():
    crop_path = capture_crop()
    config = load_config()
    image_size = int(config.get("image_size", 1280))
    grid = max(1, int(config.get("tile_grid", 2)))
    overlap = min(0.35, max(0.0, float(config.get("tile_overlap", 0.16))))
    detections = []
    with Image.open(crop_path) as source:
        for offset_x, offset_y, tile in _tiles(source, grid, overlap):
            result_set = load_model().predict(
                tile, conf=float(config["confidence"]), imgsz=image_size, verbose=False
            )
            if not result_set or result_set[0].boxes is None:
                continue
            result = result_set[0]
            for box, class_id, score in zip(
                result.boxes.xyxy.tolist(), result.boxes.cls.tolist(), result.boxes.conf.tolist()
            ):
                global_box = [box[0] + offset_x, box[1] + offset_y, box[2] + offset_x, box[3] + offset_y]
                detections.append((str(result.names[int(class_id)]), float(score), global_box))

    # Overlapping tiles can observe the same card twice. Keep the most certain
    # result for overlapping boxes before returning up to two copies per card.
    accepted = []
    for candidate in sorted(detections, key=lambda item: item[1], reverse=True):
        if any(_iou(candidate[2], existing[2]) > 0.50 for existing in accepted):
            continue
        accepted.append(candidate)

    labels = []
    for label, _, _ in accepted:
        if labels.count(label) < 2:
            labels.append(label)
    return labels
