[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateRange(1, 6)][int]$NodeNumber,
    [Parameter(Mandatory)][string]$Bridge,
    [Parameter(Mandatory)][string]$AnsiblePublicKeyFile,
    [ValidateRange(1, 16)][int]$CpuCount
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)

if (-not (Get-Command vagrant -ErrorAction SilentlyContinue)) {
    throw "Vagrant no está instalado o no está disponible en PATH."
}

$VmDirectory = Join-Path $ProjectRoot "vm\virtualbox"
Copy-Item -LiteralPath (Resolve-Path $AnsiblePublicKeyFile) -Destination (Join-Path $VmDirectory ".ansible-controller.pub") -Force
Set-Content -LiteralPath (Join-Path $VmDirectory ".node-number") -Value $NodeNumber
Set-Content -LiteralPath (Join-Path $VmDirectory ".bridge") -Value $Bridge
if ($PSBoundParameters.ContainsKey("CpuCount")) {
    Set-Content -LiteralPath (Join-Path $VmDirectory ".cpu-count") -Value $CpuCount
}
else {
    Remove-Item -LiteralPath (Join-Path $VmDirectory ".cpu-count") -ErrorAction SilentlyContinue
}
Push-Location $VmDirectory
$ErrorActionPreference = "Continue"
vagrant up --provider virtualbox --provision
$ExitCode = $LASTEXITCODE
if ($ExitCode -eq 0) {
    vagrant reload
    $ExitCode = $LASTEXITCODE
}
$ErrorActionPreference = "Stop"
Pop-Location
if ($ExitCode -ne 0) { throw "Vagrant ha fallado con el código $ExitCode." }

$NodeIp = "192.168.1.$(159 + $NodeNumber)"
Write-Host "VM preparada en $NodeIp. Entra con: ssh vagrant@$NodeIp"
