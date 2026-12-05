Write-Output "=== PROTOCOL ZERO Environment Check ==="
Write-Output "PWD: $((Get-Location).Path)"
node -v
npm -v
python --version
uv --version
docker --version
git --version
if ($env:GEMINI_API_KEY) { Write-Output "GEMINI_API_KEY: SET" } else { Write-Output "GEMINI_API_KEY: NOT_SET" }
docker compose config -q
if ($LASTEXITCODE -eq 0) { Write-Output "Docker Compose Config: OK" } else { Write-Output "Docker Compose Config: FAILED" }
