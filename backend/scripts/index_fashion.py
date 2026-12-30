"""Offline catalog-only FashionCLIP index. Run from the checkout with a local model path."""
import json
import argparse
from pathlib import Path

import torch
from PIL import Image
from transformers import CLIPImageProcessor, CLIPModel


@torch.inference_mode()
def main():
    root = Path(__file__).resolve().parents[2]
    photos = root / "frontend/public/products"
    parser = argparse.ArgumentParser()
    parser.add_argument("model", nargs="?", default="patrickjohncyh/fashion-clip")
    source = parser.parse_args().model
    model = CLIPModel.from_pretrained(source, use_safetensors=True).eval()
    processor = CLIPImageProcessor.from_pretrained(source)
    vectors = {}
    for path in sorted(photos.glob("*.jpg")):
        if not path.stem.startswith(("denimforge-", "threadcraft-", "urbanweave-")):
            continue
        with Image.open(path) as photo:
            features = model.get_image_features(**processor(images=photo.convert("RGB"), return_tensors="pt"))
        vector = getattr(features, "pooler_output", features).flatten()
        vectors[path.stem] = vector / vector.norm()
    scores = {t: {b: round(float(x @ y), 5) for b, y in vectors.items() if b.startswith("denimforge-")}
              for t, x in vectors.items() if not t.startswith("denimforge-")}
    (root / "backend/app/agents/fashion_scores.json").write_text(json.dumps(scores, indent=2))


if __name__ == "__main__":
    main()
