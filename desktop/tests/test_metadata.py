"""
Unit Tests for Metadata Parser
"""
import unittest
from desktop.src.processing.metadata_parser import MetadataParser

class TestMetadataParser(unittest.TestCase):
    def test_sanitize_title(self):
        raw = "  My Video Title \n With Newlines  "
        clean = MetadataParser.sanitize_title(raw, max_length=100)
        self.assertEqual(clean, "My Video Title   With Newlines")

    def test_instagram_caption_length(self):
        raw_title = "Title"
        raw_desc = "Desc"
        tags = ["vyoma", "blackout", "p2p"]
        caption = MetadataParser.generate_instagram_caption(raw_title, raw_desc, tags)
        self.assertIn("#vyoma", caption)
        self.assertIn("#blackout", caption)
        self.assertLessEqual(len(caption), 2200)

if __name__ == "__main__":
    unittest.main()
