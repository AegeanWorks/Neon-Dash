"""Deterministic neon soundtrack built with Keystone's audio core.

Keystone's audio module is intentionally device-free: it mixes PCM data for
replays and reports, not live playback. This module composes a loopable track
from synth clips and can render it to a WAV file. The same seed always yields
the same samples.
"""

from __future__ import annotations

import argparse

from keystone.audio import SAMPLE_RATE, AudioClip, Mixer, noise, sine, square, write_wav
from keystone.rng import RandomStream

SCALE = (220.0, 261.63, 293.66, 329.63, 392.0, 440.0, 523.25, 587.33)
STEPS = 16
BPM = 132
STEP_SECONDS = 30.0 / BPM
NOTE_SECONDS = STEP_SECONDS * 0.9


def _at(clip: AudioClip, seconds: float) -> AudioClip:
    """Place a clip at an offset by prepending silence."""
    silence = (0.0,) * int(seconds * SAMPLE_RATE)
    return AudioClip(samples=silence + clip.samples, sample_rate=SAMPLE_RATE, name=clip.name)


def build_track(seed: int = 7) -> AudioClip:
    """Return a deterministic 16-step lead/bass/hat loop."""
    rng = RandomStream(seed)
    mixer = Mixer()
    for index in range(STEPS):
        note = SCALE[rng.randint(0, len(SCALE) - 1)]
        start = index * STEP_SECONDS
        mixer.play(_at(sine(note, NOTE_SECONDS, name="neon-lead"), start), bus="music", gain=0.42)
        mixer.play(_at(square(note / 2.0, NOTE_SECONDS, name="neon-bass"), start), bus="music", gain=0.16)
        if index % 2 == 0:
            hat = noise(0.05, seed=seed + index, name="neon-hat")
            mixer.play(_at(hat, start), bus="music", gain=0.07)
    track = mixer.render()
    loop_samples = round(STEPS * STEP_SECONDS * SAMPLE_RATE)
    if len(track.samples) < loop_samples:
        track = AudioClip(
            samples=track.samples + (0.0,) * (loop_samples - len(track.samples)),
            sample_rate=SAMPLE_RATE,
            name=track.name,
        )
    return track


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, help="output WAV path")
    parser.add_argument("--seed", type=int, default=7, help="deterministic pattern seed")
    args = parser.parse_args(argv)
    track = build_track(args.seed)
    write_wav(args.out, track)
    print(f"wrote {args.out}: {track.duration():.2f}s, {len(track.samples)} samples, seed {args.seed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
