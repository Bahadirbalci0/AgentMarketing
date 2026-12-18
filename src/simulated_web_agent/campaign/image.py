"""An image the panel reacts to (ad, packaging, logo, poster).

Only the formats every supported model reads are accepted, recognised by
their first bytes rather than by the file name.
"""

from __future__ import annotations

import base64
import re
from typing import Optional

MAX_BYTES = 5 * 1024 * 1024

# Uploads are stored as <uuid hex>.<ext>; anything else is refused.
UPLOAD_ID = re.compile(r"[0-9a-f]{32}\.(png|jpg|webp|gif)")

EXTENSIONS = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/webp": "webp",
    "image/gif": "gif",
}


def sniff(data: bytes) -> Optional[str]:
    """The image's media type from its magic bytes, or None if not supported."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def data_uri(data: bytes) -> str:
    media_type = sniff(data)
    if media_type is None:
        raise ValueError("unsupported image: use PNG, JPEG, WebP or GIF")
    return f"data:{media_type};base64,{base64.b64encode(data).decode('ascii')}"
