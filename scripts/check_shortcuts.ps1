$ErrorActionPreference = 'Stop'
$setup = (Get-Item 'dist/RMG-Desktop-Setup-*.exe').FullName
$root = Join-Path $env:LOCALAPPDATA 'Programs\RMG Desktop'
$exe = Join-Path $root 'RMG Desktop.exe'
$icon = Join-Path $root 'RMG-Desktop-Logo.ico'
$desktop = Join-Path ([Environment]::GetFolderPath('DesktopDirectory')) 'RMG Desktop.lnk'
$menu = Join-Path ([Environment]::GetFolderPath('Programs')) 'RMG Desktop\RMG Desktop.lnk'
$shell = New-Object -ComObject WScript.Shell
foreach ($pass in 1,2) {
    $installer = Start-Process -FilePath $setup -ArgumentList '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /TASKS=desktopicon' -Wait -PassThru
    if ($installer.ExitCode -ne 0) { throw "Installer failed ($($installer.ExitCode))" }
    if ((Get-FileHash $icon).Hash -ne (Get-FileHash 'rmg_desktop/rmg.ico').Hash) { throw 'Unexpected installed logo' }
    if (!(Test-Path -LiteralPath $exe -PathType Leaf)) { throw 'Missing application' }
    foreach ($path in @($desktop,$menu)) {
        if (!(Test-Path -LiteralPath $path)) { throw "Missing $path" }
        $link = $shell.CreateShortcut($path)
        if ($link.TargetPath -ne $exe -or ($link.IconLocation -replace ',\s*0$', '') -ne $icon) {
            throw "Incorrect shortcut $path -> $($link.TargetPath) with icon $($link.IconLocation)"
        }
        Write-Host "Verified pass $pass shortcut $path with $($link.IconLocation)"
        if ($pass -eq 1) {
            # Reproduce an existing shortcut pointing at a different icon.
            $link.IconLocation = "$env:WINDIR\System32\shell32.dll,0"
            $link.Save()
        }
    }
}
