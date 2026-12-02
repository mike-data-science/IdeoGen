"""Append-only Library visibility; identities and their evidence remain untouched."""
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from ideogen_pipeline.file_locks import acquire_file_lock
import json
import os
from pathlib import Path

VERSION = "library_visibility_v1"


@dataclass(frozen=True)
class LibraryVisibility:
    identity_id: str
    state: str
    created_at: str
    schema_version: str = VERSION

    def __post_init__(self):
        if not self.identity_id or self.state not in {"active", "archived"} or self.schema_version != VERSION:
            raise ValueError("Invalid Library visibility record")


def visibility_states(path: Path) -> dict[str, LibraryVisibility]:
    states = {}
    if path.is_file():
        for line in path.read_text().splitlines():
            if line.strip():
                record = LibraryVisibility(**json.loads(line))
                states[record.identity_id] = record
    return states


def set_visibility(path: Path, identity_id: str, state: str) -> LibraryVisibility:
    record = LibraryVisibility(identity_id, state, datetime.now(timezone.utc).isoformat())
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+", encoding="utf-8") as stream:
        acquire_file_lock(stream)
        previous = visibility_states(path).get(identity_id)
        if previous and previous.state == state:
            return previous
        stream.seek(0, os.SEEK_END)
        stream.write(json.dumps(asdict(record), sort_keys=True) + "\n")
        stream.flush(); os.fsync(stream.fileno())
    return record
