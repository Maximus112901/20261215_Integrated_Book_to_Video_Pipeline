# HyperFrames trial environment. Dot-source from the repository root:
#   . .\scripts\spikes\hyperframes\env.ps1
# Keeps every HyperFrames setting, cache and temp file inside work\spike_hyperframes and turns off
# telemetry, update checks, skills and optional installs for this shell only.
$trial = "$PWD\work\spike_hyperframes"
New-Item -ItemType Directory -Force "$trial\tmp" | Out-Null
$env:HYPERFRAMES_NO_TELEMETRY = "1"
$env:DO_NOT_TRACK = "1"
$env:HYPERFRAMES_NO_UPDATE_CHECK = "1"
$env:HYPERFRAMES_NO_AUTO_INSTALL = "1"
$env:HYPERFRAMES_SKIP_SKILLS = "1"
$env:HYPERFRAMES_NO_OPTIONAL_INSTALL = "1"
$env:HYPERFRAMES_CONFIG_DIR = "$trial\config"
$env:HYPERFRAMES_CACHE_DIR = "$trial\cache"
$env:TEMP = "$trial\tmp"
$env:TMP = "$trial\tmp"
$hyperframes = "$trial\node\node_modules\.bin\hyperframes.cmd"
