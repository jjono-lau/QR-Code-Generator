"""
Flexible QR code generator with optional color, logo, and photo styling.

Now exposed as reusable functions plus a minimal Flask web app.

Dependencies:
    pip install qrcode[pil] pillow flask
    
Running: (To Run The Code Open The Terminal and type...)
     python QR_Code.py
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path
from typing import IO, Optional, Union

import qrcode
from flask import Flask, jsonify, request, send_file
from PIL import Image, ImageEnhance, ImageOps

ImageSource = Union[str, Path, Image.Image, IO[bytes]]


@dataclass
class QRConfig:
    data: str
    output_path: Optional[Path] = None
    fill_color: str = "black"
    back_color: str = "white"
    photo_path: Optional[ImageSource] = None
    photo_bg_mix: float = 0.45
    version: Optional[int] = None
    box_size: int = 10
    border: int = 4


def _load_image(source: ImageSource) -> Image.Image:
    """Open an image from a path, file-like object, or PIL Image."""
    if isinstance(source, Image.Image):
        return source.copy()
    if isinstance(source, (str, Path)):
        with Image.open(source) as img:
            return img.copy()
    if hasattr(source, "read"):
        stream = source
        cursor = None
        if hasattr(stream, "seek"):
            try:
                cursor = stream.tell()
            except (OSError, AttributeError):
                cursor = None
            stream.seek(0)
        with Image.open(stream) as img:
            image = img.copy()
        if cursor is not None and hasattr(stream, "seek"):
            stream.seek(cursor)
        return image
    raise TypeError(f"Unsupported image source type: {type(source)!r}")


def generate_qr_image(config: QRConfig) -> Image.Image:
    """Build the QR image using the supplied configuration."""
    qr = qrcode.QRCode(
        version=config.version,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=config.box_size,
        border=config.border,
    )
    qr.add_data(config.data.strip())
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color=config.fill_color, back_color=config.back_color).convert("RGB")

    photo = _load_image(config.photo_path) if config.photo_path else None
    if photo is not None:
        qr_img = apply_photo_style(qr_img, photo, config.back_color, config.photo_bg_mix)

    return qr_img


def apply_photo_style(
    qr_img: Image.Image,
    photo: Image.Image,
    back_color: str,
    background_mix: float,
) -> Image.Image:
    """
    Blend a user photo into the QR modules while keeping the background clean.
    Keeps the modules darker than the background so scanners can still read it.
    """
    photo = photo.convert("RGB")
    module_mask = ImageOps.invert(qr_img.convert("L"))  # white background -> 0, modules -> 255
    module_bbox = module_mask.getbbox()

    photo_canvas = Image.new("RGB", qr_img.size, back_color)
    if module_bbox:
        target_size = (module_bbox[2] - module_bbox[0], module_bbox[3] - module_bbox[1])
        fitted = ImageOps.fit(photo, target_size, method=Image.Resampling.LANCZOS)
        photo_canvas.paste(fitted, module_bbox)
    else:
        photo_canvas = ImageOps.fit(photo, qr_img.size, method=Image.Resampling.LANCZOS)

    module_photo = ImageEnhance.Contrast(photo_canvas).enhance(2.4)
    module_photo = ImageEnhance.Brightness(module_photo).enhance(0.4)
    module_photo = ImageEnhance.Color(module_photo).enhance(0.85)

    background = Image.new("RGB", qr_img.size, back_color)

    faint = ImageEnhance.Brightness(photo_canvas).enhance(1.25)
    faint = ImageEnhance.Contrast(faint).enhance(0.7)
    faint = ImageEnhance.Color(faint).enhance(0.95)
    background = Image.blend(background, faint, background_mix)
    background = ImageEnhance.Brightness(background).enhance(1.0)

    return Image.composite(module_photo, background, module_mask)


def create_qr_code(
    data: str,
    *,
    output_path: Optional[Path] = None,
    fill_color: str = "black",
    back_color: str = "white",
    photo: Optional[ImageSource] = None,
    photo_bg_mix: float = 0.45,
    version: Optional[int] = None,
    box_size: int = 10,
    border: int = 4,
) -> Image.Image:
    """High-level helper for generating a QR image from function arguments."""
    config = QRConfig(
        data=data,
        output_path=output_path,
        fill_color=fill_color,
        back_color=back_color,
        photo_path=photo,
        photo_bg_mix=photo_bg_mix,
        version=version,
        box_size=box_size,
        border=border,
    )
    qr_img = generate_qr_image(config)
    if output_path:
        qr_img.save(output_path)
    return qr_img


def qr_image_bytes(config: QRConfig, fmt: str = "PNG") -> io.BytesIO:
    """Render a QR image from the config and return it as an in-memory buffer."""
    image = generate_qr_image(config)
    buffer = io.BytesIO()
    image.save(buffer, format=fmt)
    buffer.seek(0)
    return buffer


def _coerce_float(value: Optional[str], default: float) -> float:
    try:
        return float(value) if value not in {"", None} else default
    except (TypeError, ValueError):
        return default


def _coerce_int(value: Optional[str], default: Optional[int]) -> Optional[int]:
    if value in {"", None}:
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _read_upload(field: str) -> Optional[io.BytesIO]:
    file_storage = request.files.get(field)
    if not file_storage or not file_storage.filename:
        return None
    file_storage.stream.seek(0)
    payload = file_storage.read()
    buffer = io.BytesIO(payload)
    buffer.seek(0)
    return buffer


APP_ROOT = Path(__file__).resolve().parent
app = Flask(__name__, static_folder=None)


@app.get("/")
def index() -> "flask.wrappers.Response":
    """Serve the minimal frontend."""
    return send_file(APP_ROOT / "index.html")


@app.post("/generate")
def generate_endpoint():
    """Handle QR generation requests from the browser."""
    data = request.form.get("data", "").strip()
    if not data:
        return jsonify({"error": "Data is required"}), 400

    fill_color = request.form.get("fill_color", "black") or "black"
    back_color = request.form.get("back_color", "white") or "white"
    border = _coerce_int(request.form.get("border"), 4) or 4

    photo_source = _read_upload("photo")

    default_box = 18 if photo_source else 10
    default_version = 4 if photo_source else None
    default_photo_mix = 0.65 if photo_source else 0.45

    box_size = _coerce_int(request.form.get("box_size"), default_box) or default_box
    version = _coerce_int(request.form.get("version"), default_version)
    photo_bg_mix = _coerce_float(request.form.get("photo_bg_mix"), default_photo_mix)

    config = QRConfig(
        data=data,
        fill_color=fill_color,
        back_color=back_color,
        photo_path=photo_source,
        photo_bg_mix=photo_bg_mix,
        version=version,
        box_size=box_size,
        border=border,
    )

    buffer = qr_image_bytes(config)
    return send_file(
        buffer,
        mimetype="image/png",
        as_attachment=False,
        download_name="qr_code.png",
    )


if __name__ == "__main__":
    app.run(debug=True)
