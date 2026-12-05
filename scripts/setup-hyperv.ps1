[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateRange(1, 6)][int]$NodeNumber,
    [Parameter(Mandatory)][string]$NetworkAdapterName,
    [Parameter(Mandatory)][string]$AnsiblePublicKeyFile
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$SwitchName = "CIMSI-External"

if (-not (Get-Command vagrant -ErrorAction SilentlyContinue)) {
    throw "Vagrant no está instalado o no está disponible en PATH."
}
if (-not (Get-Command Get-VMSwitch -ErrorAction SilentlyContinue)) {
    throw "Hyper-V no está instalado o no está disponible."
}

$Switch = Get-VMSwitch -Name $SwitchName -ErrorAction SilentlyContinue
if (-not $Switch) {
    Get-NetAdapter -Name $NetworkAdapterName -ErrorAction Stop | Out-Null
    New-VMSwitch -Name $SwitchName -NetAdapterName $NetworkAdapterName -AllowManagementOS $true | Out-Null
}
elseif ($Switch.SwitchType -ne "External") {
    throw "$SwitchName existe, pero no es un switch externo."
}

$VmSourceDirectory = Join-Path $ProjectRoot "vm\hyperv"
$VmDirectory = Join-Path $ProjectRoot ".vm\hyperv-$NodeNumber"
New-Item -ItemType Directory -Force -Path $VmDirectory | Out-Null
Copy-Item -LiteralPath (Join-Path $VmSourceDirectory "Vagrantfile") -Destination $VmDirectory -Force
Copy-Item -LiteralPath (Resolve-Path $AnsiblePublicKeyFile) -Destination (Join-Path $VmDirectory ".ansible-controller.pub") -Force
Set-Content -LiteralPath (Join-Path $VmDirectory ".node-number") -Value $NodeNumber
Push-Location $VmDirectory
$ErrorActionPreference = "Continue"
vagrant up --provider hyperv --provision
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
