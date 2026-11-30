"""
Song & Music Identifier for Ultron (Hyper-Sonic Precision Engine).
Listens for 5 SECONDS to ambient audio from BOTH:
  1. Internal PC System Sound / Speakers (via WASAPI Loopback)
  2. External Microphone Array (Realtek Audio / Headphones)

Recognizes the track via Shazam Acoustic Fingerprinting + AI Lyrics matching,
and IMMEDIATELY opens YouTube and auto-plays the exact song.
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
    import pyaudiowpatch as pyaudio
    _PYAUDIO_OK = True
except ImportError:
    _PYAUDIO_OK = False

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


def _record_audio_5s(output_wav: str, duration: int = 5):
    """
    Ultra-sensitive dual capture:
    First tries WASAPI Loopback (captures whatever is playing on the computer crystal clear).
    If loopback has silence (user playing from phone/room), captures from the microphone.
    """
    captured = False

    # Attempt 1: Capture from PC Speakers Loopback (if song is playing on YouTube, Spotify, browser, player)
    if _PYAUDIO_OK:
        try:
            p = pyaudio.PyAudio()
            wasapi_info = p.get_host_api_info_by_type(pyaudio.paWASAPI)
            default_speakers = p.get_device_info_by_index(wasapi_info["defaultOutputDevice"])
            loopback_dev = None
            for loopback in p.get_loopback_device_info_generator():
                if default_speakers["name"] in loopback["name"]:
                    loopback_dev = loopback
                    break

            if loopback_dev:
                channels = loopback_dev["maxInputChannels"]
                rate = int(loopback_dev["defaultSampleRate"])
                stream = p.open(
                    format=pyaudio.paInt16,
                    channels=channels,
                    rate=rate,
                    input=True,
                    input_device_index=loopback_dev["index"]
                )
                print(f"[MusicIdentifier] 🔊 Listening to PC Audio Output ({duration}s)...")
                frames = []
                chunk = 1024
                total_chunks = int((rate / chunk) * duration)
                for _ in range(total_chunks):
                    data = stream.read(chunk, exception_on_overflow=False)
                    frames.append(data)
                stream.stop_stream()
                stream.close()
                p.terminate()

                raw_bytes = b"".join(frames)
                arr = np.frombuffer(raw_bytes, dtype=np.int16)
                rms = float(np.sqrt(np.mean(arr.astype(np.float32) ** 2)))
                print(f"[MusicIdentifier] Loopback audio captured RMS: {rms:.1f}")

                # If PC sound is playing, write it directly!
                if rms > 80.0:
                    sf.write(output_wav, arr, rate)
                    captured = True
                    print("[MusicIdentifier] ✅ Using crystal-clear PC audio source.")
        except Exception as e:
            print(f"[MusicIdentifier] Loopback attempt note: {e}")

    # Attempt 2: Capture from High-Gain Microphone (if song is playing on phone/speaker in room)
    if not captured:
        try:
            sample_rate = 44100
            print(f"[MusicIdentifier] 🎙️ Listening through Microphone Sensor ({duration}s, High Gain)...")
            rec = sd.rec(int(duration * sample_rate), samplerate=sample_rate, channels=1, dtype="float32")
            sd.wait()

            # Dynamic software amplification (boost quiet audio so Shazam catches subtle riffs)
            max_val = np.max(np.abs(rec))
            if max_val > 0.0001:
                # Amplify up to 0.85 peak
                boost_factor = min(20.0, 0.85 / max_val)
                rec = rec * boost_factor
                print(f"[MusicIdentifier] Amplified mic audio by {boost_factor:.1f}x (Peak: {np.max(np.abs(rec)):.2f})")

            sf.write(output_wav, rec, sample_rate)
            captured = True
        except Exception as e:
            print(f"[MusicIdentifier] Mic capture failed: {e}")

    return captured


def _play_on_youtube(query: str, video_id: str | None = None) -> bool:
    """Instantly launches YouTube and plays the exact song."""
    try:
        if video_id:
            url = f"https://www.youtube.com/watch?v={video_id}"
            webbrowser.open(url)
            return True

        # Check YTMusic for exact official videoId
        if _YTMUSIC_OK:
            try:
                yt = ytmusicapi.YTMusic()
                res = yt.search(query, filter="songs")
                if res and res[0].get("videoId"):
                    vid = res[0]["videoId"]
                    url = f"https://www.youtube.com/watch?v={vid}"
                    print(f"[MusicIdentifier] Launching exact YouTube song: {url}")
                    webbrowser.open(url)
                    return True
            except Exception as _ye:
                print(f"[MusicIdentifier] YTMusic search note: {_ye}")

        from actions.youtube_video import _search_video_id, _open_url
        vid = _search_video_id(f"{query} song")
        if vid:
            url = f"https://www.youtube.com/watch?v={vid}"
            _open_url(url)
            return True
    except Exception as e:
        print(f"[MusicIdentifier] YouTube helper fallback: {e}")

    # Fallback: Direct YouTube search play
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
        print(f"[MusicIdentifier] Shazam match note: {e}")
    return None


def _transcribe_lyrics(wav_path: str) -> str:
    """Extracts lyrics if Shazam fingerprint misses."""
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
    duration = 5  # Fixed exactly to 5 seconds as requested for ultra-fast recognition
    auto_play = params.get("auto_play", True)

    if not _SHAZAM_OK:
        return "Music recognition libraries missing. Please run: pip install shazamio sounddevice soundfile numpy ytmusicapi pyaudiowpatch"

    if player:
        player.write_log(f"[Music] 🎵 Sonic sensor active: listening to song (5s)...")
    if speak:
        speak("Listening to the music now, Boss. 5 seconds.")

    temp_wav = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
            temp_wav = tf.name

        # Record exactly 5 seconds
        _record_audio_5s(temp_wav, duration=duration)

        # Step 1: Instant Shazam Fingerprinting
        print("[MusicIdentifier] ⚡ Running Shazam acoustic recognition...")
        track_info = None
        try:
            track_info = asyncio.run(_fingerprint_shazam(temp_wav))
        except RuntimeError:
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as pool:
                track_info = pool.submit(lambda: asyncio.run(_fingerprint_shazam(temp_wav))).result()

        # Step 2: Fallback to lyrics extraction
        if not track_info or not track_info.get("title"):
            print("[MusicIdentifier] Checking sung lyrics / vocal signature...")
            lyrics = _transcribe_lyrics(temp_wav)
            if lyrics and len(lyrics) > 3:
                track_info = {
                    "title": lyrics,
                    "artist": "",
                    "source": "lyrics"
                }

        if not track_info or not track_info.get("title"):
            msg = "Could not identify the song clearly, Boss. Please bring the music closer."
            if speak:
                speak(msg)
            return msg

        title = track_info["title"]
        artist = track_info.get("artist", "")
        full_query = f"{title} {artist}".strip()

        log_msg = f"Track Detected: '{title}' {f'by {artist}' if artist else ''}"
        if player:
            player.write_log(f"[Music] 🎯 {log_msg}")
        print(f"[MusicIdentifier] {log_msg}")

        reply = f"Recognized track: {title}"
        if artist:
            reply += f" by {artist}"

        # Step 3: INSTANT AUTOPLAY ON YOUTUBE
        if auto_play:
            reply += ". Launching on YouTube now."
            # Open browser immediately without waiting for TTS
            _play_on_youtube(full_query)
            if speak:
                speak(f"That's {title}, Boss. Playing on YouTube.")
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
    "description": "Listens for exactly 5 seconds to ambient music or computer audio, identifies what song it is with high sensitivity, and instantly opens and plays it on YouTube. Use this whenever the user asks: 'gana sun kar bata', 'gaana suno', 'which song is this', 'konsa gana hai', 'song identify kar', or 'detect song'.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "duration": {
                "type": "INTEGER",
                "description": "Duration in seconds (default: 5)."
            },
            "auto_play": {
                "type": "BOOLEAN",
                "description": "Whether to auto-open on YouTube (default: true)."
            }
        },
        "required": []
    },
    "handler": identify_song,
}
