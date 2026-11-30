"""
Song & Music Identifier for Ultron (Powered by Shazam + YTMusic + iTunes Intelligence).
Listens to ambient audio / playing music via microphone,
identifies the song using Shazam acoustic fingerprinting + AI lyrics recognition,
and immediately plays the exact song on YouTube using official YouTube Music / YouTube video ID resolution.
"""
from __future__ import annotations

import os
import re
import sys
import time
import json
import asyncio
import tempfile
import webbrowser
import urllib.request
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

try:
    import speech_recognition as sr
    _SR_OK = True
except ImportError:
    _SR_OK = False

try:
    import ytmusicapi
    _YTMUSIC_OK = True
except ImportError:
    _YTMUSIC_OK = False


def _search_itunes(query: str) -> dict | None:
    """Fallback search using iTunes API if Shazam fails or speech text is captured."""
    try:
        clean = re.sub(r"[^\w\s]", " ", query).strip()
        url = f"https://itunes.apple.com/search?term={quote_plus(clean)}&media=music&limit=1"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode())
            results = data.get("results", [])
            if results:
                return {
                    "title": results[0].get("trackName", ""),
                    "artist": results[0].get("artistName", ""),
                }
    except Exception as e:
        print(f"[MusicIdentifier] iTunes lookup note: {e}")
    return None


def _play_on_youtube(query: str, video_id: str | None = None) -> bool:
    """Searches and opens the song directly on YouTube with immediate autoplay."""
    try:
        if video_id:
            url = f"https://www.youtube.com/watch?v={video_id}"
            webbrowser.open(url)
            return True

        # Try YTMusic direct lookup for exact official video ID
        if _YTMUSIC_OK:
            try:
                yt = ytmusicapi.YTMusic()
                res = yt.search(query, filter="songs")
                if res and res[0].get("videoId"):
                    vid = res[0]["videoId"]
                    url = f"https://www.youtube.com/watch?v={vid}"
                    print(f"[MusicIdentifier] Found exact YTMusic videoId: {vid}")
                    webbrowser.open(url)
                    return True
            except Exception as _ye:
                print(f"[MusicIdentifier] YTMusic search fallback: {_ye}")

        from actions.youtube_video import _search_video_id, _open_url
        vid = _search_video_id(f"{query} official video audio")
        if not vid:
            vid = _search_video_id(query)
        if vid:
            url = f"https://www.youtube.com/watch?v={vid}"
            _open_url(url)
            return True
    except Exception as e:
        print(f"[MusicIdentifier] YouTube helper fallback: {e}")

    # Ultimate fallback to filtered search
    search_url = f"https://www.youtube.com/results?search_query={quote_plus(query)}"
    webbrowser.open(search_url)
    return True


async def _fingerprint_shazam(wav_path: str) -> dict | None:
    try:
        shazam = Shazam()
        out = await shazam.recognize(wav_path)
        track = out.get("track")
        if track:
            return {
                "title": track.get("title", ""),
                "artist": track.get("subtitle", ""),
                "source": "shazam"
            }
    except Exception as e:
        print(f"[MusicIdentifier] Shazam engine error: {e}")
    return None


def _transcribe_lyrics(wav_path: str) -> str:
    """Uses Google STT to listen to sung lyrics from the recorded music chunk."""
    if not _SR_OK:
        return ""
    try:
        recognizer = sr.Recognizer()
        with sr.AudioFile(wav_path) as source:
            audio_data = recognizer.record(source)
        try:
            return recognizer.recognize_google(audio_data, language="hi-IN").strip()
        except Exception:
            return recognizer.recognize_google(audio_data, language="en-IN").strip()
    except Exception:
        return ""


