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


def _record_audio_6s(output_wav: str, duration: int = 6):
    """
    Ultra-sensitive 6-second dual capture:
    Quickly probes WASAPI Loopback (0.35s) to check if PC speakers are playing;
    if yes, records 6s crystal-clear loopback audio; otherwise records 6s via mic.
    """
    captured = False

    # Attempt 1: Quick-probe PC Speakers Loopback
    if _PYAUDIO_OK:
        p = None
        stream = None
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
                channels = max(1, int(loopback_dev["maxInputChannels"]))
                rate = int(loopback_dev["defaultSampleRate"])
                stream = p.open(
                    format=pyaudio.paInt16,
                    channels=channels,
                    rate=rate,
                    input=True,
                    input_device_index=loopback_dev["index"],
                )
                chunk = 1024
                probe_chunks = max(4, int((rate / chunk) * 0.35))
                frames = [stream.read(chunk, exception_on_overflow=False) for _ in range(probe_chunks)]
                probe_arr = np.frombuffer(b"".join(frames), dtype=np.int16)
                probe_rms = float(np.sqrt(np.mean(probe_arr.astype(np.float32) ** 2))) if probe_arr.size else 0.0

                if probe_rms > 25.0:
                    print(f"[MusicIdentifier] 🔊 Listening to PC Audio Output ({duration}s)...")
                    rem_chunks = max(1, int((rate / chunk) * max(1.0, duration - 0.35)))
                    for _ in range(rem_chunks):
                        frames.append(stream.read(chunk, exception_on_overflow=False))
                    raw_bytes = b"".join(frames)
                    arr = np.frombuffer(raw_bytes, dtype=np.int16)
                    if channels > 1 and arr.size >= channels:
                        arr = arr.reshape(-1, channels).mean(axis=1).astype(np.int16)
                    sf.write(output_wav, arr, rate, subtype="PCM_16")
                    captured = True
                    print("[MusicIdentifier] ✅ Using crystal-clear PC audio source.")
        except Exception as e:
            print(f"[MusicIdentifier] Loopback attempt note: {e}")
        finally:
            if stream is not None:
                try:
                    stream.stop_stream()
                    stream.close()
                except Exception:
                    pass
            if p is not None:
                try:
                    p.terminate()
                except Exception:
                    pass

    # Attempt 2: Capture from High-Gain Microphone (phone / speaker in room)
    if not captured:
        try:
            sample_rate = 44100
            print(f"[MusicIdentifier] 🎙️ Listening through Microphone Sensor ({duration}s, High Gain)...")
            rec = sd.rec(int(duration * sample_rate), samplerate=sample_rate, channels=1, dtype="float32")
            sd.wait()

            max_val = float(np.max(np.abs(rec)))
            if max_val > 0.0001:
                boost_factor = min(20.0, 0.85 / max_val)
                rec = np.clip(rec * boost_factor, -1.0, 1.0)
                print(f"[MusicIdentifier] Amplified mic audio by {boost_factor:.1f}x")

            sf.write(output_wav, rec, sample_rate, subtype="PCM_16")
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

        from actions.youtube_video import _scrape_first_video_url, _open_url
        video_url = _scrape_first_video_url(f"{query} official audio")
        if not video_url:
            video_url = _scrape_first_video_url(query)
        if video_url:
            print(f"[MusicIdentifier] Opening YouTube video: {video_url}")
            _open_url(video_url)
            return True
    except Exception as e:
        print(f"[MusicIdentifier] YouTube helper fallback: {e}")

    # Fallback: yt-dlp direct lookup before falling back to search page
    try:
        import yt_dlp
        with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "extract_flat": True}) as ydl:
            info = ydl.extract_info(f"ytsearch1:{query}", download=False)
            entries = (info or {}).get("entries") or []
            if entries and entries[0].get("id"):
                url = f"https://www.youtube.com/watch?v={entries[0]['id']}"
                webbrowser.open(url)
                return True
    except Exception as _ye:
        print(f"[MusicIdentifier] yt-dlp search note: {_ye}")

    # Last resort: Direct YouTube search results
    search_url = f"https://www.youtube.com/results?search_query={quote_plus(query)}"
    webbrowser.open(search_url)
    return True


