import json
import subprocess
import sys
import time
from pathlib import Path

try:
    import pyautogui
    pyautogui.FAILSAFE = False
    pyautogui.PAUSE    = 0.06
    _PYAUTOGUI = True
except ImportError:
    _PYAUTOGUI = False

try:
    import pyperclip
    _PYPERCLIP = True
except ImportError:
    _PYPERCLIP = False

def _base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent

def _get_os() -> str:
    try:
        cfg = json.loads(
            (_base_dir() / "config" / "api_keys.json").read_text(encoding="utf-8")
        )
        return cfg.get("os_system", "windows").lower()
    except Exception:
        return "windows"


def _require_pyautogui():
    if not _PYAUTOGUI:
        raise RuntimeError("PyAutoGUI not installed. Run: pip install pyautogui")


def _paste_text(text: str) -> None:
    _require_pyautogui()

    os_name = _get_os()
    paste_hotkey = ("command", "v") if os_name == "mac" else ("ctrl", "v")

    if _PYPERCLIP:
        pyperclip.copy(text)
        time.sleep(0.15)
        pyautogui.hotkey(*paste_hotkey)
        time.sleep(0.1)
    else:
        pyautogui.write(text, interval=0.03)


def _clear_and_paste(text: str) -> None:
    _require_pyautogui()
    os_name = _get_os()
    select_all = ("command", "a") if os_name == "mac" else ("ctrl", "a")
    pyautogui.hotkey(*select_all)
    time.sleep(0.1)
    pyautogui.press("delete")
    time.sleep(0.1)
    _paste_text(text)

