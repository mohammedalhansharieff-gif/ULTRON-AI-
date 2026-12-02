"""Lightweight Windows WASAPI loopback monitor to detect PC speaker / YouTube playback."""

from __future__ import annotations

import threading
import time

import numpy as np


class LoopbackGuard:
    """Monitors default speaker output via WASAPI loopback so STT ignores YouTube/media bleed."""

    def __init__(self, rms_threshold: float = 8.0, hold_seconds: float = 2.0) -> None:
        self._rms_threshold = float(rms_threshold)
        self._hold_seconds = float(hold_seconds)
        self._lock = threading.Lock()
        self._rms: float = 0.0
        self._active_until: float = 0.0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True, name="wasapi-loopback-guard")
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def is_playing(self) -> tuple[bool, float]:
        now = time.monotonic()
        with self._lock:
            playing = (self._rms > self._rms_threshold) or (now < self._active_until)
            return playing, self._rms

    def _run(self) -> None:
        try:
            import pyaudiowpatch as pyaudio
        except ImportError:
            return

        p = None
        stream = None
        try:
            p = pyaudio.PyAudio()
            wasapi_info = p.get_host_api_info_by_type(pyaudio.paWASAPI)
            default_spk = p.get_device_info_by_index(wasapi_info["defaultOutputDevice"])
            loopback_dev = None
            for dev in p.get_loopback_device_info_generator():
                if default_spk["name"] in dev["name"]:
                    loopback_dev = dev
                    break
            if not loopback_dev:
                return

            channels = max(1, int(loopback_dev.get("maxInputChannels", 2)))
            rate = int(loopback_dev.get("defaultSampleRate", 48000))
            chunk = 1024
            stream = p.open(
                format=pyaudio.paInt16,
                channels=channels,
                rate=rate,
                input=True,
                input_device_index=loopback_dev["index"],
            )
            while not self._stop.is_set():
                try:
                    data = stream.read(chunk, exception_on_overflow=False)
                except Exception:
                    time.sleep(0.05)
                    continue
                arr = np.frombuffer(data, dtype=np.int16)
                rms = float(np.sqrt(np.mean(arr.astype(np.float32) ** 2))) if arr.size else 0.0
                now = time.monotonic()
                with self._lock:
                    self._rms = 0.6 * self._rms + 0.4 * rms
                    if rms > self._rms_threshold:
                        self._active_until = now + self._hold_seconds
        except Exception as e:
            print(f"[LoopbackGuard] Monitor note: {e}")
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
