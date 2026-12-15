param([ValidateRange(1,5)][int]$Lote=1,[switch]$Verificar)
$ErrorActionPreference = 'Stop'
$folder = 'D:\SteamLibrary\steamapps\common\Ori and the Will of the Wisps\oriwotw_Data'
# Sources: the POCO 0.20.23 requests and the preloads for levels 301 and 299.
# The first batch includes companion scene files. Batches 2-4 are observed opens. Batch 5 is the remaining direct mesh dependency.
$names = switch ($Lote) {
    1 { @('level301','level299','level301.resS','level299.resS','sharedassets291.assets','sharedassets71.assets','sharedassets301.assets.resS','sharedassets299.assets.resS') }
    2 { @('sharedassets96.assets.resS','sharedassets64.assets.resS','sharedassets223.assets.resS','sharedassets94.assets.resS','sharedassets252.assets.resS','sharedassets272.assets.resS','sharedassets87.assets.resS','sharedassets117.assets.resS','sharedassets164.assets.resS','sharedassets162.assets.resS') }
    3 { @('sharedassets119.assets.resS','sharedassets292.assets.resS','sharedassets183.assets.resS','sharedassets216.assets.resS','sharedassets273.assets.resS','sharedassets161.assets.resS','sharedassets106.assets.resS','sharedassets196.assets.resS','sharedassets181.assets.resS','sharedassets269.assets.resS') }
    4 { @('sharedassets26.assets.resS','sharedassets221.assets.resS','sharedassets113.assets.resS','sharedassets89.assets.resS','sharedassets180.assets.resS','sharedassets219.assets.resS','sharedassets127.assets.resS','sharedassets260.assets.resS','sharedassets277.assets.resS') }
    5 { @('sharedassets71.assets.resS') }
}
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
