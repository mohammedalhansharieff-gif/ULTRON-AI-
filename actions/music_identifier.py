"""
Song & Music Identifier for Ultron.
Listens to ambient audio / playing music via microphone (or system sound),
identifies the song using Shazam recognition, and automatically plays it on YouTube.
"""
from __future__ import annotations

import os
import sys
import time
import asyncio
import tempfile
import webbrowser
from pathlib import Path
from urllib.parse import quote_plus

try:
    import sounddevice as sd
    import numpy as np
    import soundfile as sf
    from shazamio import Shazam
    _SHAZAM_OK = True
except ImportError:
    _SHAZAM_OK = False


def _play_on_youtube(query: str) -> bool:
    """Searches and opens the song directly on YouTube."""
    try:
        from actions.youtube_video import _search_video_id, _open_url
        vid = _search_video_id(query)
        if vid:
            url = f"https://www.youtube.com/watch?v={vid}"
            _open_url(url)
            return True
    except Exception as e:
        print(f"[MusicIdentifier] YouTube helper fallback: {e}")

    # Fallback to direct browser search/play
    search_url = f"https://www.youtube.com/results?search_query={quote_plus(query)}"
    webbrowser.open(search_url)
    return True


async def _listen_and_identify(duration: int = 7) -> dict | None:
    """Records audio for `duration` seconds and identifies it via Shazam."""
    sample_rate = 44100
    channels = 1

    # Record audio
    print(f"[MusicIdentifier] 🎙️ Listening to music for {duration} seconds...")
    recording = sd.rec(int(duration * sample_rate), samplerate=sample_rate, channels=channels, dtype="float32")
    sd.wait()

    temp_wav = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
            temp_wav = tf.name
        sf.write(temp_wav, recording, sample_rate)

        shazam = Shazam()
        out = await shazam.recognize(temp_wav)
        track = out.get("track")
        if track:
            title = track.get("title", "")
            subtitle = track.get("subtitle", "") # usually the artist
            share_url = track.get("url", "")
            return {
                "title": title,
                "artist": subtitle,
                "share_url": share_url,
                "track": track
            }
        return None
    finally:
        if temp_wav and os.path.exists(temp_wav):
            try:
                os.remove(temp_wav)
            except Exception:
                pass


def identify_song(
    parameters: dict | None = None,
    player=None,
    speak=None,
    session_memory=None,
    response=None,
) -> str:
    params = parameters or {}
    duration = int(params.get("duration", 7))
    duration = max(4, min(duration, 15)) # clamp between 4s and 15s
    auto_play = params.get("auto_play", True)

    if not _SHAZAM_OK:
        return "Music recognition libraries missing. Please run: pip install shazamio sounddevice soundfile numpy"

    if player:
        player.write_log(f"[Music] 🎵 Listening to identify playing track ({duration}s)...")
    if speak:
        speak("Listening to the music now, Boss. Hold on.")

    try:
        # Run recognition in async loop
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # If already running loop (e.g. inside thread executor or existing loop)
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as pool:
                    info = pool.submit(lambda: asyncio.run(_listen_and_identify(duration))).result()
            else:
                info = loop.run_until_complete(_listen_and_identify(duration))
        except RuntimeError:
            info = asyncio.run(_listen_and_identify(duration))

        if not info or not info.get("title"):
            msg = "I could not identify this track, Boss. The audio might be too faint or muffled."
            if speak:
                speak(msg)
            return msg

        title = info["title"]
        artist = info.get("artist", "")
        full_query = f"{title} {artist}".strip()

        log_msg = f"Identified Track: '{title}' by {artist}"
        if player:
            player.write_log(f"[Music] ✅ {log_msg}")
        print(f"[MusicIdentifier] {log_msg}")

        reply = f"Recognized track: {title} by {artist}."

        if auto_play:
            reply += f" Launching on YouTube now."
            if speak:
                speak(f"That's {title} by {artist}, Boss. Playing it on YouTube now.")
            _play_on_youtube(f"{full_query} song")
        else:
            if speak:
                speak(f"That's {title} by {artist}, Boss.")

        return reply

    except Exception as e:
        err_msg = f"Failed to identify music: {e}"
        print(f"[MusicIdentifier] ❌ Error: {e}")
        return err_msg


TOOL = {
    "name": "identify_song",
    "description": "Listens to the audio/song playing in the environment or on the computer, identifies what song it is using acoustic fingerprinting (Shazam), and optionally opens and plays it on YouTube. Use this whenever the user asks to identify a song, listen to music playing, 'gana sun kar bata', 'which song is this', or 'detect song and play'.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "duration": {
                "type": "INTEGER",
                "description": "How many seconds to listen for the song (default: 7 seconds, range 4-15)."
            },
            "auto_play": {
                "type": "BOOLEAN",
                "description": "Whether to automatically open and play the identified song on YouTube (default: true)."
            }
        },
        "required": []
    },
    "handler": identify_song,
}
