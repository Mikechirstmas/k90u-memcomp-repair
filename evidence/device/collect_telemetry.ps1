param(
    [string]$Serial = 'e73188d5',
    [double]$DurationHours = 24,
    [int]$IntervalSeconds = 10,
    [string]$OutDir = "$PSScriptRoot\data",
    [string]$Tag = 'B_soak'
)
$ErrorActionPreference = 'Continue'
$Inv = [Globalization.CultureInfo]::InvariantCulture
$Adb = (Get-Command adb.exe).Source
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$csv = Join-Path $OutDir "$Tag`_$stamp.csv"
$events = Join-Path $OutDir "$Tag`_$stamp.events.log"
$stopFile = Join-Path $OutDir 'STOP'
$deadline = (Get-Date).AddHours($DurationHours)
$script:lastUp = $null
$script:lastTainted = $null
$script:consecutiveFail = 0
$script:firstSample = $true

function Invoke-AdbText([string[]]$RemoteArgs) {
    try {
        $r = & $Adb -s $Serial @RemoteArgs 2>$null
        if ($LASTEXITCODE -ne 0) { return $null }
        return (($r | ForEach-Object { [string]$_ }) -join "`n").Trim()
    } catch { return $null }
}
function Event([string]$Text) {
    Add-Content -LiteralPath $events -Value ("{0} {1}" -f (Get-Date -Format 'o'), $Text) -Encoding utf8
}
Event "collector_start serial=$Serial duration_hours=$DurationHours interval_s=$IntervalSeconds csv=$csv adb=$Adb"
$n = 0
while ((Get-Date) -lt $deadline -and -not (Test-Path -LiteralPath $stopFile)) {
    $n++
    $rec = [ordered]@{
        time_local = [DateTimeOffset]::Now.ToString('yyyy-MM-ddTHH:mm:sszzz'); time_utc = [DateTimeOffset]::UtcNow.ToString('o')
        sample = $n; adb_ok = 0; status = ''; kernel_release = ''; uptime_s = ''; load1 = ''
        mem_total_kb = ''; mem_free_kb = ''; mem_available_kb = ''; swap_total_kb = ''; swap_free_kb = ''
        swap_cached_kb = ''; sreclaimable_kb = ''; shmem_kb = ''; slab_kb = ''; active_anon_kb = ''; inactive_anon_kb = ''
        memcomp_compressor = ''; memcomp_exec_mode = ''; memcomp_raw_bytes = ''; memcomp_compressed_bytes = ''; memcomp_pool_bytes = ''
        zram_swap_size_kb = ''; zram_swap_used_kb = ''; zram0_mm_stat = ''; battery_level = ''; battery_status = ''; battery_temp_decic = ''; battery_voltage_mv = ''; battery_current_ua = ''
        pgscan_kswapd = ''; pgscan_direct = ''; pgsteal_kswapd = ''; pgsteal_direct = ''; pgmajfault = ''; oom_kill = ''
        thermal = ''; tainted = ''; module_count = ''
    }
    try {
        $state = Invoke-AdbText @('get-state')
        if ($state -eq 'device') {
            $upText = Invoke-AdbText @('shell','cat','/proc/uptime')
            if (-not $upText) { throw 'adb state=device but /proc/uptime read failed' }
            $rec.adb_ok = 1; $rec.status = 'ok'
            $rec.kernel_release = Invoke-AdbText @('shell','cat','/proc/sys/kernel/osrelease')
            $up = [double]::Parse(($upText -split '\s+')[0], $Inv)
            # Keep native precision for counters; elapsed delta is calculated when analysing CSV.
            $rec.uptime_s = $up.ToString('0.00', $Inv)
            if ($null -ne $script:lastUp -and $up + 1 -lt $script:lastUp) { Event "uptime_reset previous=$($script:lastUp) current=$up possible_reboot" }
            $script:lastUp = $up
            if ($script:consecutiveFail -gt 0) { Event "connection_restored after_failed_samples=$($script:consecutiveFail)" }
            $script:consecutiveFail = 0
            $load = Invoke-AdbText @('shell','cat','/proc/loadavg')
            if ($load) { $rec.load1 = ($load -split '\s+')[0] }
            $miText = Invoke-AdbText @('shell','cat','/proc/meminfo')
            if ($miText) {
                foreach ($line in ($miText -split "`n")) {
                    if ($line -match '^([A-Za-z0-9_()]+):\s+(\d+)') {
                        $k = $Matches[1]; $v = $Matches[2]
                        switch ($k) {
                            'MemTotal' { $rec.mem_total_kb = $v }; 'MemFree' { $rec.mem_free_kb = $v }; 'MemAvailable' { $rec.mem_available_kb = $v }
                            'SwapTotal' { $rec.swap_total_kb = $v }; 'SwapFree' { $rec.swap_free_kb = $v }; 'SwapCached' { $rec.swap_cached_kb = $v }
                            'SReclaimable' { $rec.sreclaimable_kb = $v }; 'Shmem' { $rec.shmem_kb = $v }; 'Slab' { $rec.slab_kb = $v }
                            'Active(anon)' { $rec.active_anon_kb = $v }; 'Inactive(anon)' { $rec.inactive_anon_kb = $v }
                        }
                    }
                }
            }
            $sw = Invoke-AdbText @('shell','cat','/proc/swaps')
            foreach ($line in ($sw -split "`n")) { if ($line -match '^/dev/block/zram0\s+\S+\s+(\d+)\s+(\d+)\s+(-?\d+)') { $rec.zram_swap_size_kb = $Matches[1]; $rec.zram_swap_used_kb = $Matches[2] } }
            $mcStat = Invoke-AdbText @('shell','cat','/sys/kernel/mm/memcomp/stat')
            if ($mcStat -and $mcStat -match '^(\d+)\s+(\d+)\s+(\d+)') { $rec.memcomp_raw_bytes = $Matches[1]; $rec.memcomp_compressed_bytes = $Matches[2]; $rec.memcomp_pool_bytes = $Matches[3] }
            $rec.memcomp_compressor = Invoke-AdbText @('shell','cat','/sys/kernel/mm/memcomp/compressor')
            $rec.memcomp_exec_mode = Invoke-AdbText @('shell','cat','/sys/kernel/mm/memcomp/exec_mode')
            $rec.zram0_mm_stat = Invoke-AdbText @('shell','cat','/sys/block/zram0/mm_stat')
            $vmstat = Invoke-AdbText @('shell','cat','/proc/vmstat')
            if ($vmstat) {
                foreach ($line in ($vmstat -split "`n")) {
                    if ($line -match '^(\S+)\s+(\d+)$') {
                        $k = $Matches[1]; $v = $Matches[2]
                        switch ($k) {
                            'pgscan_kswapd' { $rec.pgscan_kswapd = $v }; 'pgscan_direct' { $rec.pgscan_direct = $v }
                            'pgsteal_kswapd' { $rec.pgsteal_kswapd = $v }; 'pgsteal_direct' { $rec.pgsteal_direct = $v }
                            'pgmajfault' { $rec.pgmajfault = $v }; 'oom_kill' { $rec.oom_kill = $v }
                        }
                    }
                }
            }
            $bat = Invoke-AdbText @('shell','dumpsys','battery')
            if ($bat) {
                foreach ($line in ($bat -split "`n")) {
                    if ($line -match '^\s*level:\s*(\d+)') { $rec.battery_level = $Matches[1] }
                    elseif ($line -match '^\s*status:\s*(\d+)') { $rec.battery_status = $Matches[1] }
                    elseif ($line -match '^\s*temperature:\s*(-?\d+)') { $rec.battery_temp_decic = $Matches[1] }
                    elseif ($line -match '^\s*voltage:\s*(\d+)') { $rec.battery_voltage_mv = $Matches[1] }
                    elseif ($line -match '^\s*current now:\s*(-?\d+)') { $rec.battery_current_ua = $Matches[1] }
                }
            }
            if ($n % 6 -eq 1) {
                $thermalCmd = 'for z in /sys/class/thermal/thermal_zone*; do [ -r $z/type ] && [ -r $z/temp ] && printf "%s:%s;" "$(cat $z/type)" "$(cat $z/temp)"; done'
                $rec.thermal = Invoke-AdbText @('shell',$thermalCmd)
                $rec.tainted = Invoke-AdbText @('shell','cat','/proc/sys/kernel/tainted')
                $mods = Invoke-AdbText @('shell','cat','/proc/modules')
                if ($mods) { $rec.module_count = (@($mods -split "`n") | Where-Object { $_.Trim() }).Count }
                if ($null -ne $script:lastTainted -and $rec.tainted -ne $script:lastTainted) { Event "tainted_changed previous=$($script:lastTainted) current=$($rec.tainted)" }
                $script:lastTainted = $rec.tainted
            }
            if ($n -eq 1 -or ($n - 1) % 360 -eq 0) {
                $logDir = Join-Path $OutDir 'kernel_logs'
                New-Item -ItemType Directory -Force -Path $logDir | Out-Null
                $logStamp = Get-Date -Format 'yyyyMMdd_HHmmss'
                $dmesg = Invoke-AdbText @('shell','su','-c','dmesg')
                if ($dmesg) { Set-Content -LiteralPath (Join-Path $logDir "$Tag`_${logStamp}_dmesg.txt") -Value $dmesg -Encoding utf8 }
                $crash = Invoke-AdbText @('shell','logcat','-b','crash','-d')
                if ($crash) { Set-Content -LiteralPath (Join-Path $logDir "$Tag`_${logStamp}_crash.txt") -Value $crash -Encoding utf8 }
            }
        } else {
            $rec.status = "adb_state=$state"; $script:consecutiveFail++; if ($script:consecutiveFail -eq 1) { Event "connection_lost state=$state" }
        }
    } catch {
        $rec.status = ('error ' + ($_.Exception.Message -replace '\s+',' ')); $script:consecutiveFail++
        if ($script:consecutiveFail -eq 1) { Event "sample_error $($rec.status)" }
    }
    # Normalise multi-value fields to semicolons so CSV readers do not infer separate columns.
    foreach ($k in @('zram0_mm_stat','thermal')) { if ($null -ne $rec[$k]) { $rec[$k] = ([string]$rec[$k] -replace '[,\r\n]+',';').Trim() } }
    $line = ([pscustomobject]$rec | ConvertTo-Csv -NoTypeInformation)
    if ($script:firstSample) { Add-Content -LiteralPath $csv -Value $line -Encoding utf8; $script:firstSample = $false }
    else { Add-Content -LiteralPath $csv -Value $line[1] -Encoding utf8 }
    if ($n -eq 1 -or $n % 6 -eq 0) { Write-Output ("{0} sample={1} adb_ok={2} uptime={3} memavail_kb={4} mc={5}/{6}/{7}" -f (Get-Date -Format 'HH:mm:ss'),$n,$rec.adb_ok,$rec.uptime_s,$rec.mem_available_kb,$rec.memcomp_raw_bytes,$rec.memcomp_compressed_bytes,$rec.memcomp_pool_bytes) }
    $remain = ($deadline - (Get-Date)).TotalMilliseconds
    if ($remain -le 0) { break }
    Start-Sleep -Milliseconds ([int]([Math]::Min($IntervalSeconds * 1000, $remain)))
}
Event "collector_end samples=$n csv=$csv"
Write-Output "COLLECTOR_DONE csv=$csv samples=$n events=$events"
