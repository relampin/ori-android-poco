param([string]$Adb = "adb", [string]$Serial)
$ErrorActionPreference = 'Stop'
$binary = Join-Path $PSScriptRoot '..\build\arm64-probe'
if (!(Test-Path -LiteralPath $binary -PathType Leaf)) { throw 'Compile o teste ARM64 primeiro.' }
$devices = & $Adb devices
if ($LASTEXITCODE) { throw 'Falha ao listar os dispositivos.' }
$ready = @($devices | ForEach-Object { if ($_ -match '^(\S+)\s+device\s*$') { $Matches[1] } })
if (!$Serial -and $ready.Count -eq 1) { $Serial = $ready[0] }
if (!$Serial -or $Serial -notin $ready) { throw 'Conecte e autorize o Poco no ADB. Se houver mais de um aparelho, informe -Serial.' }
function Invoke-PhoneCommand {
    & $Adb -s $Serial @args
    if ($LASTEXITCODE) { throw "O comando ADB falhou com código $LASTEXITCODE." }
}
$model = (Invoke-PhoneCommand shell getprop ro.product.model).Trim()
$brand = (Invoke-PhoneCommand shell getprop ro.product.brand).Trim()
$abi = (Invoke-PhoneCommand shell getprop ro.product.cpu.abilist).Trim()
if ($brand -ne 'POCO' -or $abi -notmatch 'arm64-v8a') { throw "Aparelho inesperado: $brand $model $abi" }
Write-Output "$brand $model $abi"
$target = '/data/local/tmp/arm64-probe-' + [guid]::NewGuid().ToString('N')
try {
    Invoke-PhoneCommand push $binary $target
    Invoke-PhoneCommand shell chmod 700 $target
    Invoke-PhoneCommand shell $target
} finally {
    Invoke-PhoneCommand shell rm -f $target
}
