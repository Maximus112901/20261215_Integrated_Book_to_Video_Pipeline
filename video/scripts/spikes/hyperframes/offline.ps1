# Render the trial scene with the network off, then compare it with an online render.
# Disconnect Wi-Fi and Ethernet first. Run from the repository root:
#   pwsh -File .\scripts\spikes\hyperframes\offline.ps1
. .\scripts\spikes\hyperframes\env.ps1
$cli = "$trial\node\node_modules\hyperframes\bin\hyperframes.mjs"
$renders = "$trial\renders"
$python = @('run', '--offline', '--no-project', '--python', '3.13')

$online = @(Get-NetConnectionProfile -ErrorAction SilentlyContinue |
    Where-Object { $_.IPv4Connectivity -eq 'Internet' -or $_.IPv6Connectivity -eq 'Internet' })
"Connections with internet access: $($online.Count)"

uv @python python scripts/spikes/hyperframes/measure.py offline `
    --env HF_CAPTURE_PARALLEL_STREAM=true `
    -- node $cli render "$trial\project_layer" --workers 4 --output "$renders\offline.mp4"
uv @python --with pillow==13.0.0 python scripts/spikes/hyperframes/analyze.py identical `
    "$renders\cam_layer.mp4" "$renders\offline.mp4"
