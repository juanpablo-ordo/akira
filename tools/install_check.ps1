$ErrorActionPreference = 'Stop'
if ($env:GITHUB_ACTIONS -ne 'true' -or !$env:RUNNER_TEMP) {
    throw 'CI-only disposable installation exercise; do not run against a user installation'
}
$env:QT_QPA_PLATFORM = 'offscreen'
$target = Join-Path $env:RUNNER_TEMP 'AKIRA-cleanroom-smoke'
$installer = (Resolve-Path 'output/AKIRA-0.5.8-Setup.exe').Path
$manifest = Get-Content -LiteralPath 'output/SHA256.txt' -Raw
$expected = [regex]::Match($manifest, '(?im)^Hash\s*:\s*([0-9a-f]{64})\s*$')
if (!$expected.Success -or (Get-FileHash -LiteralPath $installer -Algorithm SHA256).Hash -ne $expected.Groups[1].Value) {
    throw 'Candidate artifact digest mismatch'
}

function Run-Stage([string]$Name, [string]$File, [string[]]$Arguments, [int]$Seconds) {
    $started = Get-Date
    Write-Host "STAGE_START:$Name $($started.ToUniversalTime().ToString('o'))"
    $out = Join-Path $env:RUNNER_TEMP "AKIRA-check-$Name.stdout.log"
    $err = Join-Path $env:RUNNER_TEMP "AKIRA-check-$Name.stderr.log"
    $process = Start-Process -FilePath $File -ArgumentList $Arguments -PassThru -WindowStyle Hidden -RedirectStandardOutput $out -RedirectStandardError $err
    try {
        if (!$process.WaitForExit($Seconds * 1000)) {
            $process.Kill($true)
            $process.WaitForExit()
            throw "Stage $Name timed out after $Seconds seconds"
        }
        $process.Refresh()
        if ($process.ExitCode -ne 0) { throw "Stage $Name exited with $($process.ExitCode)" }
        Write-Host "STAGE_PASS:$Name seconds=$([math]::Round(((Get-Date)-$started).TotalSeconds,2))"
    } finally {
        foreach ($log in @($out, $err)) {
            if (Test-Path -LiteralPath $log) { Get-Content -LiteralPath $log -Tail 30 | ForEach-Object { Write-Host $_ } }
        }
        $process.Dispose()
    }
}

function Install-Stage([string]$Name, [int]$Seconds) {
    $log = Join-Path $env:RUNNER_TEMP "AKIRA-check-$Name.install.log"
    try {
        Run-Stage $Name $installer @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART',"/DIR=$target","/LOG=$log") $Seconds
    } finally {
        if (Test-Path -LiteralPath $log) { Get-Content -LiteralPath $log -Tail 30 | ForEach-Object { Write-Host $_ } }
    }
    return $log
}

# Each probe is bounded. Rerun only this job after a network/installation failure;
# the successful candidate job and its EXE/SHA256 artifact remain unchanged.
$null = Install-Stage 'fresh' 1200
$app = Join-Path $target 'AKIRA.exe'
Run-Stage 'installed-ui' $app @('--self-check') 180
Run-Stage 'installed-gemma' $app @('--self-check-model') 180
Run-Stage 'installed-assistant' $app @('--self-check-assistant','--check-report',"$(Join-Path $env:RUNNER_TEMP 'AKIRA-check-assistant.json')") 600
Get-Content -LiteralPath (Join-Path $env:RUNNER_TEMP 'AKIRA-check-assistant.json')
Run-Stage 'installed-voice' $app @('--self-check-voice') 180
$repairLog = Install-Stage 'reuse' 600
$repair = Get-Content -LiteralPath $repairLog -Raw
foreach ($name in @('gemma-4-E2B-it-Q4_K_M.gguf','ggml-small-q5_1.bin')) {
    if (!$repair.Contains("MODEL_REUSED:$name")) { throw "Repair did not reuse verified $name" }
}
if ($repair.Contains('MODEL_REQUIRED:')) { throw 'Repair requested an already verified model' }
Write-Host 'MODELS_REUSED_OK'
$whisperPath = Join-Path $target 'components\ggml-small-q5_1.bin'
[IO.File]::WriteAllBytes($whisperPath, [byte[]](0,0))
$repairCorrupt = Install-Stage 'corrupt' 600
$repaired = Get-Content -LiteralPath $repairCorrupt -Raw
if (!$repaired.Contains('MODEL_REQUIRED:ggml-small-q5_1.bin')) { throw 'Corrupt model was not detected' }
if ((Get-FileHash -LiteralPath $whisperPath -Algorithm SHA256).Hash.ToLowerInvariant() -ne 'ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb') {
    throw 'Corrupt-model repair digest mismatch'
}
Write-Host 'CORRUPT_MODEL_REPAIRED_OK'
Write-Host 'INSTALLED_CANDIDATE_OK'
