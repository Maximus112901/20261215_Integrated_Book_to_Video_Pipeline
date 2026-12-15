"""Adds the sound to a silent video: stems, voice compression, gain to target with a peak
limiter, mux, then a loudness report measured on the finished file."""

import subprocess
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from kdp_longform.adapters.ffmpeg_commands import (
    ebur128_args,
    master_args,
    master_graph,
    measure_args,
    mux_args,
    parse_ebur128,
    voice_chain,
)
from kdp_longform.domain.cold_open_timeline import SOUNDS as COLD_OPEN_SOUNDS
from kdp_longform.domain.episode_plan import EpisodePlan
from kdp_longform.domain.settings import AudioSettings
from kdp_longform.infrastructure.audio_mixer import mix_stems
from kdp_longform.infrastructure.licensed_files import LicensedFolder
from kdp_longform.infrastructure.segment_renderer import NO_WINDOW


@dataclass(frozen=True)
class SoundJob:
    settings: AudioSettings
    speech: Mapping[str, Path]  # cue text -> clip
    foley: Mapping[str, Path]  # sound name -> file
    beds: tuple[Path, ...]
    stingers: Mapping[str, Path]  # chapter title -> music that starts with it
    breaths: tuple[Path, ...] = ()
    room: Path | None = None
    cold_open_wav: Path | None = None  # the POV cold open's pre-mixed track (ADR 0023)


@dataclass(frozen=True)
class SoundResult:
    report: Path
    integrated_lufs: float
    true_peak_db: float
    gain_db: float


@dataclass(frozen=True)
class SoundFiles:
    foley: dict[str, Path]
    beds: tuple[Path, ...]
    stingers: dict[str, Path]
    breaths: tuple[Path, ...]
    room: Path | None


def sound_files(settings: AudioSettings, audio_root: Path) -> SoundFiles:
    """The foley, bed and stinger files, through the licence gate. Called before any frame is
    drawn."""
    foley = LicensedFolder(audio_root / "foley")
    beds = LicensedFolder(audio_root / "beds")
    mix = settings.mix
    files = {name: foley.path(file) for name, file in mix.foley_files.items()}
    stingers = {title: beds.path(file) for title, file in mix.stinger_files.items()}
    # The owner's own recordings sit in their own folders. A video with no breath listed has none.
    spoken = mix.breath_source == "voice"  # the narrator makes those, so no file to license
    breaths = LicensedFolder(audio_root / "breaths") if mix.breath_files and not spoken else None
    room = LicensedFolder(audio_root / "room") if mix.room_file else None
    return SoundFiles(
        files,
        tuple(beds.path(file) for file in mix.bed_files),
        stingers,
        tuple(breaths.path(file) for file in mix.breath_files) if breaths else (),
        room.path(mix.room_file) if room else None,
    )


def credit_texts(settings: AudioSettings, audio_root: Path, plan: EpisodePlan) -> list[str]:
    """The credit text of every file this video plays: beds, stingers of its chapters, effects."""
    foley = LicensedFolder(audio_root / "foley")
    beds = LicensedFolder(audio_root / "beds")
    mix = settings.mix
    titles = {chapter.title for chapter in plan.chapters}
    used = {event.sound for event in plan.sounds}
    cold_open = LicensedFolder(audio_root / "cold_open")
    pov_sounds = {
        cue.sound
        for segment in plan.segments
        if segment.pov_cold_open is not None
        for cue in segment.pov_cold_open.cues
    }
    return [
        *(beds.attribution(file) for file in mix.bed_files),
        *(beds.attribution(file) for title, file in mix.stinger_files.items() if title in titles),
        *(foley.attribution(file) for name, file in mix.foley_files.items() if name in used),
        *(
            cold_open.attribution(f"{sound}.wav")
            for sound in COLD_OPEN_SOUNDS
            if sound in pov_sounds
        ),
    ]


def _run(args: list[str]) -> str:
    # stdin is closed: ffmpeg otherwise reads keys from it and can wait forever.
    done = subprocess.run(
        args,
        check=True,
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        creationflags=NO_WINDOW,
    )
    return done.stderr


def _loudness(stderr: str) -> float:
    return parse_ebur128(stderr)[1]


def add_sound(
    plan: EpisodePlan, job: SoundJob, silent: Path, video: Path, work: Path
) -> SoundResult:
    settings = job.settings
    loudness, output = settings.loudness, settings.output
    voice, rest, _ = mix_stems(
        plan,
        job.speech,
        job.foley,
        job.beds,
        settings.mix,
        work,
        job.stingers,
        job.breaths,
        job.room,
        job.cold_open_wav,
    )
    chain = "anull"
    voice_lufs = makeup = 0.0
    if plan.cues:
        voice_lufs = _loudness(_run(measure_args([voice], "anull")))
        squeezed = _loudness(_run(measure_args([voice], voice_chain(loudness, voice_lufs, 0.0))))
        makeup = voice_lufs - squeezed
        chain = voice_chain(loudness, voice_lufs, makeup)
    stems = [voice, rest]
    unlimited = master_graph(loudness, output, chain, 0.0, limit=False)
    before = _loudness(_run(measure_args(stems, unlimited)))
    gain = loudness.integrated_lufs - before
    master = work / "master.wav"
    # The limiter takes some loudness off the peaks, so the gain is measured and corrected.
    # Each pass writes the master too, so the last one needs no extra pass.
    # A limiter that works hard returns well under 1 LU per dB of gain, so a plain correction
    # creeps toward the target. The slope of the last two passes sizes the next step instead.
    slope, previous = 1.0, None
    for step in range(loudness.gain_steps):
        graph = master_graph(loudness, output, chain, gain)
        reached = _loudness(_run(master_args(voice, rest, graph, output, master)))
        last = step == loudness.gain_steps - 1
        if last or abs(reached - loudness.integrated_lufs) <= loudness.gain_step_lu:
            break  # master.wav now holds exactly this gain
        if previous is not None and gain != previous[0]:
            slope = min(1.0, max(0.2, (reached - previous[1]) / (gain - previous[0])))
        previous = (gain, reached)
        gain += (loudness.integrated_lufs - reached) / slope
    _run(mux_args(silent, master, output, video))
    summary, integrated, peak = parse_ebur128(_run(ebur128_args(video)))
    report = video.parent / "loudness.txt"
    report.write_text(
        f"Target: {loudness.integrated_lufs} LUFS integrated, "
        f"true peak at most {loudness.true_peak_db} dBTP\n"
        f"Voice before compression: {voice_lufs:.1f} LUFS, make-up gain {makeup:.1f} dB\n"
        f"Mix before gain: {before:.1f} LUFS, gain {gain:.1f} dB\n"
        f"Spoken lines: {len(plan.cues)}, foley events: {len(plan.sounds)}\n\n"
        f"ffmpeg ebur128 of video.mp4:\n{summary}",
        encoding="utf-8",
    )
    return SoundResult(report, integrated, peak, gain)
