# Feras Card Tracker

A configurable card-table vision tracker with display calibration, capture-area selection, training snapshots, and a double-deck status view.

## Run locally

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

Open `http://127.0.0.1:5001`, select the display, capture a preview, draw the card area, and save the calibration.

## Local-only files

The model file `best.pt`, calibration settings, and training snapshots are excluded from Git. Keep a private copy of `best.pt` in the project root before running the application.

## Model accuracy

Accuracy depends on the compatibility of `best.pt` with the selected card-table layout. Improving recognition of partially visible cards requires labeled training images with partial and overlapping cards.
