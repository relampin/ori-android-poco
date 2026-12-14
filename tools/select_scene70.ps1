param([switch]$Verificar)
$ErrorActionPreference = 'Stop'
$folder = 'D:\SteamLibrary\steamapps\common\Ori and the Will of the Wisps\oriwotw_Data'
$run = Join-Path -Path $PSScriptRoot -ChildPath '..\build\managed\device-runs\foreground-215-7625-'
$assets = Get-Content -LiteralPath ($run + 'OriAssets.log') -Encoding UTF8
$summary = Get-Content -LiteralPath ($run + 'frames.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$audit = Get-Content -LiteralPath (Join-Path -Path $PSScriptRoot -ChildPath '..\build\managed\audit-215-level70.json') -Raw -Encoding UTF8 | ConvertFrom-Json
if (-not ($assets -match 'stat level70$') -or -not ($assets -match 'stat sharedassets65\.assets$') -or $audit.scenes.'70'.missing.'sharedassets65.assets' -ne 11) {throw 'Confirme a cena e as dependencias.'}
# Include the companion data of level70 as a precaution. The other streams had open requests.
$names = @('level70','level70.resS','sharedassets65.assets')
foreach ($id in @(16,17,22,37,52,56,59,66,69,70)) {
    $leaf = "sharedassets$id.assets.resS"
    if ($leaf -notin $summary.opens_not_in_manifest -or -not ($assets -match ('open ' + [regex]::Escape($leaf) + '$'))) {throw $leaf}
    $names += $leaf
}
$files = foreach ($leaf in $names) {
    $file = Get-Item -LiteralPath (Join-Path -Path $folder -ChildPath $leaf)
    if ($file.PSIsContainer -or $file.Length -le 0) { throw "Arquivo ausente: $leaf" }
    $file
}
$explorer = New-Object -ComObject Shell.Application
$namespace = $explorer.NameSpace($folder)
foreach ($file in $files) {
    if ($namespace.ParseName($file.Name).Path -ne $file.FullName) {throw $file.Name}
}
if ($Verificar) {
    $files | Select-Object Name,Length
    "Total em bytes = $(($files | Measure-Object -Property Length -Sum).Sum)"
    return
}
$explorer.Open($folder)
for ($attempt = 0; $attempt -lt 40; $attempt++) {
    Start-Sleep -Milliseconds 250
    foreach ($window in $explorer.Windows()) {
        if ($window.Document.Folder.Self.Path -ne $folder) {continue}
        $flags = 29
        foreach ($file in $files) {
            $window.Document.SelectItem($window.Document.Folder.ParseName($file.Name),$flags)
            $flags = 1
        }
        Start-Sleep -Milliseconds 120
        $selection = $window.Document.SelectedItems()
        $actual = @(for ($i = 0; $i -lt $selection.Count; $i++) {$selection.Item($i).Path})
        if ($actual.Count -eq $files.Count -and !(Compare-Object -ReferenceObject $files.FullName -DifferenceObject $actual)) { $files | Select-Object Name,Length; return }
    }
}
throw 'Nao foi possivel confirmar a selecao dos arquivos no Explorador.'
