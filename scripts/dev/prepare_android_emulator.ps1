param(
    [ValidateRange(30, 1800)][int]$BootTimeoutSeconds = 600,
    [ValidateSet('software', 'auto', 'host')][string]$Gpu = 'software'
)
$ErrorActionPreference = 'Stop'
$avd = 'Makolo_API_35'
$device = 'emulator-5554'

# Bound each ADB client independently; never kill the ADB server or Android.
function Invoke-AdbProbe {
    param([string]$Arguments, [int]$TimeoutMs = 5000)
    $info = New-Object System.Diagnostics.ProcessStartInfo
    $info.FileName = $script:adb
    $info.Arguments = $Arguments
    $info.UseShellExecute = $false
    $info.CreateNoWindow = $true
    $info.RedirectStandardOutput = $true
    $info.RedirectStandardError = $true
    $process = New-Object System.Diagnostics.Process
    $process.StartInfo = $info
    try {
        [void]$process.Start()
        $stdout = $process.StandardOutput.ReadToEndAsync()
        $stderr = $process.StandardError.ReadToEndAsync()
        if (-not $process.WaitForExit($TimeoutMs)) {
            $process.Kill()
            return @{ Ok = $false; Output = ''; Reason = 'timeout' }
        }
        return @{ Ok = ($process.ExitCode -eq 0); Output = $stdout.GetAwaiter().GetResult().Trim(); Reason = $stderr.GetAwaiter().GetResult().Trim() }
    } finally {
        $process.Dispose()
    }
}

function Get-EmulatorState {
    $result = Invoke-AdbProbe 'devices'
    if (-not $result.Ok) { return 'adb-unavailable' }
    foreach ($line in ($result.Output -split '\r?\n')) {
        if ($line -match '^emulator-5554\s+(\S+)') { return $Matches[1] }
    }
    return 'absent'
}

function Test-Ready {
    $name = Invoke-AdbProbe "-s $device emu avd name"
    if (-not $name.Ok) { return $false }
    if (($name.Output -split '\r?\n')[0].Trim() -ne $avd) {
        throw "Port 5554 belongs to another AVD. No device was changed."
    }
    $boot = Invoke-AdbProbe "-s $device shell getprop sys.boot_completed"
    return ($boot.Ok -and $boot.Output -eq '1')
}

$mutex = New-Object System.Threading.Mutex($false, 'Local\MakoloPrepareAndroidEmulator5554')
$locked = $false
try {
    try { $locked = $mutex.WaitOne(0) } catch [System.Threading.AbandonedMutexException] { $locked = $true }
    if (-not $locked) { throw 'Another Makolo emulator preparation is running.' }
    $sdk = @($env:ANDROID_SDK_ROOT, $env:ANDROID_HOME, "$env:LOCALAPPDATA\Android\Sdk") |
        Where-Object { $_ -and (Test-Path (Join-Path $_ 'platform-tools\adb.exe')) -and (Test-Path (Join-Path $_ 'emulator\emulator.exe')) } |
        Select-Object -First 1
    if (-not $sdk) { throw 'Android SDK with platform-tools and emulator was not found.' }
    $script:adb = Join-Path $sdk 'platform-tools\adb.exe'
    $emulator = Join-Path $sdk 'emulator\emulator.exe'
    Write-Host "[Makolo] Checking $avd..."
    $server = Invoke-AdbProbe 'start-server' 10000
    if (-not $server.Ok) { throw "ADB server unavailable: $($server.Reason)" }
    $state = Get-EmulatorState
    if ($state -eq 'adb-unavailable') { throw 'ADB device listing failed. No emulator was launched.' }
    if ($state -eq 'device' -and (Test-Ready)) {
        Write-Host "[Makolo] Emulator ready: $device (already running)."
        exit 0
    }
    if ($state -eq 'absent') {
        # A starting or stale emulator may not yet be registered in ADB.
        $existing = Get-CimInstance Win32_Process -Filter "Name = 'emulator.exe' OR Name LIKE 'qemu-system%'" |
            Where-Object { $_.CommandLine -match '(?i)(Makolo_API_35|(?:-port\s+| -ports\s+)5554\b)' }
        if (-not $existing) {
            Write-Host "[Makolo] Starting $avd (GPU: $Gpu, no snapshots)..."
            Start-Process -FilePath $emulator -ArgumentList @('-avd', $avd, '-port', '5554', '-no-snapshot', '-gpu', $Gpu)
        } else {
            Write-Host '[Makolo] Existing emulator process detected; not launching a second copy.'
        }
    }
    $deadline = [DateTime]::UtcNow.AddSeconds($BootTimeoutSeconds)
    $lastMessage = [DateTime]::MinValue
    while ([DateTime]::UtcNow -lt $deadline) {
        $state = Get-EmulatorState
        if ($state -eq 'device' -and (Test-Ready)) {
            Write-Host "[Makolo] Emulator ready: $device."
            exit 0
        }
        if (([DateTime]::UtcNow - $lastMessage).TotalSeconds -ge 30) {
            Write-Host "[Makolo] Waiting for Android boot: $state..."
            $lastMessage = [DateTime]::UtcNow
        }
        Start-Sleep -Seconds 2
    }
    throw "Android did not become ready within $BootTimeoutSeconds seconds (state: $state). Inspect the emulator window and ADB. No device was restarted or wiped."
} catch {
    Write-Host "[Makolo] $($_.Exception.Message)" -ForegroundColor Red
    exit 1
} finally {
    if ($locked) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
