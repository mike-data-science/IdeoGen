"""Local visual-test adapter: existing frame GET only, without backend startup/workers."""
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import math
from pathlib import Path
import re
import sys
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / 'pipeline')]
from backend.dataset_api import frame
from fastapi import HTTPException


@lru_cache(maxsize=96)
def preview(digest, at_s):
    return frame(digest, at_s).body


class FrameHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        match = re.fullmatch(r'/api/dataset/media/([a-f0-9]{64})/frame', parsed.path)
        if not match:
            self.send_error(404)
            return
        try:
            at_s = float(parse_qs(parsed.query).get('at_s', ['0'])[0])
            if not math.isfinite(at_s) or not 0 <= at_s <= 86400:
                raise ValueError('invalid timestamp')
            body = preview(match[1], at_s)
        except (ValueError, HTTPException):
            self.send_error(404, 'No available frame')
            return
        self.send_response(200)
        self.send_header('Content-Type', 'image/jpeg')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'private, max-age=3600')
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


if __name__ == '__main__':
    print('Frame-only test adapter on 127.0.0.1:4191; no workers', flush=True)
    ThreadingHTTPServer(('127.0.0.1', 4191), FrameHandler).serve_forever()