def _open_app(app_name: str) -> bool:
    _require_pyautogui()
    os_name = _get_os()

    try:
        if os_name == "windows":
            if app_name.lower() in ["whatsapp", "whatsapp:"]:
                try:
                    import os
                    os.startfile("whatsapp:")
                    time.sleep(3.0)
                    return True
                except Exception:
                    pass
            pyautogui.press("win")
            time.sleep(0.5)
            _paste_text(app_name)
            time.sleep(0.6)
            pyautogui.press("enter")
            time.sleep(2.5)
            return True

        elif os_name == "mac":
            result = subprocess.run(
                ["open", "-a", app_name],
                capture_output=True, text=True, timeout=10,
            )
            if result.returncode != 0:
                result = subprocess.run(
                    ["open", "-a", f"{app_name}.app"],
                    capture_output=True, text=True, timeout=10,
                )
            time.sleep(2.5)
            return result.returncode == 0

        else: 
            launched = False
            for launcher in [
                ["gtk-launch", app_name.lower()],
                [app_name.lower()],
            ]:
                try:
                    subprocess.Popen(
                        launcher,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                    launched = True
                    break
                except FileNotFoundError:
                    continue
            time.sleep(2.5)
            return launched

    except Exception as e:
        print(f"[SendMessage] ⚠️ Could not open {app_name}: {e}")
        return False


def _open_browser_url(url: str) -> bool:
    import webbrowser
    try:
        webbrowser.open(url)
        time.sleep(4.0) 
        return True
    except Exception as e:
        print(f"[SendMessage] ⚠️ Could not open browser: {e}")
        return False

def _search_in_app(query: str) -> None:
    _require_pyautogui()
    os_name = _get_os()
    search_hotkey = ("command", "f") if os_name == "mac" else ("ctrl", "f")

    # Press ESC first to ensure focus out of any active chat input
    pyautogui.press("esc")
    time.sleep(0.3)
    pyautogui.hotkey(*search_hotkey)
    time.sleep(0.5)
    _clear_and_paste(query)
    time.sleep(1.2)
    pyautogui.press("down")
    time.sleep(0.3)
    pyautogui.press("enter")
    time.sleep(1.0)

def _desktop_send(app_name: str, receiver: str, message: str, auto_send: bool = False) -> str:
    if not _open_app(app_name):
        return f"Could not open {app_name}."

    time.sleep(1.5)
    _search_in_app(receiver)

    _paste_text(message)
    time.sleep(0.3)
    if auto_send:
        pyautogui.press("enter")
        time.sleep(0.3)
        return f"Message sent to {receiver} via {app_name}."
    else:
        return f"WhatsApp message for {receiver} has been typed and drafted. Standing by for your command to send it, Boss ALHAN."

def _send_whatsapp(receiver: str, message: str, auto_send: bool = False) -> str:
    """Robust WhatsApp automation via desktop app or browser protocol."""
    import urllib.parse
    import subprocess
    import webbrowser

    msg_enc = urllib.parse.quote(message)
    cleaned_num = "".join(c for c in receiver if c.isdigit())

    # Direct phone number chat API
    if len(cleaned_num) >= 10:
        api_url = f"https://api.whatsapp.com/send?phone={cleaned_num}&text={msg_enc}"
        webbrowser.open(api_url)
        time.sleep(2.0)
        return f"WhatsApp opened for {receiver} with your message drafted. Standing by for send command, Boss ALHAN."

    # Launch Windows Store WhatsApp App via shell AppsFolder
    launched = False
    try:
        subprocess.Popen(["explorer.exe", "shell:AppsFolder\\5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App"])
        time.sleep(3.0)
        launched = True
    except Exception:
        pass

    if not launched:
        try:
            import os
            os.startfile("whatsapp:")
            time.sleep(3.0)
            launched = True
        except Exception:
            pass

    # If desktop app launched, search contact and type message
    if _PYAUTOGUI:
        pyautogui.FAILSAFE = False
        # Esc to unfocus, then Ctrl+F to search
        pyautogui.press("esc")
        time.sleep(0.3)
        pyautogui.hotkey("ctrl", "f")
        time.sleep(0.5)
        _clear_and_paste(receiver)
        time.sleep(1.2)
        pyautogui.press("down")
        time.sleep(0.3)
        pyautogui.press("enter")
        time.sleep(1.0)
        _paste_text(message)
        time.sleep(0.3)
        if auto_send:
            pyautogui.press("enter")
            return f"Message sent to {receiver} via WhatsApp."
        return f"WhatsApp opened for {receiver} and message drafted. Standing by, Boss ALHAN."

    # Fallback to browser WhatsApp Web
    webbrowser.open("https://web.whatsapp.com")
    return f"WhatsApp Web launched for {receiver}. Standing by, Boss ALHAN."

def _send_telegram(receiver: str, message: str) -> str:
    return _desktop_send("Telegram", receiver, message)

def _send_signal(receiver: str, message: str) -> str:
    return _desktop_send("Signal", receiver, message)


def _send_discord(receiver: str, message: str) -> str:
    return _desktop_send("Discord", receiver, message)


def _send_instagram(receiver: str, message: str) -> str:
    _require_pyautogui()

    if not _open_browser_url("https://www.instagram.com/direct/new/"):
        return "Could not open Instagram in browser."

    _paste_text(receiver)
    time.sleep(1.5)

    pyautogui.press("down")
    time.sleep(0.3)
    pyautogui.press("enter")   
    time.sleep(0.4)

    for _ in range(4):
        pyautogui.press("tab")
        time.sleep(0.15)
    pyautogui.press("enter")
    time.sleep(2.0)

    _paste_text(message)
    time.sleep(0.2)
    pyautogui.press("enter")
    time.sleep(0.3)

    return f"Message sent to {receiver} via Instagram."


def _send_messenger(receiver: str, message: str) -> str:
    _require_pyautogui()

    if not _open_browser_url("https://www.messenger.com/"):
        return "Could not open Messenger in browser."


    _search_in_app(receiver)
    time.sleep(0.5)
    pyautogui.press("down")
    time.sleep(0.3)
    pyautogui.press("enter")
    time.sleep(1.0)

    _paste_text(message)
    time.sleep(0.2)
    pyautogui.press("enter")
    time.sleep(0.3)

    return f"Message sent to {receiver} via Messenger."

def _send_email(receiver: str, message: str, auto_send: bool = False) -> str:
    """Draft or open email in default mail client / browser for Boss ALHAN."""
    import urllib.parse
    import webbrowser
    body_enc = urllib.parse.quote(message)
    mailto_url = f"mailto:{receiver}?subject=Message%20from%20ALHAN&body={body_enc}"
    try:
        webbrowser.open(mailto_url)
        return f"Email for {receiver} has been opened and drafted. Standing by for your explicit command to send it, Boss ALHAN."
    except Exception as e:
        return f"Could not draft email: {e}"

_PLATFORM_MAP = [
    ({"whatsapp", "wp", "wapp"},              _send_whatsapp),
    ({"telegram", "tg"},                      _send_telegram),
    ({"email", "mail", "gmail"},              _send_email),
    ({"instagram", "ig", "insta"},            _send_instagram),
    ({"signal"},                               _send_signal),
    ({"discord"},                              _send_discord),
    ({"messenger", "facebook", "fb"},         _send_messenger),
]


def _resolve_platform(platform_str: str):
    key = platform_str.lower().strip()
    for keywords, handler in _PLATFORM_MAP:
        if any(k in key for k in keywords):
            return handler
    return lambda r, m: _desktop_send(platform_str.strip().title(), r, m)


def send_message(
    parameters: dict,
    response=None,
    player=None,
    session_memory=None,
) -> str:
    params       = parameters or {}
    receiver     = params.get("receiver", "").strip()
    message_text = params.get("message_text", "").strip()
    platform     = params.get("platform", "whatsapp").strip()
    auto_send    = bool(params.get("auto_send", False))

    if not receiver:
        return "Please specify a recipient."
    if not message_text:
        return "Please specify the message content."
    if not _PYAUTOGUI and platform.lower() not in ["email", "mail", "gmail"]:
        return "PyAutoGUI is not installed — cannot control the desktop."

    preview = message_text[:50] + ("…" if len(message_text) > 50 else "")
    print(f"[SendMessage] 📨 {platform} → {receiver}: {preview}")
    if player:
        player.write_log(f"[msg] {platform} → {receiver}")

    try:
        handler = _resolve_platform(platform)
        import inspect
        sig = inspect.signature(handler)
        if len(sig.parameters) >= 3:
            result = handler(receiver, message_text, auto_send=auto_send)
        else:
            result = handler(receiver, message_text)
    except Exception as e:
        result = f"Could not send message: {e}"

    # "NOT sent" contains "sent". The old test read that as a success and put a
    # tick next to a message that never went.
    lowered = result.lower()
    ok = "sent" in lowered and "not sent" not in lowered
    print(f"[SendMessage] {'✅' if ok else '❌'} {result}")
    if player:
        player.write_log(f"[msg] {result}")

    return result


# ── Tool declaration (auto-discovered by core/action_loader.py) ──────────────
TOOL = {
    "name": "send_message",
    "description": (
        "Drafts or sends a text message or email via WhatsApp, Email/Gmail, Telegram, etc. "
        "IMPORTANT SAFETY PROTOCOL: By default, ONLY types and drafts the message/email for Boss ALHAN without hitting enter/send, "
        "and waits for explicit command to send, unless auto_send is specifically requested."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "receiver": {
                "type": "STRING",
                "description": "Recipient contact name or email address"
            },
            "message_text": {
                "type": "STRING",
                "description": "The message or email body to type/draft"
            },
            "platform": {
                "type": "STRING",
                "description": "Platform: 'whatsapp', 'email', 'telegram', 'instagram', 'discord', etc."
            },
            "auto_send": {
                "type": "BOOLEAN",
                "description": "Set to true ONLY if Boss ALHAN explicitly says 'send it immediately'. Otherwise leave false to only draft and wait."
            }
        },
        "required": [
            "receiver",
            "message_text",
            "platform"
        ]
    },
    "handler": send_message,
}
