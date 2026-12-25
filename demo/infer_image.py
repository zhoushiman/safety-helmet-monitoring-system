#!/usr/bin/env python3
"""Optional real-model inference on a local image (not part of the replay demo).

Requires the root requirements.txt (PyTorch + Ultralytics). No camera, PLC,
MinIO, or network connection is needed once dependencies and the bundled
best2.pt weights are available.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MODEL = ROOT / "3223005202_Safety_check" / "weight" / "best2.pt"


def main() -> None:
    os.environ.setdefault("YOLO_OFFLINE", "1")
    parser = argparse.ArgumentParser(description="Run the original YOLOv8n helmet model on an image")
    parser.add_argument("--source", required=True, help="path to an input image")
    parser.add_argument("--model", default=str(DEFAULT_MODEL))
    parser.add_argument("--conf", type=float, default=0.5)
    parser.add_argument("--output", help="optional annotated image output path")
    args = parser.parse_args()

    from ultralytics import YOLO

    model = YOLO(args.model)
    result = model.predict(source=args.source, conf=args.conf, device="cpu", verbose=False)[0]
    detections = []
    for box in result.boxes:
        class_id = int(box.cls[0])
        detections.append({
            "class": result.names[class_id],
            "confidence": round(float(box.conf[0]), 4),
            "xyxy": [round(float(v), 1) for v in box.xyxy[0]],
        })
    no_hat = sum(1 for item in detections if item["class"] == "no_hat")
    summary = {
        "source": str(args.source),
        "model": Path(args.model).name,
        "detections": detections,
        "with_hat": sum(1 for item in detections if item["class"] == "with_hat"),
        "no_hat": no_hat,
        "violation": no_hat > 0,
    }
    if args.output:
        result.save(filename=args.output)
        summary["annotated_output"] = str(args.output)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
