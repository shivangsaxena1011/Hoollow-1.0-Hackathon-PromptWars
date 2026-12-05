import uuid
from pathlib import Path


class LocalEvidenceStorage:
    """Filesystem-backed storage separating quarantine and validated zones."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.quarantine_dir = self.root / "quarantine"
        self.validated_dir = self.root / "validated"
        self.quarantine_dir.mkdir(parents=True, exist_ok=True)
        self.validated_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def generate_storage_key(extension: str) -> str:
        clean_ext = extension.lower().lstrip(".")
        return f"{uuid.uuid4().hex}.{clean_ext}"

    def _safe_resolve(self, base: Path, storage_key: str) -> Path:
        if "/" in storage_key or "\\" in storage_key or ".." in storage_key:
            raise ValueError("Invalid storage key")
        target = (base / storage_key).resolve()
        if target.parent != base.resolve():
            raise ValueError("Path traversal attempt detected")
        return target

    def write_quarantine(self, storage_key: str, data: bytes) -> Path:
        target = self._safe_resolve(self.quarantine_dir, storage_key)
        target.write_bytes(data)
        return target

    def promote_to_validated(self, storage_key: str) -> Path:
        src = self._safe_resolve(self.quarantine_dir, storage_key)
        dst = self._safe_resolve(self.validated_dir, storage_key)
        if not src.exists():
            raise FileNotFoundError(f"Quarantine file not found for key={storage_key}")
        src.replace(dst)
        return dst

    def delete_quarantine(self, storage_key: str) -> None:
        target = self._safe_resolve(self.quarantine_dir, storage_key)
        if target.exists():
            target.unlink()

    def get_validated_path(self, storage_key: str) -> Path:
        target = self._safe_resolve(self.validated_dir, storage_key)
        if not target.exists():
            raise FileNotFoundError(f"Validated file not found for key={storage_key}")
        return target
