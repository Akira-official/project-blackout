"""
PROJECT BLACKOUT - Database Models & Schema Definitions
"""
from dataclasses import dataclass
from typing import Optional, List
import json

@dataclass
class Job:
    id: str
    torrent_hash: str
    title: str
    description: str
    tags: List[str]
    raw_file_path: str
    processed_file_path: Optional[str]
    thumbnail_path: Optional[str]
    status: str
    platform_targets: List[str]
    youtube_status: str
    youtube_url: Optional[str]
    instagram_status: str
    instagram_url: Optional[str]
    created_at: str
    updated_at: str
    error_message: Optional[str] = None

    def tags_json(self) -> str:
        return json.dumps(self.tags)

    def targets_json(self) -> str:
        return json.dumps(self.platform_targets)

@dataclass
class PairedDevice:
    device_id: str
    device_name: str
    secret_hash: str
    ip_address: str
    paired_at: str
