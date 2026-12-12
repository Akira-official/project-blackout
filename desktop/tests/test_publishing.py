"""
PROJECT BLACKOUT - Tests for guided publishing credential logic (mocked network).

Live uploads need real Google/Meta accounts, so these validate the *logic*:
client-secret validation, Instagram token validation, short->long-lived token
exchange, account-info parsing, connection status, and disconnect.
"""
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

from desktop.src.publishing.youtube_uploader import youtube_uploader
from desktop.src.publishing.instagram_uploader import instagram_uploader


class FakeResp:
    def __init__(self, status, payload):
        self.status_code = status
        self._payload = payload

    def json(self):
        return self._payload


class TestYouTubeClientSecret(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self._orig = youtube_uploader.client_secret_file
        youtube_uploader.client_secret_file = self.tmp / "youtube_client_secret.json"

    def tearDown(self):
        youtube_uploader.client_secret_file = self._orig
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_valid_client_secret_saved(self):
        src = self.tmp / "download.json"
        src.write_text(json.dumps({"installed": {"client_id": "abc.apps.googleusercontent.com",
                                                  "client_secret": "xyz"}}), encoding="utf-8")
        ok, msg = youtube_uploader.save_client_secret(src)
        self.assertTrue(ok, msg)
        self.assertTrue(youtube_uploader.has_client_secret())

    def test_invalid_client_secret_rejected(self):
        src = self.tmp / "bad.json"
        src.write_text(json.dumps({"not": "a client secret"}), encoding="utf-8")
        ok, msg = youtube_uploader.save_client_secret(src)
        self.assertFalse(ok)
        self.assertFalse(youtube_uploader.has_client_secret())

    def test_not_connected_without_token(self):
        # No saved token => never reports connected (and never opens a browser).
        self.assertFalse(youtube_uploader.is_connected())


class TestInstagramCredentials(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self._orig = instagram_uploader.keys_file
        instagram_uploader.keys_file = self.tmp / "instagram_keys.json"

    def tearDown(self):
        instagram_uploader.keys_file = self._orig
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _mock_requests(self, account_ok=True):
        def fake_get(url, params=None, timeout=None):
            if "oauth/access_token" in url:
                return FakeResp(200, {"access_token": "LONG_LIVED_TOKEN",
                                      "token_type": "bearer", "expires_in": 5184000})
            # account info / validate endpoint
            if account_ok:
                return FakeResp(200, {"username": "myhandle", "name": "Me", "followers_count": 42})
            return FakeResp(400, {"error": {"message": "Invalid OAuth access token"}})
        m = MagicMock()
        m.get.side_effect = fake_get
        return m

    def test_long_lived_exchange(self):
        with patch("desktop.src.publishing.instagram_uploader.requests", self._mock_requests()):
            ok, token = instagram_uploader.exchange_for_long_lived_token("appid", "secret", "SHORT")
            self.assertTrue(ok)
            self.assertEqual(token, "LONG_LIVED_TOKEN")

    def test_save_credentials_success_with_long_lived(self):
        with patch("desktop.src.publishing.instagram_uploader.requests", self._mock_requests(account_ok=True)):
            ok, msg, data = instagram_uploader.save_credentials(
                "SHORT_TOKEN", "17841400000000000", app_id="appid", app_secret="secret")
        self.assertTrue(ok, msg)
        self.assertIn("myhandle", msg)
        # Stored token should be the upgraded long-lived one.
        saved = json.loads(instagram_uploader.keys_file.read_text(encoding="utf-8"))
        self.assertEqual(saved["access_token"], "LONG_LIVED_TOKEN")
        self.assertEqual(saved["username"], "myhandle")
        self.assertTrue(instagram_uploader.is_connected())

    def test_save_credentials_validation_failure(self):
        with patch("desktop.src.publishing.instagram_uploader.requests", self._mock_requests(account_ok=False)):
            ok, msg, data = instagram_uploader.save_credentials("BAD", "123")  # no app creds
        self.assertFalse(ok)
        self.assertIsNone(data)
        self.assertFalse(instagram_uploader.is_connected())

    def test_account_info_parsing(self):
        with patch("desktop.src.publishing.instagram_uploader.requests", self._mock_requests()):
            info = instagram_uploader.get_account_info("T", "123")
        self.assertEqual(info["username"], "myhandle")
        self.assertEqual(info["followers"], 42)

    def test_disconnect_clears(self):
        with patch("desktop.src.publishing.instagram_uploader.requests", self._mock_requests()):
            instagram_uploader.save_credentials("SHORT", "123", app_id="a", app_secret="s")
        self.assertTrue(instagram_uploader.is_connected())
        instagram_uploader.disconnect()
        self.assertFalse(instagram_uploader.is_connected())


if __name__ == "__main__":
    unittest.main()
