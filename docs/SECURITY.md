# Security Model (Day 1)

1. **Upload Validation:** Extension allowlist (`.jpg`, `.jpeg`, `.png`, `.pdf`, `.wav`, `.mp3`, `.webm`, `.txt`), magic-byte verification, executable signature blocking (`MZ`, `ELF`, `#!`, Mach-O), MIME consistency check, 25 MB/file and 100 MB/incident caps, 50-page PDF cap, and 500k-char text decompression cap.
2. **Storage Isolation:** Uploaded files are written to `storage/quarantine` under random UUID keys (never user filenames) and promoted to `storage/validated` only after validation and metadata extraction succeed.
3. **Malware Scanning Honesty:** `LocalDevScannerService` sets `scan_status="skipped_local_dev"` when no scanner daemon is attached; it never claims a file is malware-free.
4. **Secret Handling:** `GEMINI_API_KEY` and DB credentials live in environment variables / `.env` (gitignored) and are never exposed in logs or browser bundles.
5. **Gemini Trust Boundary:** Evidence text is wrapped in `<untrusted_evidence>` tags, Gemini cannot set `verified`/`disproved`, and all proposed source spans are deterministically checked by the backend provenance validator.
6. **Known Day 1 Limitations:** Production RBAC/auth and hash-chained `AuditEvent` persistence are scheduled for Day 3.
