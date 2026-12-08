"""Capture PCM audio from a Windows input device and save a standard WAV file."""
from array import array
import base64
from collections import deque
import ctypes as ct
import io
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import wave

WAVE_MAPPER = 0xffffffff
WHDR_DONE = 1
RATES = (16000, 48000, 44100)
MAX_SECONDS = 30


class WaveFormat(ct.Structure):
    _pack_ = 1
    _fields_ = [
        ("format_tag", ct.c_uint16), ("channels", ct.c_uint16), ("rate", ct.c_uint32),
        ("byte_rate", ct.c_uint32), ("block_align", ct.c_uint16),
        ("bits_per_sample", ct.c_uint16), ("extra_size", ct.c_uint16),
    ]


class WaveHeader(ct.Structure):
    _fields_ = [
        ("data", ct.c_void_p), ("capacity", ct.c_uint32), ("recorded", ct.c_uint32),
        ("user", ct.c_size_t), ("flags", ct.c_uint32), ("loops", ct.c_uint32),
        ("next", ct.c_void_p), ("reserved", ct.c_size_t),
    ]


class InputCaps(ct.Structure):
    _fields_ = [
        ("manufacturer", ct.c_uint16), ("product", ct.c_uint16), ("version", ct.c_uint32),
        ("name", ct.c_wchar * 32), ("formats", ct.c_uint32),
        ("channels", ct.c_uint16), ("reserved", ct.c_uint16),
    ]


def winmm():
    api = ct.WinDLL("winmm")
    api.waveInOpen.argtypes = [
        ct.POINTER(ct.c_void_p), ct.c_uint, ct.POINTER(WaveFormat), ct.c_size_t, ct.c_size_t, ct.c_uint,
    ]
    api.waveInGetDevCapsW.argtypes = [ct.c_size_t, ct.POINTER(InputCaps), ct.c_uint]
    api.waveInGetErrorTextW.argtypes = [ct.c_uint, ct.c_wchar_p, ct.c_uint]
    for name in ("waveInPrepareHeader", "waveInAddBuffer", "waveInUnprepareHeader"):
        getattr(api, name).argtypes = [ct.c_void_p, ct.POINTER(WaveHeader), ct.c_uint]
    for name in ("waveInStart", "waveInReset", "waveInClose"):
        getattr(api, name).argtypes = [ct.c_void_p]
    return api


def input_devices():
    if os.name != "nt":
        return {}
    api = winmm()
    devices = {}
    for index in range(api.waveInGetNumDevs()):
        info = InputCaps()
        if api.waveInGetDevCapsW(index, ct.byref(info), ct.sizeof(info)) == 0:
            devices[f"{index + 1}. {info.name}"] = index
    return devices


def wav_duration(data):
    try:
        with wave.open(io.BytesIO(data), "rb") as source:
            frames, rate = source.getnframes(), source.getframerate()
            if frames <= 0 or rate <= 0 or not source.readframes(1):
                raise ValueError("The WAV file contains no audio.")
            return frames / rate
    except (EOFError, wave.Error) as exc:
        raise ValueError("Use an uncompressed PCM WAV recording.") from exc


def synthesize_practice_audio(text):
    """Render a bundled practice transcript with an installed Windows voice."""
    if os.name != "nt":
        return None
    script = """
$ErrorActionPreference = 'Stop'
$request = [Console]::In.ReadToEnd() | ConvertFrom-Json
Add-Type -AssemblyName System.Speech
$voice = [System.Speech.Synthesis.SpeechSynthesizer]::new()
try {
    $english = $voice.GetInstalledVoices() | Where-Object {
        $_.Enabled -and $_.VoiceInfo.Culture.TwoLetterISOLanguageName -eq 'en'
    } | Select-Object -First 1
    if ($english) { $voice.SelectVoice($english.VoiceInfo.Name) }
    $voice.Rate = -2
    $voice.SetOutputToWaveFile($request.path)
    $voice.Speak($request.text)
    $voice.SetOutputToNull()
} finally { $voice.Dispose() }
"""
    encoded = base64.b64encode(script.encode("utf-16le")).decode("ascii")
    try:
        with TemporaryDirectory(prefix="mathtoolbox-sample-") as directory:
            path = Path(directory) / "sample.wav"
            request = json.dumps({"path": str(path), "text": text})
            subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
                           input=request, text=True, capture_output=True, check=True, timeout=8,
                           creationflags=subprocess.CREATE_NO_WINDOW)
            data = path.read_bytes()
            wav_duration(data)
            return data
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


