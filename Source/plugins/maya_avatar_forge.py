import asyncio
import json
import random
import subprocess
import time
import urllib.request
from pathlib import Path
import places
from config import env
from registry import jarvis_tool, schema, STRING

REPO_DIR = Path(__file__).resolve().parent.parent
AVATAR_OUT_DIR = REPO_DIR / "maya-preview" / "avatar"
COMFYUI_URL = "http://127.0.0.1:8188"

EXPRESSIONS = {
    "neutral": "calm gentle smile, closed mouth, relaxed eyes",
    "talking": "open mouth speaking, energetic expression, bright eyes",
    "happy": "big joyful grin, closed smiling eyes, cheerful",
    "smug": "playful confident smirk, half-lidded eyes, raised eyebrow",
    "shocked": "wide surprised eyes, small open mouth, shocked expression"
}

def _is_comfy_up() -> bool:
    try:
        with urllib.request.urlopen(f"{COMFYUI_URL}/system_stats", timeout=2) as r:
            return r.status == 200
    except Exception:
        return False

async def _ensure_comfy_running():
    if _is_comfy_up():
        return
    comfy_dir = places.MEDIA/'ComfyUI'/'ComfyUI_windows_portable'
    bat = comfy_dir / "run_amd_gpu_enable_dynamic_vram.bat"
    if not bat.exists():
        bat = comfy_dir / "run_amd_gpu.bat"
    subprocess.Popen(
        ["cmd.exe", "/c", str(bat)],
        cwd=str(comfy_dir),
        creationflags=subprocess.CREATE_NEW_CONSOLE
    )
    deadline = time.time() + 120
    while time.time() < deadline:
        if _is_comfy_up():
            return
        await asyncio.sleep(2.0)
    raise RuntimeError(f"ComfyUI did not respond on {COMFYUI_URL} within 120s.")

def _detect_checkpoint() -> str:
    with urllib.request.urlopen(f"{COMFYUI_URL}/object_info/CheckpointLoaderSimple", timeout=10) as resp:
        info = json.loads(resp.read().decode("utf-8"))
        models = info["CheckpointLoaderSimple"]["input"]["required"]["ckpt_name"][0]
        if not models:
            raise RuntimeError("No checkpoints found in ComfyUI! Place a .safetensors model in models/checkpoints.")
        for m in models:
            if any(k in m.lower() for k in ["illustrious", "noob", "pony", "anime", "xl", "flux"]):
                return m
        return models[0]

def _build_workflow(ckpt_name: str, positive: str, negative: str, seed: int, prefix: str) -> dict:
    return {
        "3": {
            "class_type": "KSampler",
            "inputs": {
                "seed": seed, "steps": 26, "cfg": 7.0,
                "sampler_name": "euler_ancestral", "scheduler": "normal", "denoise": 1.0,
                "model": ["4", 0], "positive": ["6", 0], "negative": ["7", 0], "latent_image": ["5", 0]
            }
        },
        "4": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": ckpt_name}},
        "5": {"class_type": "EmptyLatentImage", "inputs": {"width": 832, "height": 1216, "batch_size": 1}},
        "6": {"class_type": "CLIPTextEncode", "inputs": {"text": positive, "clip": ["4", 1]}},
        "7": {"class_type": "CLIPTextEncode", "inputs": {"text": negative, "clip": ["4", 1]}},
        "8": {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["4", 2]}},
        "9": {"class_type": "SaveImage", "inputs": {"filename_prefix": prefix, "images": ["8", 0]}}
    }

def _render_batch(seed_str: str, custom_style: str) -> str:
    AVATAR_OUT_DIR.mkdir(parents=True, exist_ok=True)
    ckpt_name = _detect_checkpoint()
    locked_seed = int(seed_str) if seed_str and seed_str.strip().isdigit() else random.randint(100000, 999999999)
    style = custom_style.strip() or (
        "silver-white bob hair with glowing cyan streaks, glowing cyan eyes, "
        "sleek dark techwear jacket with holographic collar"
    )

    base = (
        f"masterpiece, best quality, very aesthetic, absurdres, 1girl, solo, Maya AI virtual assistant, {style}, "
        "front-facing bust-up portrait, symmetrical face, looking at viewer, "
        "simple white background, clean plain white backdrop, flat studio lighting, crisp lineart, anime key visual style"
    )
    neg = "lowres, bad anatomy, extra fingers, text, watermark, signature, complex background, gradient background, 3d render, realistic, blurry"

    saved = []
    for expr, tags in EXPRESSIONS.items():
        wf = _build_workflow(ckpt_name, f"{base}, {tags}", neg, locked_seed, f"maya_{expr}")
        req = urllib.request.Request(
            f"{COMFYUI_URL}/prompt",
            data=json.dumps({"prompt": wf}).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            prompt_id = json.loads(resp.read().decode("utf-8"))["prompt_id"]

        while True:
            time.sleep(1.5)
            with urllib.request.urlopen(f"{COMFYUI_URL}/history/{prompt_id}", timeout=10) as h:
                hist = json.loads(h.read().decode("utf-8"))
                if prompt_id in hist:
                    img = hist[prompt_id]["outputs"]["9"]["images"][0]
                    url = f"{COMFYUI_URL}/view?filename={img['filename']}&subfolder={img['subfolder']}&type={img['type']}"
                    dest = AVATAR_OUT_DIR / f"maya_{expr}.png"
                    urllib.request.urlretrieve(url, dest)
                    saved.append(dest.name)
                    break

    return f"Forged 5 avatar expressions using {ckpt_name} (seed={locked_seed}) in maya-preview/avatar/: {', '.join(saved)}"

# @jarvis_tool("start_comfyui",
#     "ONLY call this when the user explicitly says the word ComfyUI. Start ComfyUI on this PC.",
#     schema(),
#     "low"
# )
async def start_comfyui() -> str:
    try:
        await _ensure_comfy_running()
        return f"ComfyUI is running and ready at {COMFYUI_URL}."
    except Exception as exc:
        return f"Could not start ComfyUI: {exc}"

@jarvis_tool(
    "forge_maya_avatar",
    "Auto-start ComfyUI if needed and generate Maya's 5-expression 2D transparent avatar pack.",
    schema(seed=STRING, appearance=STRING),
    "low"
)
async def forge_maya_avatar(seed: str = "", appearance: str = "") -> str:
    try:
        await _ensure_comfy_running()
        return await asyncio.to_thread(_render_batch, seed, appearance)
    except Exception as exc:
        return f"Avatar forge error: {exc}"







def parse(text: str):
    return None

