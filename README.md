# QR Code Generator

Flexible QR code generator that supports custom colors, per-pixel styling with user photos, and a lightweight Flask web server that powers a form-based UI or REST-style requests.

## Features
- Generate production-quality PNG QR codes with high error correction.
- Optional background/photo blending to personalize the QR modules.
- Simple Flask endpoint (`/generate`) plus a ready-to-use `index.html`.
- Reusable Python helpers (`create_qr_code`, `generate_qr_image`, `qr_image_bytes`) for scripting or integrating elsewhere.

## Requirements
- Python 3.9+
- pip packages: `qrcode[pil]`, `Pillow`, `Flask`

Install the dependencies once:

```powershell
pip install qrcode[pil] pillow flask
```

## Running the Web App
1. From the project directory run the Flask server:
   ```powershell
   python QR_Code.py
   ```
2. Open your browser to the URL shown in the console (default `http://127.0.0.1:5000/`).
3. Use the form in `index.html` to:
   - Enter the text/URL you want encoded.
   - Adjust colors (`fill_color`, `back_color`), QR version, box size, and border.
   - Upload an optional photo to blend into the modules (set the background mix slider to control intensity).
4. Submit the form to instantly display/download the generated QR PNG.

> `index.html` is intentionally minimal—edit it to brand the UI or add validation without changing the backend.

## REST Endpoint
`POST /generate` (multipart form or `application/x-www-form-urlencoded`)

| Field | Type | Description |
| ----- | ---- | ----------- |
| `data` | string | **Required** payload to encode. |
| `fill_color` | string | Module color name or hex (default `black`). |
| `back_color` | string | Background color (default `white`). |
| `border` | integer | Quiet-zone thickness in boxes (default `4`). |
| `box_size` | integer | Pixel size per box (default `10`, auto-bumps when photo included). |
| `version` | integer | QR version 1-40; omit/`None` to auto-fit. |
| `photo_bg_mix` | float | Blend strength (0-1) when a photo is provided. |
| `photo` | file | Optional image file to merge into the QR modules. |

Successful responses stream a PNG image (`image/png`). Validation issues return JSON errors with HTTP 400.

## Programmatic Usage
You can skip Flask entirely and call the helpers in `QR_Code.py`:

```python
from pathlib import Path
from QR_Code import create_qr_code

create_qr_code(
    data="https://example.com",
    output_path=Path("example.png"),
    fill_color="#1f2933",
    back_color="white",
    photo="portrait.jpg",             # or leave None
    photo_bg_mix=0.5,
    version=5,
    box_size=12,
    border=4,
)
```

`create_qr_code` returns a `PIL.Image.Image`, so you can further process it or skip `output_path` and handle saving yourself.

## Tips
- Higher error correction (already set to `ERROR_CORRECT_H`) is essential when blending photos; keep strong contrast between modules and background for scan reliability.
- If a photo is mixed in, expect the script to auto-adjust `box_size`, `version`, and `photo_bg_mix` unless you explicitly supply values.
- For deployment behind a production server, wrap the Flask `app` with a WSGI server such as Gunicorn or Waitress.

Enjoy customizing and sharing your QR codes!
