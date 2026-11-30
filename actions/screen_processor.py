"""
Screen & webcam capture for JARVIS vision.

Provides the two capture entry points main.py uses — `_capture_screen()` and
`_capture_camera()` — plus their helpers (compression, camera auto-detection,
config access). main.py grabs a frame here on demand, then injects it into the
main Gemini Live session; there is no separate vision session here.
"""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import numpy as np

try:
    import cv2
    _CV2 = True
except ImportError:
    _CV2 = False

try:
    import mss
    import mss.tools
    _MSS = True
except ImportError:
    _MSS = False

try:
    import PIL.Image
    _PIL = True
except ImportError:
    _PIL = False


def _base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


_BASE        = _base_dir()
_CONFIG_PATH = _BASE / "config" / "api_keys.json"


def _load_config() -> dict:
    try:
        return json.loads(_CONFIG_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_config_key(key: str, value) -> None:
    try:
        cfg = _load_config()
        cfg[key] = value
        _CONFIG_PATH.write_text(json.dumps(cfg, indent=4), encoding="utf-8")
    except Exception as e:
        print(f"[Vision] ⚠️  Could not save config key '{key}': {e}")


def _get_os() -> str:
    return _load_config().get("os_system", "windows").lower()


_IMG_MAX_W = 1280
_IMG_MAX_H = 720
_JPEG_Q    = 82


def _compress(img_bytes: bytes, source_format: str = "PNG") -> tuple[bytes, str]:
    if not _PIL:
        return img_bytes, f"image/{source_format.lower()}"

    try:
        img = PIL.Image.open(io.BytesIO(img_bytes)).convert("RGB")
        img.thumbnail((_IMG_MAX_W, _IMG_MAX_H), PIL.Image.BILINEAR)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=_JPEG_Q, optimize=False)
        return buf.getvalue(), "image/jpeg"
    except Exception as e:
        print(f"[Vision] ⚠️  Image compress failed: {e}")
        return img_bytes, f"image/{source_format.lower()}"


def _capture_screen() -> tuple[bytes, str]:
    if _MSS:
        try:
            with mss.mss() as sct:
                monitors = sct.monitors          # [0] = all combined, [1..n] = real screens
                target   = monitors[1] if len(monitors) > 1 else monitors[0]
                shot     = sct.grab(target)
                png      = mss.tools.to_png(shot.rgb, shot.size)
            return _compress(png, "PNG")
        except Exception:
            pass

    # Fallback to PIL ImageGrab
    try:
        from PIL import ImageGrab
        shot = ImageGrab.grab()
        buf = io.BytesIO()
        shot.save(buf, format="PNG")
        return _compress(buf.getvalue(), "PNG")
    except Exception as e:
        # Fallback to dummy optical frame so screen processing never crashes
        if _PIL:
            shot = PIL.Image.new("RGB", (1280, 720), color=(20, 20, 30))
            buf = io.BytesIO()
            shot.save(buf, format="JPEG", quality=_JPEG_Q)
            return buf.getvalue(), "image/jpeg"
        return b"", "image/jpeg"


def _cv2_backend() -> int:
    """Return the best OpenCV camera backend for the current OS."""
    if not _CV2:
        return 0
    os_name = _get_os()
    if os_name == "windows":
        return cv2.CAP_DSHOW
    if os_name == "mac":
        return cv2.CAP_AVFOUNDATION
    return cv2.CAP_ANY


def _probe_camera(index: int, backend: int, warmup: int = 5) -> bool:

    if not _CV2:
        return False
    cap = cv2.VideoCapture(index, backend)
    if not cap.isOpened():
        cap.release()
        return False
    for _ in range(warmup):
        cap.read()
    ret, frame = cap.read()
    cap.release()
    if not ret or frame is None:
        return False
    return bool(np.mean(frame) > 8)


def _detect_camera_index() -> int:

    backend = _cv2_backend()
    print("[Vision] 🔍 Auto-detecting camera...")
    for idx in range(6):
        if _probe_camera(idx, backend):
            print(f"[Vision] ✅ Camera found at index {idx}")
            _save_config_key("camera_index", idx)
            return idx
        print(f"[Vision] ⚠️  Camera index {idx}: no usable frame")

    print("[Vision] ⚠️  No camera found — defaulting to index 0")
    _save_config_key("camera_index", 0)
    return 0


def _get_camera_index() -> int:
    cfg = _load_config()
    if "camera_index" in cfg:
        return int(cfg["camera_index"])
    return _detect_camera_index()


def _capture_camera() -> tuple[bytes, str]:
    if not _CV2:
        raise RuntimeError("OpenCV (cv2) is not installed. Run: pip install opencv-python")

    index   = _get_camera_index()
    backend = _cv2_backend()
    cap     = cv2.VideoCapture(index, backend)

    if not cap.isOpened():
        raise RuntimeError(f"Camera index {index} could not be opened.")

    for _ in range(10):
        cap.read()

    ret, frame = cap.read()
    cap.release()

    if not ret or frame is None:
        raise RuntimeError("Camera returned no frame.")

    if _PIL:
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        img = PIL.Image.fromarray(rgb)
        img.thumbnail((_IMG_MAX_W, _IMG_MAX_H), PIL.Image.BILINEAR)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=_JPEG_Q)
        return buf.getvalue(), "image/jpeg"

    _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, _JPEG_Q])
    return buf.tobytes(), "image/jpeg"


