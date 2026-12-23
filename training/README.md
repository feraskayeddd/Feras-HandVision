# Feras Card Tracker Training Data

The `snapshots` folder stores raw card-table captures. Collect at least 200 images, preferably 400–800, including full, partially visible, and overlapping cards.

Split images approximately 80/20 between `images/train` and `images/val`. For every image, create a label file with the same name under the matching `labels` folder using YOLO format:

```text
<class_id> <center_x> <center_y> <width> <height>
```

The four geometry values are normalized from 0 to 1. Class order is defined in `data.yaml`; for example, `AS` is class 0 and `2S` is class 1.

Images and labels are excluded from Git by default. Once labels are complete, train a replacement model and place the resulting `best.pt` in the project root.
