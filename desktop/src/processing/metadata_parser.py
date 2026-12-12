"""
PROJECT BLACKOUT - Metadata Sanitizer & Platform Metadata Generator
"""
import re
from typing import List, Dict, Any

class MetadataParser:
    @staticmethod
    def sanitize_title(title: str, max_length: int = 100) -> str:
        if not title or not title.strip():
            title = "BLACKOUT Video Upload"
        clean = re.sub(r'[\r\n\t]', ' ', title.strip())
        return clean[:max_length]

    @staticmethod
    def sanitize_description(description: str, max_length: int = 4500) -> str:
        if not description:
            description = ""
        return description.strip()[:max_length]

    @staticmethod
    def generate_instagram_caption(title: str, description: str, tags: List[str]) -> str:
        caption = f"{title}\n\n{description}".strip()
        if tags:
            hashtags = " ".join([f"#{re.sub(r'[^a-zA-Z0-9_]', '', t)}" for t in tags if t.strip()])
            caption += f"\n\n{hashtags}"
        # Enforce Instagram 2200 char limit
        return caption[:2200]

    @staticmethod
    def parse_metadata_bundle(raw_metadata: Dict[str, Any]) -> Dict[str, Any]:
        raw_title = raw_metadata.get("title", "")
        raw_desc = raw_metadata.get("description", "")
        tags = raw_metadata.get("tags", [])

        yt_title = MetadataParser.sanitize_title(raw_title, max_length=100)
        yt_desc = MetadataParser.sanitize_description(raw_desc, max_length=4500)
        ig_caption = MetadataParser.generate_instagram_caption(raw_title, raw_desc, tags)

        return {
            "youtube_title": yt_title,
            "youtube_description": yt_desc,
            "youtube_tags": tags,
            "instagram_caption": ig_caption,
            "platform_targets": raw_metadata.get("platform_targets", ["youtube", "instagram"])
        }

metadata_parser = MetadataParser()