def identify_song(
    parameters: dict | None = None,
    player=None,
    speak=None,
    session_memory=None,
    response=None,
) -> str:
    params = parameters or {}
    duration = int(params.get("duration", 8))
    duration = max(5, min(duration, 15))  # Clamp between 5s and 15s
    auto_play = params.get("auto_play", True)

    if not _SHAZAM_OK:
        return "Music recognition libraries missing. Please run: pip install shazamio sounddevice soundfile numpy ytmusicapi"

    if player:
        player.write_log(f"[Music] 🎵 Audio sensor listening to track for {duration}s...")
    if speak:
        speak("Listening to the music now, Boss. Hold on.")

    temp_wav = None
    try:
        sample_rate = 44100
        channels = 1

        print(f"[MusicIdentifier] 🎙️ Recording {duration}s sample for acoustic fingerprinting...")
        rec = sd.rec(int(duration * sample_rate), samplerate=sample_rate, channels=channels, dtype="float32")
        sd.wait()

        # Amplify audio if low volume
        max_val = np.max(np.abs(rec))
        if max_val > 0.0005 and max_val < 0.5:
            rec = rec * (0.8 / max_val)

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
            temp_wav = tf.name
        sf.write(temp_wav, rec, sample_rate)

        # Step 1: Acoustic Fingerprinting via Shazam
        print("[MusicIdentifier] 🔍 Matching acoustic waveform against Shazam database...")
        track_info = None
        try:
            track_info = asyncio.run(_fingerprint_shazam(temp_wav))
        except RuntimeError:
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as pool:
                track_info = pool.submit(lambda: asyncio.run(_fingerprint_shazam(temp_wav))).result()

        # Step 2: Fallback to lyrics extraction if Shazam missed ambient sound
        if not track_info or not track_info.get("title"):
            print("[MusicIdentifier] Acoustic fingerprint signature faint. Analyzing lyrical phonetics...")
            lyrics = _transcribe_lyrics(temp_wav)
            if lyrics and len(lyrics) > 3:
                print(f"[MusicIdentifier] Lyrics captured: '{lyrics}'. Resolving song title...")
                itunes_match = _search_itunes(lyrics)
                if itunes_match:
                    track_info = {
                        "title": itunes_match["title"],
                        "artist": itunes_match["artist"],
                        "source": "lyrics_search"
                    }
                else:
                    track_info = {
                        "title": lyrics,
                        "artist": "",
                        "source": "lyrics_direct"
                    }

        if not track_info or not track_info.get("title"):
            msg = "I listened carefully Boss, but could not detect the song signature. The audio might be too faint or muffled."
            if speak:
                speak(msg)
            return msg

        title = track_info["title"]
        artist = track_info.get("artist", "")
        full_query = f"{title} {artist}".strip()

        log_msg = f"Track Detected: '{title}' {f'by {artist}' if artist else ''}"
        if player:
            player.write_log(f"[Music] ✅ {log_msg}")
        print(f"[MusicIdentifier] {log_msg}")

        reply = f"Recognized track: {title}"
        if artist:
            reply += f" by {artist}"

        if auto_play:
            reply += ". Playing it on YouTube now, Boss."
            if speak:
                speak(f"That's {title}, Boss. Playing it on YouTube now.")
            _play_on_youtube(full_query)
        else:
            if speak:
                speak(f"That's {title}, Boss.")

        return reply

    except Exception as e:
        err = f"Failed to identify track: {e}"
        print(f"[MusicIdentifier] ❌ Error: {e}")
        return err
    finally:
        if temp_wav and os.path.exists(temp_wav):
            try:
                os.remove(temp_wav)
            except Exception:
                pass


TOOL = {
    "name": "identify_song",
    "description": "Listens to the audio/song playing in the room or on the computer, detects what song it is using acoustic fingerprinting (Shazam + lyrics recognition), and automatically opens and plays the exact song on YouTube. ALWAYS call this tool whenever user asks: 'gana sun kar bata', 'gaana suno', 'which song is this', 'konsa gana hai', 'song identify kar', or 'detect song'.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "duration": {
                "type": "INTEGER",
                "description": "How many seconds to listen for the song (default: 8 seconds)."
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
