# scripts/dev.ps1
param(
  [switch]$Reset,
  [switch]$Test
)

$ErrorActionPreference = "Stop"

# Go to project root (one level above /scripts)
Set-Location -Path (Split-Path -Parent $PSScriptRoot)

if ($Test) {
  python manage.py test -v 2
  exit 0
}

if ($Reset) {
  python manage.py migrate
  python manage.py seed_roles --reset
  python manage.py seed_demo --reset
}

python manage.py runserver
