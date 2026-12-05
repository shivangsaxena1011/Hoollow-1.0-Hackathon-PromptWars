from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class ScanResult:
    status: str  # "clean" | "infected" | "skipped_local_dev" | "scan_error"
    detail: str


class ScannerService(Protocol):
    def scan_file(self, file_path: Path) -> ScanResult: ...


class LocalDevScannerService:
    """Fallback scanner when ClamAV daemon is not configured in local development.

    Explicitly records `skipped_local_dev` and never claims a file is malware-free.
    """

    def scan_file(self, file_path: Path) -> ScanResult:
        if not file_path.exists():
            return ScanResult(status="scan_error", detail="Target file missing during scan")
        return ScanResult(
            status="skipped_local_dev",
            detail="Malware scanner not configured in local development environment",
        )