async def _fingerprint_shazam(wav_path: str) -> dict | None:
    shazam = Shazam()
    try:
        out = await shazam.recognize(wav_path)
        track = (out or {}).get("track")
        if track:
            return {
                "title": track.get("title", ""),
                "artist": track.get("subtitle", ""),
                "source": "shazam",
            }
    except Exception as e:
        print(f"[MusicIdentifier] Shazam match note: {e}")
    finally:
        try:
            await shazam.close()
        except Exception:
            pass
    return None


def _run_shazam_sync(wav_path: str) -> dict | None:
    try:
        return asyncio.run(_fingerprint_shazam(wav_path))
    except RuntimeError:
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(lambda: asyncio.run(_fingerprint_shazam(wav_path))).result()


def _is_command_echo(text: str) -> bool:
    low = (text or "").lower().strip()
    if not low or len(low.split()) < 2:
        return True
    cmd_markers = (
        "ultron", "jarvis", "shazam", "activate", "song play", "music play",
        "gana sun", "gaana sun", "find song", "find music", "identify",
    )
    return any(m in low for m in cmd_markers)


def _identify_progressive(duration: int = 6, player=None) -> tuple[dict | None, str | None]:
    """
    Thread-safe progressive dual-source Shazam:
    1) Probes PC WASAPI Loopback (0.35s) if PyAudioWPatch is available.
    2) If PC audio is active, captures progressive slices (2.5s -> 4.5s -> 6.0s) from Loopback.
    3) Otherwise closes PyAudio first (no PortAudio cross-thread race) and captures progressive slices from Mic.
    Returns IMMEDIATELY as soon as Shazam matches a track.
    """
    slices = [2.5, 2.0, max(1.0, float(duration) - 4.5)]
    if duration <= 3:
        slices = [float(duration)]

    temp_files: list[str] = []
    last_best_wav: str | None = None

    # Step 1: Quick WASAPI loopback probe & progressive capture (single-threaded PortAudio)
    if _PYAUDIO_OK:
        p = None
        lb_stream = None
        try:
            p = pyaudio.PyAudio()
            wasapi_info = p.get_host_api_info_by_type(pyaudio.paWASAPI)
            default_speakers = p.get_device_info_by_index(wasapi_info["defaultOutputDevice"])
            lb_dev = None
            for loopback in p.get_loopback_device_info_generator():
                if default_speakers["name"] in loopback["name"]:
                    lb_dev = loopback
                    break

            if lb_dev is not None:
                lb_channels = max(1, int(lb_dev["maxInputChannels"]))
                lb_rate = int(lb_dev["defaultSampleRate"])
                lb_stream = p.open(
                    format=pyaudio.paInt16,
                    channels=lb_channels,
                    rate=lb_rate,
                    input=True,
                    input_device_index=lb_dev["index"],
                )
                chunk = 1024
                probe_chunks = max(4, int((lb_rate / chunk) * 0.35))
                lb_frames = [lb_stream.read(chunk, exception_on_overflow=False) for _ in range(probe_chunks)]
                probe_arr = np.frombuffer(b"".join(lb_frames), dtype=np.int16)
                probe_rms = float(np.sqrt(np.mean(probe_arr.astype(np.float32) ** 2))) if probe_arr.size else 0.0

                if probe_rms > 25.0:
                    print(f"[MusicIdentifier] 🔊 PC Audio active (RMS {probe_rms:.1f}), running progressive Shazam...")
                    elapsed = 0.35
                    for idx, sec in enumerate(slices):
                        if sec <= 0.2:
                            continue
                        read_sec = max(0.5, sec - (0.35 if idx == 0 else 0.0))
                        elapsed += read_sec
                        n_chunks = max(1, int((lb_rate / chunk) * read_sec))
                        for _ in range(n_chunks):
                            lb_frames.append(lb_stream.read(chunk, exception_on_overflow=False))

                        arr_lb = np.frombuffer(b"".join(lb_frames), dtype=np.int16)
                        if lb_channels > 1 and arr_lb.size >= lb_channels:
                            arr_lb = arr_lb.reshape(-1, lb_channels).mean(axis=1).astype(np.int16)
                        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
                            lb_wav = tf.name
                        sf.write(lb_wav, arr_lb, lb_rate, subtype="PCM_16")
                        temp_files.append(lb_wav)
                        last_best_wav = lb_wav

                        print(f"[MusicIdentifier] ⚡ Running Shazam (loopback, {elapsed:.1f}s)...")
                        track_info = _run_shazam_sync(lb_wav)
                        if track_info and track_info.get("title"):
                            print(f"[MusicIdentifier] ✅ Instant match via loopback at {elapsed:.1f}s!")
                            return track_info, None
                    return None, last_best_wav
        except Exception as e:
            print(f"[MusicIdentifier] Loopback note: {e}")
        finally:
            if lb_stream is not None:
                try:
                    lb_stream.stop_stream()
                    lb_stream.close()
                except Exception:
                    pass
            if p is not None:
                try:
                    p.terminate()
                except Exception:
                    pass
            for fpath in temp_files:
                if fpath != last_best_wav and os.path.exists(fpath):
                    try:
                        os.remove(fpath)
                    except Exception:
                        pass

    # Step 2: Progressive Microphone capture (PC audio silent -> room/phone music)
    mic_chunks: list[np.ndarray] = []
    mic_temps: list[str] = []
    try:
        elapsed = 0.0
        for idx, sec in enumerate(slices):
            if sec <= 0.2:
                continue
            elapsed += sec
            print(f"[MusicIdentifier] 🎙️ Capturing mic slice {idx + 1} ({sec:.1f}s, total {elapsed:.1f}s)...")
            rec = sd.rec(int(sec * 44100), samplerate=44100, channels=1, dtype="float32")
            sd.wait()
            mic_chunks.append(rec.reshape(-1))

            full_mic = np.concatenate(mic_chunks)
            max_val = float(np.max(np.abs(full_mic))) if full_mic.size else 0.0
            scaled = full_mic
            if max_val > 0.0001:
                boost = min(20.0, 0.85 / max_val)
                scaled = np.clip(full_mic * boost, -1.0, 1.0)
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
                mic_wav = tf.name
            sf.write(mic_wav, scaled, 44100, subtype="PCM_16")
            mic_temps.append(mic_wav)
            last_best_wav = mic_wav

            print(f"[MusicIdentifier] ⚡ Running Shazam (mic, {elapsed:.1f}s)...")
            track_info = _run_shazam_sync(mic_wav)
            if track_info and track_info.get("title"):
                print(f"[MusicIdentifier] ✅ Instant match via mic at {elapsed:.1f}s!")
                return track_info, None
        return None, last_best_wav
    except Exception as e:
        print(f"[MusicIdentifier] Mic capture note: {e}")
        return None, last_best_wav
    finally:
        for fpath in mic_temps:
            if fpath != last_best_wav and os.path.exists(fpath):
                try:
                    os.remove(fpath)
                except Exception:
                    pass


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
    try:
        duration = max(3, min(8, int(params.get("duration", 6))))
    except Exception:
        duration = 6
    auto_play = bool(params.get("auto_play", True))

    if not _SHAZAM_OK:
        return "Music recognition libraries missing. Please run: pip install shazamio sounddevice soundfile numpy ytmusicapi pyaudiowpatch"

    if player:
        player.write_log(f"[Music] 🎵 Shazam sensor active: listening ({duration}s)...")
    # Do not block recording with slow TTS before capturing audio!
    try:
        from actions.audio_matrix import play_sound_async
        play_sound_async("sonar")
    except Exception:
        pass

    temp_wav = None
    try:
        # Progressive dual-source Shazam: exits IMMEDIATELY as soon as song matches (as fast as 2.5s)
        track_info, temp_wav = _identify_progressive(duration=duration, player=player)

        # Fallback to lyrics extraction only if Shazam missed all passes and text isn't a voice command echo
        if (not track_info or not track_info.get("title")) and temp_wav:
            print("[MusicIdentifier] Checking sung lyrics / vocal signature...")
            lyrics = _transcribe_lyrics(temp_wav)
            if lyrics and len(lyrics) > 3 and not _is_command_echo(lyrics):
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
                by_artist = f" by {artist}" if artist else ""
                speak(f"That's {title}{by_artist}, Boss. Playing on YouTube.")
        else:
            if speak:
                by_artist = f" by {artist}" if artist else ""
                speak(f"That's {title}{by_artist}, Boss.")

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
    "description": "Listens for 6 seconds to ambient music or computer audio via Shazam, identifies the exact song name and artist, and immediately plays it on YouTube.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "duration": {
                "type": "INTEGER",
                "description": "Duration in seconds (default: 6)."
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
