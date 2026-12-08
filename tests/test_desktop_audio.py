from array import array
import ctypes as ct
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
import wave

from desktop_audio import Recorder, wav_duration, WHDR_DONE


class AudioDriver:
    def __init__(self, amplitude=1500):
        self.amplitude = amplitude
        self.pending = []
        self.prepared = []
        self.closed = False
        self.attempts = []

    def waveInGetNumDevs(self):
        return 1

    def waveInOpen(self, handle, device, fmt, *_):
        self.attempts.append((device, fmt._obj.rate))
        if fmt._obj.rate == 16000:
            return 32
        handle._obj.value = 123
        return 0

    def waveInPrepareHeader(self, handle, header, size):
        self.prepared.append(header._obj)
        return 0

    def waveInAddBuffer(self, handle, header, size):
        header = header._obj
        header.flags &= ~WHDR_DONE
        header.recorded = 0
        self.pending.append(header)
        return 0

    def waveInStart(self, handle):
        return 0

    def finish(self, count):
        for _ in range(count):
            header = self.pending.pop(0)
            raw = array("h", [self.amplitude]) * (header.capacity // 2)
            ct.memmove(header.data, raw.tobytes(), header.capacity)
            header.recorded = header.capacity
            header.flags |= WHDR_DONE

    def waveInReset(self, handle):
        self.finish(len(self.pending))
        return 0

    def waveInUnprepareHeader(self, handle, header, size):
        self.prepared.remove(header._obj)
        return 0

    def waveInClose(self, handle):
        self.closed = True
        return 0


class RecorderTests(TestCase):
    def test_capture_requeues_buffers_and_saves_ordered_pcm(self):
        driver = AudioDriver()
        with TemporaryDirectory() as directory:
            path = Path(directory) / "voice.wav"
            with patch("desktop_audio.winmm", return_value=driver), patch("desktop_audio.os", SimpleNamespace(name="nt")):
                recorder = Recorder()
                recorder.start(device=2)
                driver.finish(4)
                self.assertGreater(recorder.poll(), 0)
                recorder.stop(path)
            self.assertEqual(driver.attempts, [(2, 16000), (2, 48000)])
            self.assertTrue(driver.closed)
            self.assertFalse(recorder.active)
            self.assertFalse(driver.prepared)
            self.assertAlmostEqual(wav_duration(path.read_bytes()), 1.5)
            with wave.open(str(path), "rb") as source:
                self.assertEqual((source.getframerate(), source.getnchannels(), source.getsampwidth()), (48000, 1, 2))
                self.assertEqual(array("h", source.readframes(1))[0], 1500)

    def test_silent_audio_does_not_get_staged(self):
        driver = AudioDriver(amplitude=0)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "voice.wav"
            with patch("desktop_audio.winmm", return_value=driver), patch("desktop_audio.os", SimpleNamespace(name="nt")):
                recorder = Recorder()
                recorder.start()
                with self.assertRaisesRegex(ValueError, "captured silence"):
                    recorder.stop(path)
            self.assertFalse(path.exists())
            self.assertTrue(driver.closed)

    def test_wav_validation_rejects_truncated_input(self):
        with self.assertRaisesRegex(ValueError, "PCM WAV"):
            wav_duration(b"RIFF0000WAVE")
