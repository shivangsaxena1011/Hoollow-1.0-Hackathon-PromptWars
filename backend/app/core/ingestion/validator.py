import hashlib
from dataclasses import dataclass
from pathlib import PurePosixPath

ALLOWED_EXTENSION_MIMES: dict[str, set[str]] = {
    ".jpg": {"image/jpeg"},
    ".jpeg": {"image/jpeg"},
    ".png": {"image/png"},
    ".pdf": {"application/pdf"},
    ".wav": {"audio/wav", "audio/x-wav", "audio/wave"},
    ".mp3": {"audio/mpeg", "audio/mp3"},
    ".webm": {"audio/webm", "video/webm"},
    ".txt": {"text/plain"},
}

EXECUTABLE_SIGNATURES: tuple[bytes, ...] = (
    b"MZ",          # Windows PE/EXE
    b"\x7fELF",     # Linux ELF
    b"#!",          # Shell/script shebang
    b"\xca\xfe\xba\xbe",  # Mach-O / Java class
)


class UploadValidationError(ValueError):
    """Raised when an uploaded file fails security or format validation."""


@dataclass(frozen=True)
class ValidatedUploadInfo:
    sanitized_filename: str
    extension: str
    declared_mime_type: str
    detected_mime_type: str
    sha256: str
    byte_size: int


def sanitize_filename(raw_filename: str) -> str:
    if not raw_filename or "\x00" in raw_filename:
        raise UploadValidationError("Invalid filename")
    # Normalize slashes and take only the final component
    normalized = raw_filename.replace("\\", "/")
    if ".." in normalized.split("/"):
        raise UploadValidationError("Path traversal sequence detected in filename")
    name = PurePosixPath(normalized).name.strip()
    if not name or name in {".", ".."}:
        raise UploadValidationError("Filename cannot be empty")
    return name[:255]


def detect_mime_from_magic(data: bytes, extension: str) -> str:
    if len(data) == 0:
        raise UploadValidationError("Empty file is not permitted")

    for sig in EXECUTABLE_SIGNATURES:
        if data.startswith(sig):
            raise UploadValidationError("Executable or script content is forbidden")

    # Image signatures
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    # PDF signature
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    # WAV (RIFF....WAVE)
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "audio/wav"
    # MP3 (ID3 tag or MPEG frame sync)
    if data.startswith(b"ID3") or (len(data) >= 2 and data[0] == 0xFF and (data[1] & 0xE0) == 0xE0):
        return "audio/mpeg"
    # WebM (EBML header)
    if data.startswith(b"\x1a\x45\xdf\xa3"):
        return "audio/webm" if extension == ".webm" else "video/webm"

    # Plain text: only allowed if extension is .txt and decodes cleanly as UTF-8 without NUL bytes
    if extension == ".txt":
        if b"\x00" in data:
            raise UploadValidationError("Binary NUL bytes detected in text file")
        try:
            decoded = data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise UploadValidationError("Text file must be valid UTF-8") from exc
        lowered = decoded.lstrip().lower()
        if lowered.startswith(("<!doctype html", "<html", "<script")):
            raise UploadValidationError("HTML/script payloads are not permitted as plain text")
        return "text/plain"

    raise UploadValidationError("Unrecognized or unsupported file signature (magic bytes)")


def validate_upload_bytes(
    *,
    raw_filename: str,
    declared_mime_type: str,
    data: bytes,
    max_file_size_bytes: int,
    current_incident_bytes: int = 0,
    max_incident_size_bytes: int = 100 * 1024 * 1024,
) -> ValidatedUploadInfo:
    sanitized_name = sanitize_filename(raw_filename)
    ext = PurePosixPath(sanitized_name).suffix.lower()
    if ext not in ALLOWED_EXTENSION_MIMES:
        raise UploadValidationError(f"Unsupported file extension: '{ext or 'none'}'")

    byte_size = len(data)
    if byte_size == 0:
        raise UploadValidationError("Empty file is not permitted")
    if byte_size > max_file_size_bytes:
        raise UploadValidationError(
            f"File size {byte_size} bytes exceeds limit of {max_file_size_bytes} bytes"
        )
    if current_incident_bytes + byte_size > max_incident_size_bytes:
        raise UploadValidationError("Incident total storage limit exceeded")

    detected_mime = detect_mime_from_magic(data, ext)
    allowed_for_ext = ALLOWED_EXTENSION_MIMES[ext]
    if detected_mime not in allowed_for_ext:
        raise UploadValidationError(
            f"Detected MIME '{detected_mime}' does not match extension '{ext}'"
        )

    declared_clean = declared_mime_type.split(";")[0].strip().lower()
    if declared_clean and declared_clean != "application/octet-stream":
        if declared_clean not in allowed_for_ext:
            raise UploadValidationError(
                f"Declared MIME '{declared_clean}' mismatches detected '{detected_mime}'"
            )

    sha256_hex = hashlib.sha256(data).hexdigest()
    return ValidatedUploadInfo(
        sanitized_filename=sanitized_name,
        extension=ext,
        declared_mime_type=declared_clean or detected_mime,
        detected_mime_type=detected_mime,
        sha256=sha256_hex,
        byte_size=byte_size,
    )