class Recorder:
    def __init__(self):
        self.handle = ct.c_void_p()
        self.api = None
        self.rate = 16000
        self.level = 0
        self.peak = 0
        self.samples = bytearray()
        self.buffers = []
        self.queue = deque()

    @property
    def active(self):
        return bool(self.handle.value)

    def require_success(self, code, action):
        if code:
            text = ct.create_unicode_buffer(256)
            self.api.waveInGetErrorTextW(code, text, len(text))
            reason = text.value or f"Windows audio error {code}"
            raise ValueError(f"{action}. {reason}")

    def start(self, device=WAVE_MAPPER):
        if os.name != "nt":
            raise ValueError("Microphone capture is available on Windows. You can upload a WAV recording.")
        if self.active:
            return
        self.api = winmm()
        if self.api.waveInGetNumDevs() == 0:
            raise ValueError("Windows reports no microphone. Check your Sound input settings or upload a WAV file.")
        self.samples.clear()
        self.level = self.peak = 0
        code = 0
        for rate in RATES:
            fmt = WaveFormat(1, 1, rate, rate * 2, 2, 16, 0)
            code = self.api.waveInOpen(ct.byref(self.handle), device, ct.byref(fmt), 0, 0, 0)
            if code == 0:
                self.rate = rate
                break
            # Only retry a format error. Device or permission errors apply to every rate.
            if code != 32:
                break
        self.require_success(code, "Could not open the microphone")
        try:
            for _ in range(8):
                data = ct.create_string_buffer(self.rate // 4)
                header = WaveHeader(ct.addressof(data), len(data))
                self.require_success(self.api.waveInPrepareHeader(self.handle, ct.byref(header), ct.sizeof(header)),
                                     "Could not prepare the recording buffer")
                chunk = (header, data)
                self.buffers.append(chunk)
                self.enqueue(chunk)
            self.require_success(self.api.waveInStart(self.handle), "Could not start the microphone")
        except ValueError:
            self.close()
            raise

    def enqueue(self, chunk):
        header, _ = chunk
        self.require_success(self.api.waveInAddBuffer(self.handle, ct.byref(header), ct.sizeof(header)),
                             "Could not queue the recording buffer")
        self.queue.append(chunk)

    def collect(self, reuse):
        for _ in range(len(self.queue)):
            if not self.queue[0][0].flags & WHDR_DONE:
                break
            chunk = self.queue.popleft()
            header, data = chunk
            count = min(header.recorded, header.capacity) & ~1
            if count:
                raw = data.raw[:count]
                self.samples.extend(raw[: max(0, MAX_SECONDS * self.rate * 2 - len(self.samples))])
                values = array("h", raw)
                self.level = max(max(values), -min(values))
                self.peak = max(self.peak, self.level)
            if reuse:
                self.enqueue(chunk)

    def poll(self):
        if self.active:
            self.collect(reuse=True)
        return min(1.0, self.level / 12000)

    def stop(self, path):
        if not self.active:
            raise ValueError("Start a recording before trying to stop it.")
        try:
            self.require_success(self.api.waveInReset(self.handle), "Could not stop the microphone")
            self.collect(reuse=False)
        finally:
            self.close(reset=False)
        if len(self.samples) < self.rate * 2:
            raise ValueError("The recording is too short. Speak for at least one second before stopping.")
        if self.peak < 8:
            raise ValueError("The selected microphone captured silence. Select another input and watch the level meter.")
        with wave.open(str(path), "wb") as writer:
            writer.setnchannels(1)
            writer.setsampwidth(2)
            writer.setframerate(self.rate)
            writer.writeframes(self.samples)

    def close(self, *, reset=True):
        if not self.active:
            return
        if reset:
            self.api.waveInReset(self.handle)
        for header, _ in self.buffers:
            self.api.waveInUnprepareHeader(self.handle, ct.byref(header), ct.sizeof(header))
        self.api.waveInClose(self.handle)
        self.handle = ct.c_void_p()
        self.queue.clear()
        self.buffers.clear()
