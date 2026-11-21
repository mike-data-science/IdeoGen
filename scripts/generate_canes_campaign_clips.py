import subprocess
import os
from pathlib import Path
from PIL import Image, ImageFont
import numpy as np

OUTPUT_DIR = Path('/data/IDEOGEN/artifacts/canes_campaign')
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
SELECTS_DIR = Path('/data/IDEOGEN/media/campaigns/raising-canes/selects')
FONTS_DIR = Path('/data/IDEOGEN/pipeline/ideogen_pipeline/captions/fonts')

# Verify required assets exist
assert Path('/data/IDEOGEN/media/campaigns/raising-canes/upload.mp4').exists()
assert Path('/data/IDEOGEN/media/campaigns/raising-canes/instagram_reel.mp4').exists()
assert SELECTS_DIR.exists()

print("Assets verified for Raising Cane's Campaign Generation.")
