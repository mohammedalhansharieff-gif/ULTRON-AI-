"""
camera_capture.py — Capture and save webcam photos to disk, or open the last captured image.
Auto-discovered by core/action_loader.py.
"""
from __future__ import annotations

import os
import platform
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Optional

_CAPTURE_DIR = Path.home() / "Pictures" / "Ultron_Captures"
_LAST_CAPTURED_PATH: Optional[Path] = None


def get_last_captured_path() -> Optional[Path]:
    """Return the most recently captured image path, if it exists."""
    global _LAST_CAPTURED_PATH
    if _LAST_CAPTURED_PATH and _LAST_CAPTURED_PATH.exists():
        return _LAST_CAPTURED_PATH
    if _CAPTURE_DIR.exists():
        files = sorted(_CAPTURE_DIR.glob("capture_*.png"), key=lambda p: p.stat().st_mtime, reverse=True)
        if files:
            _LAST_CAPTURED_PATH = files[0]
            return _LAST_CAPTURED_PATH
    return None


def open_image_file(path: Path) -> str:
    """Open an image file with the OS default viewer."""
    if not path or not path.exists():
        return "No captured image found yet, Boss. Say 'capture image' first."
    try:
        if platform.system() == "Windows":
            os.startfile(str(path))
        elif platform.system() == "Darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])
        return f"Opened captured image: {path.name}"
    except Exception as e:
        return f"Could not open image {path}: {e}"


def capture_camera_image(player=None) -> tuple[bool, str, Optional[Path]]:
    """Capture a frame from the active camera stream or webcam and save as PNG."""
    global _LAST_CAPTURED_PATH
    img_bytes: Optional[bytes] = None

    if player is not None and hasattr(player, "is_camera_active") and player.is_camera_active():
        try:
            img_bytes = player.get_latest_camera_frame()
        except Exception:
            img_bytes = None

    if not img_bytes:
        try:
            from actions.screen_processor import _capture_camera
            img_bytes, _ = _capture_camera()
        except Exception as e:
            return False, f"Camera capture failed: {e}", None

    if not img_bytes:
        return False, "Camera returned no image frame.", None

    _CAPTURE_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = _CAPTURE_DIR / f"capture_{ts}.png"
    out_path.write_bytes(img_bytes)
    _LAST_CAPTURED_PATH = out_path
    return True, f"Image captured and saved to {out_path}", out_path


def camera_capture_handler(parameters: dict, player=None, **kwargs) -> str:
    action = str((parameters or {}).get("action", "capture")).lower().strip()
    if action in ("open", "show", "view"):
        return open_image_file(get_last_captured_path())
    ok, msg, _ = capture_camera_image(player=player)
    return msg


TOOL = {
    "name": "camera_capture",
    "description": (
        "Captures a photo/image from the webcam and saves it to disk, or opens/shows the last captured image. "
        "Use when user says 'capture image', 'take a photo', 'image capture kar', 'show captured image'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "'capture' (default) to take and save a photo, or 'open'/'show' to view the last captured photo.",
            }
        },
        "required": [],
    },
    "handler": camera_capture_handler,
}
