"""DAM ingestion: content sniffing (never trust the client's type), versioning, and image derivatives."""

import io
import uuid
from pathlib import PurePosixPath

from fastapi import UploadFile
from PIL import Image, ImageOps
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.storage import get_storage
from app.models import Asset, AssetVersion

Image.MAX_IMAGE_PIXELS = 80_000_000  # decompression-bomb guard

# (magic prefix, mime, kind)
SIGNATURES: list[tuple[bytes, str, str]] = [
    (b"\x89PNG\r\n\x1a\n", "image/png", "image"),
    (b"\xff\xd8\xff", "image/jpeg", "image"),
    (b"RIFF", "image/webp", "image"),  # confirmed below (WEBP at offset 8)
    (b"%PDF-", "application/pdf", "pdf"),
    (b"glTF", "model/gltf-binary", "model"),
    (b"BLENDER", "application/x-blender", "blend"),
    (b"PK\x03\x04", "application/zip", "document"),  # docx/xlsx (zip containers)
    (b"\x1aE\xdf\xa3", "video/webm", "video"),
]
EXT_KIND = {
    ".avif": ("image/avif", "image"),
    ".mp4": ("video/mp4", "video"),
    ".mov": ("video/quicktime", "video"),
    ".exr": ("image/x-exr", "texture"),
    ".hdr": ("image/vnd.radiance", "texture"),
    ".ktx2": ("image/ktx2", "texture"),
    ".gltf": ("model/gltf+json", "model"),
    ".docx": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", "document"),
}
IMAGE_WIDTHS = (480, 960, 1600)
CV_MIME = {"application/pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}


def sniff(head: bytes, filename: str) -> tuple[str, str]:
    ext = PurePosixPath(filename.lower()).suffix
    for magic, mime, kind in SIGNATURES:
        if head.startswith(magic):
            if magic == b"RIFF" and head[8:12] != b"WEBP":
                continue
            if mime == "application/zip":
                if ext == ".docx":
                    return EXT_KIND[".docx"]
                raise ApiError(415, "unsupported_file", "Unsupported file type.")
            return mime, kind
    if ext in {".mp4", ".mov"} and head[4:8] == b"ftyp":
        return EXT_KIND[ext]
    if ext == ".avif" and head[4:12] in (b"ftypavif", b"ftypavis"):
        return EXT_KIND[ext]
    if ext in {".exr", ".hdr", ".ktx2", ".gltf"}:
        return EXT_KIND[ext]
    raise ApiError(415, "unsupported_file", "Unsupported file type.")


def _safe_name(filename: str) -> str:
    stem = PurePosixPath(filename.replace("\\", "/")).name
    cleaned = "".join(c if c.isalnum() or c in "._-" else "-" for c in stem)[:120]
    return cleaned or "file"


def _image_variants(asset_id: uuid.UUID, version: int, data: bytes, visibility: str) -> tuple[dict, dict]:
    store = get_storage()
    variants: dict[str, str] = {}
    try:
        with Image.open(io.BytesIO(data)) as im:
            im = ImageOps.exif_transpose(im)  # also drops orientation; EXIF is not copied (privacy)
            width, height = im.size
            for w in IMAGE_WIDTHS:
                if w >= width:
                    continue
                copy = im.copy()
                copy.thumbnail((w, 10_000))
                buf = io.BytesIO()
                copy.convert("RGBA" if copy.mode in ("RGBA", "LA", "P") else "RGB").save(
                    buf, "WEBP", quality=82
                )
                buf.seek(0)
                key = f"{visibility}/assets/{asset_id}/v{version}/w{w}.webp"
                store.put(key, buf)
                variants[f"w{w}.webp"] = key
    except (OSError, Image.DecompressionBombError) as exc:
        raise ApiError(422, "invalid_image", "The image could not be processed.") from exc
    return variants, {"width": width, "height": height}


async def ingest(
    db: Session,
    upload: UploadFile,
    *,
    asset: Asset | None = None,
    title: str | None = None,
    visibility: str = "private",
    folder_id=None,
    tags=None,
    actor_id=None,
    max_bytes: int | None = None,
    allowed_mime: set[str] | None = None,
) -> Asset:
    limit = max_bytes or get_settings().max_upload_bytes
    data = await upload.read(limit + 1)
    if len(data) > limit:
        raise ApiError(413, "payload_too_large", "The file is too large.")
    if not data:
        raise ApiError(422, "validation_error", "The file is empty.")
    mime, kind = sniff(data[:64], upload.filename or "")
    if allowed_mime and mime not in allowed_mime:
        raise ApiError(415, "unsupported_file", "Unsupported file type.")
    if asset is None:
        asset = Asset(
            title=(title or _safe_name(upload.filename or "file"))[:200],
            kind=kind,
            mime_type=mime,
            visibility=visibility,
            folder_id=folder_id,
            tags=tags or [],
            uploaded_by=actor_id,
            current_version=0,
            meta={},
        )
        db.add(asset)
        db.flush()
    elif asset.kind != kind:
        raise ApiError(409, "kind_mismatch", "A new version must be the same kind of file.")
    version = asset.current_version + 1
    name = _safe_name(upload.filename or "file")
    key = f"{asset.visibility}/assets/{asset.id}/v{version}/{name}"
    size, sha = get_storage().put(key, io.BytesIO(data))
    variants: dict = {}
    if kind == "image" and mime != "image/avif":
        variants, dims = _image_variants(asset.id, version, data, asset.visibility)
        asset.meta = {**asset.meta, **dims}
    db.add(
        AssetVersion(
            asset_id=asset.id,
            version=version,
            storage_key=key,
            filename=name,
            size_bytes=size,
            sha256=sha,
            variants=variants,
            created_by=actor_id,
        )
    )
    asset.current_version = version
    asset.mime_type = mime
    if version > 1 and asset.status == "approved":
        asset.status = "in_review"  # a changed file needs re-approval
    db.flush()
    return asset
