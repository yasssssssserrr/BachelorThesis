<#
.SYNOPSIS
    End-to-end reproducible runner for all CasablancaBox v2 corridor scenarios and Python evaluations.

.DESCRIPTION
    1. Builds CasablancaBox (Release, .NET 10).
    2. Runs each selected scenario config under CasablancaBox/scenarios/ for Replications seeds.
    3. Evaluates each scenario, builds multi-seed cross-scenario comparison (mean +/- SD) under results/,
       and exports compact browser playback bundles under web/data/.

.PARAMETER Scenarios
    Optional subset of scenarios to run. Defaults to all 6 CasablancaBox scenarios.

.PARAMETER Replications
    Number of stochastic replications per scenario (default: 3 -> seed_1..seed_3).

.PARAMETER MaxParallel
    Maximum concurrent simulation processes (default: 1; values > 1 use isolated working directories).

.PARAMETER SkipBuild
    Skip `dotnet build` if CasablancaBox is already built.

.PARAMETER SkipSimulation
    Skip running the C# simulations and only re-run Python evaluation and web export on existing raw outputs.
#>
[CmdletBinding()]
param(
    [string[]]$Scenarios = @(
        "legacy_s1_minimal",
        "baseline",
        "high_frequency",
        "low_emission_zone",
        "no_shared_bikes",
        "tram_disruption"
    ),
    [int]$Replications = 3,
    [int]$MaxParallel = 1,
    [switch]$Resume,
    [switch]$SkipBuild,
    [switch]$SkipSimulation
)

$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$BuildOut = Join-Path $RepoRoot "CasablancaBox\bin\Release\net10.0"
$RawResultsRoot = Join-Path $BuildOut "results"
$EvalOutRoot = Join-Path $RepoRoot "results"
$AnalysisDir = Join-Path $RepoRoot "analysis"

function Resolve-Dotnet {
    $userDotnet = Join-Path $env:USERPROFILE ".dotnet\dotnet.exe"
    if (Test-Path $userDotnet) { return $userDotnet }
    $cmd = Get-Command dotnet -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    throw "Could not find .NET 10 SDK (`dotnet`). Install .NET 10 SDK and retry."
}

$Dotnet = Resolve-Dotnet

