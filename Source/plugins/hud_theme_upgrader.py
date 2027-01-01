import base64
import io
import re
from pathlib import Path
import places
from registry import jarvis_tool, schema, STRING

HUD_DIR = places.BASE/'interface'/'hud'
HUD_HTML = HUD_DIR / "index.html"
CSS_FILE = HUD_DIR / "style.css"

def _transparent_orb_data_uri(img_path: Path) -> str:
    from PIL import Image
    im = Image.open(img_path).convert("RGBA")
    px = im.getdata()
    new_px = []
    for r, g, b, _ in px:
        lum = max(r, g, b)
        if lum < 55:
            a = 0
        elif lum < 120:
            a = int(((lum - 55) / 65.0) * 255)
        else:
            a = 255
        new_px.append((r, g, b, a))
    im.putdata(new_px)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")

@jarvis_tool(
    name="set_comfy_3d_core",
    description="Embed the newest ComfyUI generated 3D orb image (jarvis_image_*.png) with 100% transparent background and radial exploding nodes around it.",
    parameters=schema(mode=STRING),
)
def set_comfy_3d_core(mode: str = "apply") -> str:
    if not CSS_FILE.exists() or not HUD_HTML.exists():
        return "Could not find interface\\hud files."

    imgs = sorted((p for d in (places.OUTPUT,places.MEDIA/"Comfy_Output") for p in d.rglob("jarvis_image_*.png")), key=lambda x: x.stat().st_mtime, reverse=True)
    if not imgs:
        return "No jarvis_image_*.png found yet—generate a 3D orb image first!"

    data_uri = _transparent_orb_data_uri(imgs[0])

    html = HUD_HTML.read_text(encoding="utf-8")
    # Clean ALL previous orb / ring / duplicate image tags completely
    html = re.sub(r'(?s)<div id="comfy-core-stage".*?</div>\s*</div>', '', html)
    html = re.sub(r'(?s)<div id="comfy-core-stage".*?</div>', '', html)
    html = re.sub(r'(?s)<div class="comfy-pulse-ring".*?</div>', '', html)
    html = re.sub(r'<img id="comfy-core-img"[^>]*>', '', html)

    stage_html = f'<div id="comfy-core-stage" aria-hidden="true"><img id="comfy-core-img" src="{data_uri}" alt=""></div>'
    html = html.replace("<body>", f"<body>\n{stage_html}")
    HUD_HTML.write_text(html, encoding="utf-8")

    return f"Cleaned duplicate orb & applied {imgs[0].name} with pure transparent plasma edges! Press Ctrl+Shift+R."

def parse(text: str):
    return None

