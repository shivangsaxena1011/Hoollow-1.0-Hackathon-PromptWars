Write-Output "=== PROTOCOL ZERO Day 1 Verification Suite ==="
docker compose exec -T backend alembic current
docker compose exec -T backend pytest tests/unit -v
docker compose exec -T backend mypy app
docker compose exec -T backend ruff check app tests
Write-Output "=== Live Health Checks ==="
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/health" | ConvertTo-Json -Compress
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/health/database" | ConvertTo-Json -Compress
