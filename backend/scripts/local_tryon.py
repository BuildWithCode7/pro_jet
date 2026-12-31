"""One local Intel XPU job. JPEG in on stdin, JPEG out on stdout."""
import io
import logging
import os
from pathlib import Path
import sys

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

from PIL import Image
import torch
from safetensors.torch import load_file
from fashn_vton.pipeline import TryOnPipeline, TryOnModel, FashnHumanParser


class IntelPipeline(TryOnPipeline):
    def _setup_tryon_model(self):
        # Avoid allocating a full FP32 CPU copy before moving to shared GPU memory.
        self.inference_dtype = torch.bfloat16
        with torch.device("meta"):
            model = TryOnModel(input_shape=self.shape)
        weights = load_file(str(Path(self.weights_dir) / "model.safetensors"), device="cpu")
        model.load_state_dict(weights, assign=True)
        self.tryon_model = model.to(device=self.device, dtype=self.inference_dtype).eval()

    def _setup_hp_model(self):
        self.hp_model = FashnHumanParser(model_id=str(Path(self.weights_dir) / "parser"), device="cpu")


def main():
    root, garment, category, quality = sys.argv[1:]
    with Image.open(io.BytesIO(sys.stdin.buffer.read()), formats=["JPEG"]) as image:
        if max(image.size) > 1400:
            raise ValueError("Photo exceeds preview dimensions")
        photo = image.convert("RGB")
    if not torch.xpu.is_available() or not torch.xpu.is_bf16_supported():
        raise RuntimeError("Intel XPU with bfloat16 is required")
    logging.basicConfig(level=logging.INFO)
    torch.set_num_threads(4)
    fast = quality == "fast"
    IntelPipeline.shape = (432, 288) if fast else (864, 576)
    pipeline = IntelPipeline(weights_dir=root, device="xpu")
    logging.info("Local try-on using %s", torch.xpu.get_device_name(0))
    with Image.open(garment) as clothing:
        result = pipeline(person_image=photo, garment_image=clothing.convert("RGB"),
                          category=category, garment_photo_type="flat-lay",
                          num_timesteps=10 if fast else 20, seed=42)
    result.images[0].save(sys.stdout.buffer, "JPEG", quality=94)


if __name__ == "__main__":
    main()
