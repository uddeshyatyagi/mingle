import base64
import subprocess
import tempfile
from pathlib import Path
from typing import Protocol

from PIL import Image


class ScreenshotOCRProvider(Protocol):
    def extract_text(self, data_url: str) -> str: ...


class TesseractOCRProvider:
    name = "tesseract"

    def extract_text(self, data_url: str) -> str:
        if "," in data_url:
            encoded = data_url.split(",", 1)[1]
        else:
            encoded = data_url
        image_bytes = base64.b64decode(encoded)
        with tempfile.TemporaryDirectory() as directory:
            image_path = Path(directory) / "chat.png"
            image_path.write_bytes(image_bytes)
            with Image.open(image_path) as image:
                image.save(image_path, format="PNG")
            completed = subprocess.run(
                ["tesseract", str(image_path), "stdout", "--psm", "6"],
                capture_output=True,
                text=True,
                timeout=120,
                check=True,
            )
        return completed.stdout
