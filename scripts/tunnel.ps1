# Lance Vigilis pour un test sur telephone : backend, interface, service IA, puis le tunnel ngrok.
#   .\scripts\tunnel.ps1 -Domain votre-nom.ngrok-free.app
# Pendant que le tunnel est ouvert, l'application est accessible sur Internet : fermez toutes les fenetres apres le test.
param(
    [Parameter(Mandatory = $true)][string]$Domain,
    [switch]$SansIA,
    [switch]$SansTunnel  # essai local : http://127.0.0.1:4173
)
$ErrorActionPreference = 'Stop'
$racine = Split-Path -Parent $PSScriptRoot
$Domain = $Domain -replace '^https?://', '' -replace '/+$', ''
if ($Domain -notmatch '^[a-z0-9.-]+$') { throw "Domaine invalide : $Domain" }
$env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')

foreach ($port in 8000, 4173) {
    if (Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue) {
        throw "Le port $port est deja utilise : fermez l'ancien serveur puis relancez."
    }
}
if (-not $SansTunnel) {
    if (-not (Get-Command ngrok -ErrorAction SilentlyContinue)) { throw 'ngrok est introuvable : rouvrez PowerShell.' }
    ngrok config check | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'ngrok n''a pas encore de jeton : lancez la commande "ngrok config add-authtoken ..." du tableau de bord.' }
}

Write-Host 'Construction de l''interface (mode tunnel)...'
Push-Location "$racine\web"
npm run build -- --mode tunnel
if ($LASTEXITCODE -ne 0) { Pop-Location; throw 'La construction a echoue.' }
Pop-Location

# La variable d'environnement l'emporte sur backend\.env : le fichier n'est pas modifie. Le backend n'ecoute que sur ce PC.
$env:ALLOWED_ORIGINS = "https://$Domain,http://localhost:5173,http://127.0.0.1:4173"
Start-Process powershell -ArgumentList '-NoExit', '-Command', "Set-Location '$racine\backend'; .\venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
Start-Process powershell -ArgumentList '-NoExit', '-Command', "Set-Location '$racine\web'; npx vite preview --mode tunnel --host 127.0.0.1 --port 4173 --strictPort"
if (-not $SansIA) {
    Start-Process powershell -ArgumentList '-NoExit', '-Command', "Set-Location '$racine\ai'; .\venv\Scripts\python.exe -m vigilis_ai.witness"
}

if ($SansTunnel) {
    Write-Host 'Essai local : http://127.0.0.1:4173 (aucun tunnel ouvert).'
    return
}
Write-Host ""
Write-Host "Adresse pour le telephone et le PC : https://$Domain"
Write-Host 'Ctrl+C ferme le tunnel ; fermez ensuite les autres fenetres.'
ngrok http "--url=https://$Domain" 4173
