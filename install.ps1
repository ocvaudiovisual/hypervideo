# Instala as skills edicao-completa e capcut-editavel no Claude Code (Windows)
# e, com a sua autorização, o que elas precisam (ffmpeg, Node, HyperFrames, som, transcrição).
# Uso (PowerShell, de dentro da pasta clonada):  powershell -ExecutionPolicy Bypass -File .\install.ps1
$ErrorActionPreference = "Stop"
$Src = Split-Path -Parent $MyInvocation.MyCommand.Path
$Dst = if ($env:CLAUDE_SKILLS_DIR) { $env:CLAUDE_SKILLS_DIR } else { Join-Path $env:USERPROFILE ".claude\skills" }
New-Item -ItemType Directory -Force -Path $Dst | Out-Null
foreach ($s in @("edicao-completa", "capcut-editavel")) {
  $from = Join-Path $Src "skills\$s"; $to = Join-Path $Dst $s
  if ((Resolve-Path $from).Path -ne $to) {
    robocopy $from $to /MIR /XD .venv __pycache__ /XF .index.json /NFL /NDL /NJH /NJS /NP | Out-Null
    Write-Host "skill copiada: $to"
  }
}
$PyArgs = @()
if (Get-Command py -ErrorAction SilentlyContinue) { $PyExe = "py"; $PyArgs = @("-3") }
elseif (Get-Command python -ErrorAction SilentlyContinue) { $PyExe = "python" }
else { Write-Error "Instale o Python 3.12 primeiro (python.org ou: winget install -e --id Python.Python.3.12)"; exit 1 }
$Prep = Join-Path $Dst "edicao-completa\scripts\preparar.py"
Write-Host ""
& $PyExe @PyArgs $Prep --projeto $env:USERPROFILE
if ($LASTEXITCODE -eq 0) { exit 0 }
Write-Host ""
$ok = Read-Host "Instalar o que falta agora? [s/N]"
if ($ok -match '^[sSyY]') { & $PyExe @PyArgs $Prep --projeto $env:USERPROFILE --instalar }
else { Write-Host 'Ok. Depois peca ao Claude: "prepare a edicao de video".' }
