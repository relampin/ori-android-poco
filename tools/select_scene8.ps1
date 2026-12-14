param([switch]$Verificar)
$ErrorActionPreference = 'Stop'
$folder = 'D:\SteamLibrary\steamapps\common\Ori and the Will of the Wisps\oriwotw_Data'
$names = @('level8','level8.resS','sharedassets6.assets.resS','sharedassets7.assets.resS')
$assets = Get-Content -LiteralPath (Join-Path -Path $PSScriptRoot -ChildPath '..\build\managed\apk-0.19.7-assets.log')
if (-not ($assets -match 'stat level8$')) { throw 'O jogo nao consultou level8.' }
$report = Get-Content -LiteralPath (Join-Path -Path $PSScriptRoot -ChildPath '..\build\managed\apk-0.19.7-requests.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$files = foreach ($leaf in $names) {
    if ($leaf -notin $report -and $leaf -notin @('level8','level8.resS')) { throw "Arquivo nao solicitado: $leaf" }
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
