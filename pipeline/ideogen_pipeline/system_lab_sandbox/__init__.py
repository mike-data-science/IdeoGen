"""Isolated, opt-in experiments over recorded artifacts; no production stage imports."""
import hashlib
from pathlib import Path

# A service with old code in memory must not claim newly edited source bytes produced a run.
LOADED_SOURCE_HASHES={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(__file__).parent.glob('*.py')}