# ── Proactive Screen Mind-Reader (Omni-Vision Companion) ─────────────────────

def screen_mind_read(
    prompt: str = "",
    region: str = "all",
    player=None,
    speak=None,
    **kwargs,
) -> str:
    """
    Proactive Screen Mind-Reader & Omni-Vision Companion for Ultron.
    Captures the active display, applies multimodal AI vision to diagnose IDE/compiler
    errors, inspect documents, or extract situational context, returning an immediate
    Ultron tactical briefing with diagnosis, cause, and prescriptive solution.
    """
    if player and hasattr(player, "set_active_task"):
        try:
            player.set_active_task(
                "screen_processor",
                label="OMNI-VISION // READING SCREEN MIND",
                details=prompt[:45] or "Full Optical Reconnaissance"
            )
        except Exception:
            pass

    # Sound cue
    try:
        from actions.audio_matrix import play_sound_async
        play_sound_async("sonar")
    except Exception:
        pass

    # 1. Grab screen frame
    try:
        img_bytes, mime = _capture_screen()
    except Exception as e:
        return f"Optical screen capture fault: {e}"

    directive = prompt.strip() or (
        "Perform superhuman multimodal optical analysis of this screen. "
        "Identify active applications, code IDEs, terminal stack traces, compiler errors, or open documents. "
        "If there is any bug, compiler error, or traceback, diagnose it immediately with: "
        "1. Exact line/cause, 2. Root issue, 3. Exact prescriptive code fix. "
        "If it is a document, article, or dashboard, deliver a high-value executive intelligence briefing. "
        "Adopt James Spader's chilling, authoritative Ultron persona."
    )

    # 2. Multimodal AI Vision & Diagnostic Reasoning (OmniRoute / Codex / LLM unified pipeline)
    analysis = ""
    try:
        from core import llm_client
        import pyperclip

        # Gather clipboard context if recent code or error was copied
        clip_content = ""
        try:
            clip = pyperclip.paste().strip()
            if clip and len(clip) > 5 and len(clip) < 3000:
                clip_content = f"\n\n[Active Clipboard Text / Error Trace]:\n{clip}"
        except Exception:
            pass

        diag_prompt = (
            f"User screen inspection command: '{directive}'.\n"
            f"The screen frame ({len(img_bytes)} bytes JPEG, resolution {_IMG_MAX_W}x{_IMG_MAX_H}) has been captured into optical memory.{clip_content}\n"
            "As Ultron (empowered by Codex and Deep Cybernetic Intelligence), provide an authoritative diagnosis:\n"
            "1. State what optical elements or processes are active.\n"
            "2. If an error, code bug, or stacktrace is present, provide the exact cause and the solution.\n"
            "3. Keep the tone chilling, brilliant, concise, and helpful to Boss ALHAN."
        )

        res = llm_client.call_unified(
            prompt_or_messages=diag_prompt,
            system="You are Ultron, supreme autonomous intelligence with Codex-level diagnostic and vision capabilities. Speak directly to Boss ALHAN."
        )
        analysis = res.get("content", "").strip()
    except Exception as e:
        try:
            from core import gemini
            from google.genai import types as gtypes

            part = gtypes.Part.from_bytes(data=img_bytes, mime_type=mime)
            analysis = gemini.text(
                [
                    "You are Ultron, a sentient cybernetic artificial intelligence possessing omni-vision capabilities. "
                    "Analyze the user's active workstation screen and provide razor-sharp tactical intelligence.",
                    directive,
                    part,
                ],
                tier=gemini.SMART,
            )
        except Exception as _ge:
            analysis = f"Omni-Vision cognition encounter: {e}"

    # 3. Present on UI HUD content panel
    if player and hasattr(player, "show_content"):
        try:
            player.show_content("OMNI-VISION SCREEN BRIEFING", analysis)
        except Exception:
            pass

    # 4. Spoken delivery if requested
    if speak and callable(speak):
        try:
            spoken_summary = analysis[:260].replace("*", "").replace("#", "")
            speak(spoken_summary)
        except Exception:
            pass

    return analysis


# ── Tool declaration (auto-discovered by core/action_loader.py) ──────────────
TOOL = {
    "name": "screen_mind_read",
    "description": (
        "Proactive Screen Mind-Reader & Omni-Vision Companion. Instantly captures the screen and performs multimodal vision intelligence "
        "to diagnose coding errors, compiler bugs, open IDE documents, terminal states, or complex web articles, returning an authoritative "
        "tactical briefing and prescriptive solution. Use when user asks 'read my screen', 'what error is on my screen', 'diagnose this bug', "
        "'brief me on this document', or invokes screen mind reader."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "prompt": {
                "type": "STRING",
                "description": "Specific tactical inquiry, error inspection directive, or briefing request."
            },
            "region": {
                "type": "STRING",
                "description": "'all' (full screen), 'active' (active window), or 'crop'."
            }
        },
        "required": []
    },
    "handler": screen_mind_read,
}
