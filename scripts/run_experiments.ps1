<#
.SYNOPSIS
    End-to-end reproducible runner for all CasablancaBox simulation scenarios and Python evaluations.

.DESCRIPTION
    1. Builds CasablancaBox (Release, .NET 8).
    2. Runs each selected scenario config under CasablancaBox/scenarios/.
    3. Evaluates each scenario and builds the cross-scenario comparison under results/.

.PARAMETER Scenarios
    Optional subset of scenarios to run. Defaults to all 5 thesis scenarios.

.PARAMETER SkipBuild
    Skip `dotnet build` if CasablancaBox is already built.

.PARAMETER SkipSimulation
    Skip running the C# simulations and only re-run Python evaluation on existing raw outputs.
#>
[CmdletBinding()]
param(
    [string[]]$Scenarios = @(
        "legacy_unidirectional",
        "baseline",
        "high_frequency",
        "no_shared_bikes",
        "tram_disruption"
    ),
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
    throw "Could not find .NET 8 SDK (`dotnet`). Install .NET 8 SDK and retry."
}

$Dotnet = Resolve-Dotnet

if (-not $SkipSimulation) {
    if (-not $SkipBuild) {
        Write-Host "==> Building CasablancaBox (Release)..." -ForegroundColor Cyan
        & $Dotnet build (Join-Path $RepoRoot "CasablancaBox\CasablancaBox.csproj") -c Release -v minimal
        if ($LASTEXITCODE -ne 0) { throw "dotnet build failed with exit code $LASTEXITCODE" }
    }

    Push-Location $BuildOut
    try {
        foreach ($scenario in $Scenarios) {
            $configRel = "scenarios/config_${scenario}.json"
            if (-not (Test-Path $configRel)) {
                throw "Scenario config not found: $configRel"
            }
            Write-Host "==> Running scenario: $scenario" -ForegroundColor Cyan
            & $Dotnet "CasablancaBox.dll" $configRel
            if ($LASTEXITCODE -ne 0) {
                throw "Scenario '$scenario' failed with exit code $LASTEXITCODE"
            }
        }
    }
    finally {
        Pop-Location
    }
}

Write-Host "==> Evaluating individual scenarios..." -ForegroundColor Cyan
New-Item -ItemType Directory -Force -Path $EvalOutRoot | Out-Null

foreach ($scenario in $Scenarios) {
    $inDir = Join-Path $RawResultsRoot $scenario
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

Write-Host "==> Generating cross-scenario comparison..." -ForegroundColor Cyan
& uv run --directory $AnalysisDir casablanca-eval compare `
    --scenarios-dir $RawResultsRoot `
    --output-dir $EvalOutRoot
if ($LASTEXITCODE -ne 0) { throw "Cross-scenario comparison failed" }

Write-Host "==> Exporting compact browser playback bundles (web/data)..." -ForegroundColor Cyan
& uv run --directory $AnalysisDir casablanca-eval export-web `
    --resources-dir (Join-Path $RepoRoot "CasablancaBox\resources") `
    --raw-results-dir $RawResultsRoot `
    --eval-results-dir $EvalOutRoot `
    --output-dir (Join-Path $RepoRoot "web\data")
if ($LASTEXITCODE -ne 0) { throw "Web data export failed" }

Write-Host "==> Done! Verified summaries, charts, and web data written." -ForegroundColor Green