if (-not $SkipSimulation) {
    if (-not $SkipBuild) {
        Write-Host "==> Building CasablancaBox (Release, net10.0)..." -ForegroundColor Cyan
        & $Dotnet build (Join-Path $RepoRoot "CasablancaBox\CasablancaBox.csproj") -c Release -v minimal
        if ($LASTEXITCODE -ne 0) { throw "dotnet build failed with exit code $LASTEXITCODE" }
    }

    $dllPath = Join-Path $BuildOut "CasablancaBox.dll"
    $tasks = @()
    foreach ($scenario in $Scenarios) {
        $configRel = "scenarios/config_${scenario}.json"
        if (-not (Test-Path (Join-Path $BuildOut $configRel))) {
            throw "Scenario config not found: $configRel"
        }
        for ($rep = 1; $rep -le $Replications; $rep++) {
            $outSub = if ($Replications -gt 1) {
                Join-Path $RawResultsRoot (Join-Path $scenario "seed_$rep")
            } else {
                Join-Path $RawResultsRoot $scenario
            }
            if ($Resume -and (Test-Path (Join-Path $outSub "Citizen_trips.geojson")) -and ((Get-Item (Join-Path $outSub "Citizen_trips.geojson")).Length -gt 1024)) {
                Write-Host "    Skipping existing $scenario (seed_$rep)" -ForegroundColor DarkGray
                continue
            }
            $tasks += [pscustomobject]@{
                Scenario = $scenario
                Rep      = $rep
                Config   = $configRel
                OutDir   = $outSub
            }
        }
    }

    if ($MaxParallel -le 1) {
        Push-Location $BuildOut
        try {
            foreach ($t in $tasks) {
                Write-Host "==> Running $($t.Scenario) (seed_$($t.Rep))..." -ForegroundColor Cyan
                & $Dotnet $dllPath $t.Config "--output-dir" $t.OutDir
                if ($LASTEXITCODE -ne 0) {
                    throw "Scenario '$($t.Scenario)' seed_$($t.Rep) failed with exit code $LASTEXITCODE"
                }
            }
        }
        finally {
            Pop-Location
        }
    }
    else {
        $workRoot = Join-Path $BuildOut "_parallel_work"
        New-Item -ItemType Directory -Force -Path $workRoot | Out-Null
        $running = @()
        $idx = 0
        try {
            while ($idx -lt $tasks.Count -or $running.Count -gt 0) {
                while ($idx -lt $tasks.Count -and $running.Count -lt $MaxParallel) {
                    $t = $tasks[$idx++]
                    $runDir = Join-Path $workRoot "$($t.Scenario)_seed_$($t.Rep)"
                    if (Test-Path $runDir) { Remove-Item -Recurse -Force $runDir }
                    New-Item -ItemType Directory -Force -Path $runDir | Out-Null
                    New-Item -ItemType Junction -Path (Join-Path $runDir "resources") -Target (Join-Path $BuildOut "resources") | Out-Null
                    New-Item -ItemType Junction -Path (Join-Path $runDir "scenarios") -Target (Join-Path $BuildOut "scenarios") | Out-Null
                    $logFile = Join-Path $runDir "run.log"
                    Write-Host "==> Launching $($t.Scenario) (seed_$($t.Rep))..." -ForegroundColor Cyan
                    $proc = Start-Process -FilePath $Dotnet `
                        -ArgumentList @($dllPath, $t.Config, "--output-dir", $t.OutDir) `
                        -WorkingDirectory $runDir `
                        -RedirectStandardOutput $logFile `
                        -RedirectStandardError (Join-Path $runDir "err.log") `
                        -NoNewWindow -PassThru
                    # Cache .Handle so Windows PowerShell 5.1 populates .ExitCode after exit
                    $null = $proc.Handle
                    $running += [pscustomobject]@{ Task = $t; Proc = $proc; WorkDir = $runDir; Log = $logFile }
                }
                Start-Sleep -Seconds 2
                $still = @()
                foreach ($item in $running) {
                    if ($item.Proc.HasExited) {
                        if ($item.Proc.ExitCode -ne 0) {
                            $errText = Get-Content (Join-Path $item.WorkDir "err.log") -Raw -ErrorAction SilentlyContinue
                            throw "Scenario '$($item.Task.Scenario)' seed_$($item.Task.Rep) failed (exit $($item.Proc.ExitCode)): $errText"
                        }
                        Write-Host "    Completed $($item.Task.Scenario) (seed_$($item.Task.Rep))" -ForegroundColor Green
                    }
                    else {
                        $still += $item
                    }
                }
                $running = $still
            }
        }
        finally {
            # Terminate any surviving child processes before removing their junctions/working dirs
            foreach ($item in $running) {
                if ($item.Proc -and -not $item.Proc.HasExited) {
                    Stop-Process -Id $item.Proc.Id -Force -ErrorAction SilentlyContinue
                }
            }
            # Clean up junctions safely without following them
            if (Test-Path $workRoot) {
                Get-ChildItem $workRoot -Directory | ForEach-Object {
                    foreach ($sub in @("resources", "scenarios")) {
                        $jp = Join-Path $_.FullName $sub
                        if (Test-Path $jp) { [System.IO.Directory]::Delete($jp) }
                    }
                }
                Remove-Item -Recurse -Force $workRoot -ErrorAction SilentlyContinue
            }
        }
    }
}

Write-Host "==> Evaluating individual scenarios..." -ForegroundColor Cyan
New-Item -ItemType Directory -Force -Path $EvalOutRoot | Out-Null

foreach ($scenario in $Scenarios) {
    $seed1Dir = Join-Path (Join-Path $RawResultsRoot $scenario) "seed_1"
    $inDir = if (Test-Path (Join-Path $seed1Dir "Citizen_trips.geojson")) {
        $seed1Dir
    } else {
        Join-Path $RawResultsRoot $scenario
    }
    $outDir = Join-Path $EvalOutRoot $scenario
    if (-not (Test-Path $inDir)) {
        throw "Expected raw scenario results directory not found: $inDir"
    }
    & uv run --directory $AnalysisDir casablanca-eval evaluate `
        --input-dir $inDir `
        --output-dir $outDir `
        --name $scenario
    if ($LASTEXITCODE -ne 0) { throw "Evaluation failed for scenario '$scenario'" }
}

Write-Host "==> Generating cross-scenario comparison (mean +/- SD)..." -ForegroundColor Cyan
& uv run --directory $AnalysisDir casablanca-eval compare `
    --scenarios-dir $RawResultsRoot `
    --output-dir $EvalOutRoot
if ($LASTEXITCODE -ne 0) { throw "Cross-scenario comparison failed" }

Write-Host "==> Exporting compact browser playback bundles (web/data)..." -ForegroundColor Cyan
& uv run --directory $AnalysisDir casablanca-eval export-web `
    --resources-dir (Join-Path $RepoRoot "CasablancaBox\resources") `
    --raw-results-dir $RawResultsRoot `
    --eval-results-dir $EvalOutRoot `
    --output-dir (Join-Path $RepoRoot "web\data") `
    --citizen-step-sec 60 `
    --transit-step-sec 45
if ($LASTEXITCODE -ne 0) { throw "Web data export failed" }

Write-Host "==> Done! Verified summaries, charts, and web data written." -ForegroundColor Green
