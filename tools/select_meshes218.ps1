param(
    [ValidateRange(0,5)][int]$Lote=1,
    [switch]$Verificar
)
$ErrorActionPreference = 'Stop'
$folder = 'D:\SteamLibrary\steamapps\common\Ori and the Will of the Wisps\oriwotw_Data'

# Batch 1 covers all of 288. The other four cover the rest of 296.
$path = Join-Path -Path $PSScriptRoot -ChildPath '..\build\managed\audit-218-mesh.json'
$audit = Get-Content -LiteralPath $path -Encoding UTF8 -Raw | ConvertFrom-Json
$first = @(36,42,44,47,78,243,267)
$rest = @(14,21,25,30,43,45,49,57,72,73,75,76,79,82,92,97,98,101,105,107,115,121,122,129,134,155,156,157,158,159,160,209,220,236,270,274,275,276,283,289,290)
$all = @($first + $rest | ForEach-Object { "sharedassets$_.assets.resS" })
if ($audit.matches.Count -ne $all.Count -or (Compare-Object -ReferenceObject $all -DifferenceObject $audit.matches)) {
    throw 'O conjunto de arquivos mudou. Verifique a auditoria de malhas.'
}
foreach ($leaf in $all) {
    $scene = if ($leaf -in $all[0..6]) { '288' } else { '296' }
    if (!$audit.scenes.$scene.missing.$leaf -or $audit.mesh_streams.$leaf.supplied -ne $false) {
        throw $leaf
    }
}
$names = switch ($Lote) {
    0 { $all }
    1 { $all[0..6] }
    2 { $all[7..16] }
    3 { $all[17..26] }
    4 { $all[27..36] }
    5 { $all[37..47] }
}
$files = foreach ($leaf in $names) {
    $file = Get-Item -LiteralPath (Join-Path -Path $folder -ChildPath $leaf)
    if ($file.PSIsContainer -or $file.Length -le 0) { throw "Arquivo ausente: $leaf" }
    if ($file.Length -lt $audit.mesh_streams.$leaf.extent) { throw $leaf }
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
