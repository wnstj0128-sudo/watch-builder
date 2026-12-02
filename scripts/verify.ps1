$ErrorActionPreference = 'Stop'
$rootPath = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
Set-Location -LiteralPath (Join-Path $rootPath 'backend')
& '.\.venv\Scripts\python.exe' -m pytest -q
Set-Location -LiteralPath (Join-Path $rootPath 'mobile')
flutter analyze
flutter test

