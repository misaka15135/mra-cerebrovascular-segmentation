$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Push-Location $projectRoot
try {
    & uv venv --python 3.10 --allow-existing .venv
    if ($LASTEXITCODE -ne 0) { throw 'Python environment creation failed' }
    & uv pip install --python .venv\Scripts\python.exe torch==2.3.1 --index-url https://download.pytorch.org/whl/cu121
    if ($LASTEXITCODE -ne 0) { throw 'CUDA PyTorch installation failed' }
    $requirementsPath = 'environment\requirements.in'
    if (Test-Path -LiteralPath 'environment\requirements-lock.txt') {
        $requirementsPath = 'environment\requirements-lock.txt'
    }
    & uv pip install --python .venv\Scripts\python.exe -r $requirementsPath
    if ($LASTEXITCODE -ne 0) { throw 'Project dependency installation failed' }
    & .venv\Scripts\python.exe tools\environment_check.py
    if ($LASTEXITCODE -ne 0) { throw 'Environment verification failed' }
} finally { Pop-Location }
