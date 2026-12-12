"""
PROJECT BLACKOUT - Unit Tests for Temporary File Server & ngrok Tunnel Wrapper
"""
import unittest
import tempfile
from pathlib import Path
from desktop.src.publishing.instagram_uploader import TemporaryFileServer
from desktop.src.utils.ngrok_tunnel import NgrokTunnel

class TestInstagramTunnel(unittest.TestCase):
    def test_temporary_file_server_and_tunnel(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            sample_file = tmp_path / "sample.mp4"
            with open(sample_file, "w") as f:
                f.write("DUMMY_VIDEO_DATA")

            # Test TemporaryFileServer
            server = TemporaryFileServer(sample_file)
            server.start()
            self.assertGreater(server.port, 0)

            # Test NgrokTunnel wrapper start/fallback
            tunnel = NgrokTunnel(server.port)
            url = tunnel.start(timeout=2)
            self.assertTrue(url.startswith("http"))
            self.assertTrue(tunnel.get_file_url("sample.mp4").endswith("/sample.mp4"))

            tunnel.stop()
            server.stop()
            self.assertIsNone(tunnel.public_url)

if __name__ == "__main__":
    unittest.main()
