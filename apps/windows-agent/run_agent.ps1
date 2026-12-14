<#
.SYNOPSIS
  Launcher for NextAI Windows Hybrid AI Game Agent (TASK-046)
  Trình khởi chạy nhanh AI Game Agent Lai 2 Tầng trên Windows
.EXAMPLE
  .\run_agent.ps1 -Mode live -Profile diablo4_arpg_farm -ShowUI
  .\run_agent.ps1 -Mode replay -Profile diablo4_livestream_replay -Video "D:\Auto Game\File x\segments\part_009.mp4" -MaxFrames 40
#>
param(
    [ValidateSet("live", "replay", "autoclick", "list-profiles")]
    [string]$Mode = "live",
    [string]$Profile = "diablo4_arpg_farm",
    [string]$Video = "",
    [string]$FramesDir = "",
    [int]$MaxFrames = 40,
    [double]$Fps = 10.0,
    [string]$BackendUrl = "http://127.0.0.1:6000/api/v1",
    [switch]$ShowUI,
    [switch]$NoBackend
)

$AgentRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Push-Location $AgentRoot
try {
    $pyArgs = @("-B", "-m", "nextai_agent", "--mode", $Mode, "--profile", $Profile, "--fps", "$Fps", "--backend-url", $BackendUrl)
    if ($Video) { $pyArgs += @("--video", $Video, "--max-frames", "$MaxFrames") }
    if ($FramesDir) { $pyArgs += @("--frames-dir", $FramesDir, "--max-frames", "$MaxFrames") }
    if ($ShowUI) { $pyArgs += "--ui" }
    if ($NoBackend) { $pyArgs += "--no-backend" }
    & python @pyArgs
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
