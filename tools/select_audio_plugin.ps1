# Only select the requested file. Do not read, load or transfer the Windows DLL.
$ErrorActionPreference = "Stop"
$folder = "D:\SteamLibrary\steamapps\common\Ori and the Will of the Wisps\oriwotw_Data\Plugins"
$file = Get-Item -LiteralPath (Join-Path -Path $folder -ChildPath "AkSoundEngine.dll")
if ($file.PSIsContainer -or $file.Length -eq 0) { throw 'Biblioteca de audio ausente.' }
$explorer = New-Object -ComObject Shell.Application
$explorer.Open($folder)
for ($tryNumber = 0; $tryNumber -lt 24; $tryNumber++) {
    Start-Sleep -Milliseconds 250
    foreach ($window in $explorer.Windows()) {
        if ($window.Document.Folder.Self.Path -ne $folder) { continue }
        $item = $window.Document.Folder.ParseName($file.Name)
        if ($item.Path -ne $file.FullName) { continue }
        $window.Document.SelectItem($item,29)
        Start-Sleep -Milliseconds 150
        $selected = $window.Document.SelectedItems()
        if ($selected.Count -eq 1 -and $selected.Item(0).Path -eq $file.FullName) {
            Write-Output $selected.Item(0).Path
            return
        }
    }
}
throw 'Nao foi possivel confirmar a selecao de AkSoundEngine.dll.'
