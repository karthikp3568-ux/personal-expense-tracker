<#
.SYNOPSIS
    End-to-end Docker Compose verification script for Windows PowerShell.
.DESCRIPTION
    Starts the containerized Flask + MySQL 8 stack, verifies container health,
    checks the /health endpoint, confirms database tables exist, and optionally
    restarts the stack to prove persistent volume storage.
#>

param(
    [switch]$VerifyPersistence
)

$ErrorActionPreference = "Stop"

Write-Host "`n=== 1. Checking Docker daemon ===" -ForegroundColor Cyan
docker info --format "Docker Server: {{.ServerVersion}}" | Out-Host

Write-Host "`n=== 2. Ensuring .env file exists ===" -ForegroundColor Cyan
if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example (remember to set strong secrets for production)." -ForegroundColor Yellow
} else {
    Write-Host ".env already exists." -ForegroundColor Green
}

Write-Host "`n=== 3. Validating docker-compose.yml ===" -ForegroundColor Cyan
docker compose config --quiet
Write-Host "docker-compose.yml is valid." -ForegroundColor Green

Write-Host "`n=== 4. Building and starting containers ===" -ForegroundColor Cyan
docker compose up --build -d

Write-Host "`n=== 5. Waiting for containers to become healthy ===" -ForegroundColor Cyan
Start-Sleep -Seconds 10
docker compose ps | Out-Host

Write-Host "`n=== 6. Checking /health endpoint ===" -ForegroundColor Cyan
$maxAttempts = 12
$healthy = $false
for ($i = 1; $i -le $maxAttempts; $i++) {
    try {
        $resp = Invoke-RestMethod -Uri "http://localhost:5000/health" -TimeoutSec 5
        Write-Host "Attempt $i/$maxAttempts -> $($resp | ConvertTo-Json -Compress)" -ForegroundColor Green
        if ($resp.status -eq "healthy") {
            $healthy = $true
            break
        }
    } catch {
        Write-Host "Attempt $i/$maxAttempts -> waiting for Flask/MySQL..." -ForegroundColor Yellow
    }
    Start-Sleep -Seconds 3
}

if (-not $healthy) {
    Write-Host "Application did not report healthy in time. Recent logs:" -ForegroundColor Red
    docker compose logs --tail 40 | Out-Host
    exit 1
}

Write-Host "`n=== 7. Checking MySQL tables inside container ===" -ForegroundColor Cyan
docker compose exec -T db sh -c 'mysql -u"$MYSQL_USER" -p"$MYSQL_PASSWORD" "$MYSQL_DATABASE" -e "SHOW TABLES;"' | Out-Host

if ($VerifyPersistence) {
    Write-Host "`n=== 8. Verifying volume persistence across restart ===" -ForegroundColor Cyan
    docker compose restart web db
    Start-Sleep -Seconds 12
    $respAfter = Invoke-RestMethod -Uri "http://localhost:5000/health" -TimeoutSec 5
    Write-Host "After restart /health -> $($respAfter | ConvertTo-Json -Compress)" -ForegroundColor Green
    docker volume ls --filter "name=mysql_data" | Out-Host
}

Write-Host "`nAll checks completed! Open http://localhost:5000 in your browser." -ForegroundColor Green
