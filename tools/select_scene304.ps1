param([switch]$Verificar,[switch]$Cena305,[switch]$Texturas1)
$ErrorActionPreference = 'Stop'
$folder = 'D:\SteamLibrary\steamapps\common\Ori and the Will of the Wisps\oriwotw_Data'
if ($Texturas1) {
    $report = Get-Content -LiteralPath (Join-Path -Path $PSScriptRoot -ChildPath '..\build\managed\next-preloads-0168.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $names = @('sharedassets1.assets.resS')
    $streams = $report.texture_streams
} elseif ($Cena305) {
    $report = Get-Content -LiteralPath (Join-Path -Path $PSScriptRoot -ChildPath '..\build\managed\next-preloads.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $scene = $report.scenes.'305'
    $names = @('sharedassets1.assets','sharedassets41.assets.resS')
    $requests = Get-Content -LiteralPath (Join-Path -Path $PSScriptRoot -ChildPath '..\build\managed\apk-0.16.5-requests.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    foreach ($entry in @('sharedassets68.assets.resS','sharedassets302.assets.resS')) {
        if ($entry -in $requests) { $names += $entry }
    }
    if (!$scene.missing.'sharedassets1.assets' -or !$scene.missing_streams.'sharedassets41.assets.resS') {
        throw 'O relatorio da cena 305 mudou. Confira a lista antes de selecionar.'
    }
} else {
    $report = Get-Content -LiteralPath (Join-Path -Path $PSScriptRoot -ChildPath '..\build\managed\preloads-0165.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $streams = $report.scenes.'304'.texture_streams
    $names = @(2,5,8,19,35,51) | ForEach-Object { "sharedassets$_.assets.resS" }
}
$files = foreach ($leaf in $names) {
    $file = Get-Item -LiteralPath (Join-Path -Path $folder -ChildPath $leaf)
    if ($file.PSIsContainer -or $file.Length -le 0 -or (!$Cena305 -and ($null -eq $streams.$leaf -or $file.Length -lt $streams.$leaf.required_extent))) {
        throw "Arquivo ausente ou menor que o esperado: $leaf"
    }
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
        if ($actual.Count -eq $files.Count -and !(Compare-Object -ReferenceObject $files.FullName -DifferenceObject $actual)) {return}
    }
}
throw 'Nao foi possivel confirmar a selecao dos arquivos no Explorador.'
