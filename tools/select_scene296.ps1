param([switch]$Verificar)
$ErrorActionPreference = 'Stop'
$folder = 'D:\SteamLibrary\steamapps\common\Ori and the Will of the Wisps\oriwotw_Data'
# Select the two requested scenes, direct preload misses, and their close companions.
$run = Join-Path -Path $PSScriptRoot -ChildPath '..\build\managed\device-runs\foreground-217-17410-'
$assets = Get-Content -LiteralPath ($run + 'OriAssets.log') -Encoding UTF8
$summary = Get-Content -LiteralPath ($run + 'frames.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$audit = Get-Content -LiteralPath (Join-Path -Path $PSScriptRoot -ChildPath '..\build\managed\audit-217-level296.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$needed = @('level296','level288','sharedassets288.assets')
foreach ($id in @(10,101,129,266,276)) {
    $leaf = "sharedassets$id.assets"
    if ($audit.scenes.'296'.missing.$leaf -lt 1) { throw $leaf }
    $needed += $leaf
}
foreach ($leaf in $needed) {
    if ($leaf -notin $audit.stat_metadata -or -not ($assets -match ('stat ' + [regex]::Escape($leaf) + '$'))) {throw $leaf}
}
$streams = @('sharedassets281.assets.resS','sharedassets296.assets.resS')
foreach ($leaf in $streams) {
    if ($leaf -notin $summary.opens_not_in_manifest -or -not ($assets -match ('open ' + [regex]::Escape($leaf) + '$'))) {throw $leaf}
}
if ($audit.scenes.'296'.missing_streams.'sharedassets281.assets.resS' -ne 6) {throw 'Verifique os vinculos da cena 296.'}
# These three companions exist on disk but did not have open events yet.
$names = $needed + $streams + @('level296.resS','level288.resS','sharedassets288.assets.resS')
$files = foreach ($leaf in $names) {
    $file = Get-Item -LiteralPath (Join-Path -Path $folder -ChildPath $leaf)
    if ($file.PSIsContainer -or $file.Length -le 0) { throw "Arquivo ausente: $leaf" }
    $file
}
if ($Verificar) {
    $files | Select-Object Name,Length
    "Total em bytes = $(($files | Measure-Object -Property Length -Sum).Sum)"
    return
}
$explorer = New-Object -ComObject Shell.Application
$namespace = $explorer.NameSpace($folder)
foreach ($file in $files) {
    if ($namespace.ParseName($file.Name).Path -ne $file.FullName) {throw $file.Name}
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
