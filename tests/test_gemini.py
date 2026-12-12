import base64
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from gemini_input import configured_key, recognize_with_gemini


class GeminiAdapter(unittest.TestCase):
    sample = b"\x89PNG\r\n\x1a\nexample"
    key = "test-key-for-mocked-requests"

    def test_local_authorization_key_and_precedence(self):
        local_key = "AQ." + "local-test-key-with-enough-characters"
        with TemporaryDirectory() as directory:
            path = Path(directory) / ".gemini-key"
            path.write_text(local_key + "\n", encoding="utf-8")
            with patch("gemini_input.LOCAL_KEY_PATH", path), patch.dict("os.environ", clear=True):
                self.assertEqual(configured_key(None), local_key)
                with patch.dict("os.environ", {"GEMINI_API_KEY": self.key}):
                    self.assertEqual(configured_key(None), self.key)
                    self.assertEqual(configured_key(local_key), local_key)

    def test_portable_copy_reuses_configured_installation_key(self):
        with TemporaryDirectory() as directory:
            private_key = Path(directory) / "configured.key"
            private_key.write_text(self.key, encoding="utf-8")
            extracted_key = Path(directory) / "absent.key"
            with patch("gemini_input.LOCAL_KEY_PATH", extracted_key), \
                 patch("gemini_input.CONFIGURED_KEY_PATH", private_key), \
                 patch.dict("os.environ", {"GEMINI_API_KEY": "invalid"}, clear=True):
                self.assertEqual(configured_key(None), self.key)

    def test_missing_local_key_message(self):
        with TemporaryDirectory() as directory:
            absent = Path(directory) / "absent.key"
            with patch("gemini_input.LOCAL_KEY_PATH", absent), \
                 patch("gemini_input.CONFIGURED_KEY_PATH", absent), patch.dict("os.environ", clear=True):
                with self.assertRaisesRegex(ValueError, "No saved Gemini key was found"):
                    configured_key(None)

    @patch("gemini_input.build_opener")
    def test_requires_consent(self, opener):
        with self.assertRaisesRegex(ValueError,"Confirm"):
            recognize_with_gemini("image",self.sample,self.key,False)
        opener.assert_not_called()

    @patch("gemini_input.build_opener")
    def test_uses_google_and_filters_extracted_fields(self, opener):
        extraction = {"source":"Simpson 1/3\nf(x) = x*x","method":"simpson",
                      "params":{"a":0,"b":2,"n":4,"irrelevant":"ignore"}}
        envelope = {"candidates":[{"content":{"parts":[{"text":json.dumps(extraction)}]}}]}
        client = opener.return_value
        client.open.return_value = StringIO(json.dumps(envelope))
        result = recognize_with_gemini("image",self.sample,self.key,True)
        self.assertEqual(result["method"],"simpson")
        self.assertEqual(result["params"],{"f":"x*x","a":"0","b":"2","n":"4"})
        request = client.open.call_args.args[0]
        self.assertTrue(request.full_url.startswith("https://generativelanguage.googleapis.com/"))
        self.assertNotIn(self.key,request.full_url)
        self.assertEqual(json.loads(request.data)["contents"][0]["parts"][1]["inlineData"]["mimeType"],"image/png")

    @patch("gemini_input.build_opener")
    def test_rate_limit(self, opener):
        opener.return_value.open.side_effect = HTTPError("https://example.test",429,"quota",{},None)
        with self.assertRaisesRegex(ValueError,"quota"):
            recognize_with_gemini("image",self.sample,self.key,True)

    @patch("gemini_input.build_opener")
    def test_voice_transcript(self, opener):
        voice = b"RIFFxxxxWAVEaudiodata"
        transcript = "Use bisection for x cubed minus two between one and two, tolerance 0.001."
        answer = {"status": "completed", "steps": [{"type": "model_output", "content": [
            {"type": "text", "text": transcript},
        ]}]}
        transport = opener.return_value
        transport.open.return_value = StringIO(json.dumps(answer))
        extracted = recognize_with_gemini("voice",voice,self.key,True)
        self.assertEqual(extracted["source"], transcript)
        self.assertEqual(extracted["params"]["f"],"x^3 - 2")
        request = transport.open.call_args.args[0]
        self.assertTrue(request.full_url.endswith("/interactions"))
        payload = json.loads(request.data)
        self.assertFalse(payload["store"])
        audio, = payload["input"]
        self.assertEqual(audio["mime_type"], "audio/wav")
        self.assertEqual(base64.b64decode(audio["data"]), voice)
