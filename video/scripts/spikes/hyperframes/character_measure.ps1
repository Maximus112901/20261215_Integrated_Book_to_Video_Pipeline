# Render the ART-D spike scene twice under the trial's meter and compare the frames.
#   pwsh -File .\scripts\spikes\hyperframes\character_measure.ps1
$trial = "$PWD\work\hf_char"
$env:HF_TRIAL = "hf_char"
$env:HYPERFRAMES_NO_TELEMETRY = "1"; $env:DO_NOT_TRACK = "1"; $env:HYPERFRAMES_NO_UPDATE_CHECK = "1"
$env:HYPERFRAMES_NO_AUTO_INSTALL = "1"; $env:HYPERFRAMES_SKIP_SKILLS = "1"
$env:HYPERFRAMES_NO_OPTIONAL_INSTALL = "1"
$env:HYPERFRAMES_CONFIG_DIR = "$trial\config"; $env:HYPERFRAMES_CACHE_DIR = "$trial\cache"
$env:TEMP = "$trial\tmp"; $env:TMP = "$trial\tmp"
$cli = "$trial\node\node_modules\hyperframes\bin\hyperframes.mjs"
foreach ($run in "a", "b") {
    uv run --offline --no-project --python 3.13 python scripts/spikes/hyperframes/measure.py "char_$run" `
        -- node $cli render "$trial\project" --workers 4 --output "$trial\renders\char_$run.mp4"
}
ffmpeg -v error -i "$trial\renders\char_a.mp4" -f framemd5 "$trial\results\char_a.md5"
ffmpeg -v error -i "$trial\renders\char_b.mp4" -f framemd5 "$trial\results\char_b.md5"
$same = (Get-FileHash "$trial\results\char_a.md5").Hash -eq (Get-FileHash "$trial\results\char_b.md5").Hash
"frames identical across two renders: $same"
