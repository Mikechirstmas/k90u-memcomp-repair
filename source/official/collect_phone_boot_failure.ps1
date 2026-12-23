param(
    [string]$OutDir = 'E:\test\k90u_revalidation\phone_boot_failure_logs',
    [int]$WaitSeconds = 90,
    [string]$Adb = 'adb.exe'
)
$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$deadline = (Get-Date).AddSeconds($WaitSeconds)
do {
    $devices = @(& $Adb devices | Select-Object -Skip 1 | Where-Object { $_ -match '\tdevice$' })
    if ($devices.Count -gt 0) { break }
    Start-Sleep -Milliseconds 750
} while ((Get-Date) -lt $deadline)
if ($devices.Count -eq 0) { throw 'No ADB device in device state. Boot the restored stock system, connect USB and allow USB debugging. Read-only collector.' }
& $Adb devices -l | Set-Content -Encoding utf8 "$OutDir\adb_devices.txt"
& $Adb shell 'getprop ro.build.fingerprint; getprop ro.build.display.id; uname -a; cat /proc/cmdline; cat /proc/bootconfig' 2>&1 | Set-Content -Encoding utf8 "$OutDir\stock_runtime_identity.txt"
# KernelSU/Magisk grants root; accept the superuser prompt on the phone if shown.
$listing = @(& $Adb shell 'su -c "id; ls -la /sys/fs/pstore"' 2>&1)
$listing | Set-Content -Encoding utf8 "$OutDir\root_pstore_listing.txt"
if (-not (($listing -join "`n") -match 'uid=0')) { throw 'Root not obtained. Grant KernelSU superuser to ADB shell, then rerun. No phone writes were made.' }
$files = @(& $Adb shell 'su -c "ls -1 /sys/fs/pstore"' 2>&1)
foreach ($name in $files) {
    $name = "$name".Trim()
    if (-not $name -or $name -match '^(ls|su|/system/bin)' -or $name.EndsWith(':') -or $name -notmatch '^[A-Za-z0-9_.-]+$') { continue }
    Write-Host "Reading $name"
    & $Adb exec-out su -c "cat /sys/fs/pstore/$name" > (Join-Path $OutDir $name)
}
# These paths are absent on many kernels; capture whichever the restored stock exposes.
foreach ($pair in @(@('/proc/last_kmsg','proc_last_kmsg.txt'), @('/sys/fs/pstore/console-ramoops-0','console-ramoops-0.copy'), @('/sys/fs/pstore/dmesg-ramoops-0','dmesg-ramoops-0.copy'))) {
    $probe = @(& $Adb shell "su -c 'test -r $($pair[0]) && echo yes || echo no'" 2>&1)
    if ($probe -contains 'yes') { & $Adb exec-out su -c "cat $($pair[0])" > (Join-Path $OutDir $pair[1]) }
}
Get-ChildItem -File $OutDir | ForEach-Object {
    $h = Get-FileHash -Algorithm SHA256 -LiteralPath $_.FullName
    [pscustomobject]@{Bytes=$_.Length; SHA256=$h.Hash; File=$_.Name}
} | Format-Table -AutoSize
Write-Host "Saved to $OutDir . No pstore clear; no phone writes."
