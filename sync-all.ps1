# sync-all.ps1 - Utility to fetch and pull all CariKostKita sub-repositories

$ErrorActionPreference = "Continue"

Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "  CariKostKita Multi-Repo Synchronizer   " -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan

$repos = @(
    @{ Name = "Root Backend (CariKostKita_FastAPI_Docs)"; Path = "." },
    @{ Name = "Admin Dashboard (Admin-Gue)"; Path = "Admin-Gue" },
    @{ Name = "Mobile App (CariKostKita mobile app)"; Path = "CariKostKita mobile app" },
    @{ Name = "Landing Page (Landing Page)"; Path = "Landing Page" }
)

$rootDir = Get-Location

foreach ($repo in $repos) {
    Write-Host "`n>>> Checking $($repo.Name)..." -ForegroundColor Yellow
    Set-Location (Join-Path $rootDir $repo.Path)
    
    if (Test-Path ".git") {
        git fetch --all --prune
        $status = git status -uno
        Write-Host $status
        $branch = (git rev-parse --abbrev-ref HEAD).Trim()
        Write-Host "Pulling latest changes on branch '$branch'..." -ForegroundColor Gray
        git pull origin $branch
    } else {
        Write-Host "Warning: No .git directory found in $($repo.Path)" -ForegroundColor Red
    }
}

Set-Location $rootDir
Write-Host "`n==========================================" -ForegroundColor Green
Write-Host "  All repositories are synchronized!     " -ForegroundColor Green
Write-Host "==========================================" -ForegroundColor Green
