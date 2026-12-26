"""Sounds for the playable loom: app/public/audio/*.wav and *.mp3 with manifest.json.

One-shots are short mono wav files (no encoder delay, so a hit is on time in every browser), the two loops are mp3
with loop points in seconds. The files hold a little more than one loop, so the mp3 padding never sounds.

    uv run python audio/export_app.py
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

sys.path.insert(0, str(Path(__file__).resolve().parent))
import measure
import score as sc
import sfx
from dsp import SR, add, band, db, fade, reverb, seconds

OUT = Path(__file__).resolve().parents[2] / "app/public/audio"
RATE = 44100
EDGE = 0.25  # seconds of overlap kept on each side of a loop


def catch_and_cards(r):
    y = np.zeros(seconds(0.75))
    add(y, sfx.catch_click(r), 0.0, 0.95)
    add(y, sfx.card_fold(r, int(r.integers(5, 9)), 0.42), 0.04, 1.0)
    return y


# cue: (maker, files, peak level, longest)
ONE_SHOTS = {
    "treadle": (lambda r: sfx.treadle_down(r, r.uniform(0.38, 0.5)), 4, 0.50, 0.85),
    "griffe-up": (lambda r: sfx.griffe_up(r, int(r.integers(140, 260)), 0.48), 4, 0.55, 0.85),
    "cylinder-turn": (catch_and_cards, 4, 0.55, 0.8),
    "shuttle": (lambda r: sfx.shuttle_run(r, 0.29), 4, 0.60, 0.75),
    "beat": (lambda r: sfx.beat(r), 4, 0.80, 0.8),
    "card-press": (lambda r: sfx.card_press(r, int(r.integers(140, 260))), 4, 0.42, 0.55),
    "griffe-down": (lambda r: sfx.griffe_down(r, int(r.integers(140, 260)), 0.51), 4, 0.50, 1.1),
}
UI = {"punch": (lambda r: sfx.punch(r), 4, 0.60, 0.5), "click": (lambda r: sfx.ratchet(r), 3, 0.35, 0.25), "turn-over": (lambda r: sfx.cloth_turn(r, 1.1), 2, 0.25, 1.2)}
GAINS = {"treadle": 0.6, "griffe-up": 0.6, "cylinder-turn": 0.75, "shuttle": 0.75, "beat": 1.0, "card-press": 0.6, "griffe-down": 0.7,
         "punch": 0.8, "click": 0.5, "turn-over": 0.7}


def one_shot(make, seed: int, peak: float, longest: float, trim: bool = True) -> np.ndarray:
    x = make(np.random.default_rng(seed))
    wet = reverb(x, "workshop").mean(1)
    x = np.pad(x, (0, len(wet) - len(x))) + 0.30 * wet
    if trim:  # the attack comes at once
        first = np.argmax(np.abs(x) > 0.12 * np.abs(x).max())
        x = x[max(0, first - seconds(0.002)):]
    x = fade(x[: seconds(longest)], 0.0008, 0.12)
    x = resample_poly(x, 147, 160)
    return x * peak / np.abs(x).max()


def to_mp3(x: np.ndarray, path: Path, kbps: int) -> None:
    tmp = path.with_suffix(".tmp.wav")
    sf.write(tmp, resample_poly(x, 147, 160, axis=0), RATE, subtype="PCM_16")
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-i", str(tmp), "-c:a", "libmp3lame", "-b:a", f"{kbps}k", "-map_metadata", "-1", str(path)], check=True)
    tmp.unlink()


def bed() -> tuple[np.ndarray, float]:
    """A calm loop: the ground of the cloth, and the tune from the back, once on the piano and once on a viola."""
    s = sc.Score()
    b, chords = 2.75, sc.BACK_CHORDS[:7] + ["Bm"] + ["G", "D/F#", "Em", "A7s", "G", "D/F#", "Em", "F#s"] + sc.BACK_CHORDS[:7] + ["F#s"]
    for k, c in enumerate(chords):
        x = k * b
        s.satin(x, b, c, 0.27 if k < 16 else 0.30)
        s.pad(x, b, c, 0.20, (0, 2, 4), attack=0.9, air=0.45)
        if k >= 8:
            s.play("piano", x, sc.HARNESS[c.split(">")[0]][0], 0.26, b, -0.3)
    calm = [.8, .85, .9, .9, 1, 1, .95, .8]
    s.tune(0, b, sc.BACK, "piano", 0.34, up=12, where=0.2, legato=1.3, shape=calm)
    for k, m in ((8, 78), (9, 74), (10, 71), (11, 73), (12, 74), (13, 78), (14, 79), (15, 78)):
        s.play("piano", (k + 0.25) * b, m, 0.24, 2.6, 0.25)
    s.tune(16 * b, b, sc.BACK, "bow", 0.36, where=-0.15, players=2, kind="viola", attack=0.16, air=0.15, shape=calm)
    loop = len(chords) * b
    notes = [(n[0], n[1], n[2] + p * loop, *n[3:]) for p in range(3) for n in s.notes]
    x = sc.render(notes, 3 * loop)
    return x[seconds(loop - EDGE): seconds(2 * loop + EDGE)], loop


def ambience(loop: float = 16.0) -> np.ndarray:
    x = sfx.room_tone(loop + 2.0, np.random.default_rng(12))
    n, m = seconds(loop), seconds(1.5)
    y = x[:n].copy()
    u = np.linspace(0, np.pi / 2, m)[:, None]
    y[:m] = y[:m] * np.sin(u) + x[n: n + m] * np.cos(u)
    e = seconds(EDGE)
    return np.vstack([y[-e:], y, y[:e]])


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for old in [*OUT.glob("*.wav"), *OUT.glob("*.mp3")]:
        old.unlink()
    manifest = {"about": "Made in code by film/audio/export_app.py, no samples. files: pick one at random. Loops: play from loopStart to loopEnd (seconds).", "cues": {}, "ui": {}}
    for group, table in (("cues", ONE_SHOTS), ("ui", UI)):
        for cue, (make, count, peak, longest) in table.items():
            files = []
            for k in range(count):
                name = f"{cue}-{k + 1}.wav"
                x = one_shot(make, 100 * k + 17, peak, longest, trim=cue != "griffe-down")
                sf.write(OUT / name, x, RATE, subtype="PCM_16")
                files.append(name)
                first = np.argmax(np.abs(x) > 0.3 * np.abs(x).max()) / RATE
            manifest[group][cue] = {"files": files, "gain": GAINS[cue]}
            print(f"{cue:14s} {count} files, last: {len(x) / RATE:.2f} s, 30% of the peak after {first * 1000:.0f} ms")
    room = ambience()
    room *= db(-34 - measure.lufs(room, SR))
    to_mp3(room, OUT / "room.mp3", 64)
    manifest["ambience"] = {"file": "room.mp3", "gain": 0.6, "loopStart": EDGE, "loopEnd": EDGE + 16.0}
    music, loop = bed()
    music *= db(-20 - measure.lufs(music, SR))
    to_mp3(music, OUT / "music.mp3", 128)
    manifest["music"] = {"file": "music.mp3", "gain": 0.5, "loopStart": EDGE, "loopEnd": EDGE + loop}
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2), "utf-8")
    size = sum(f.stat().st_size for f in OUT.iterdir())
    e, n = seconds(EDGE), seconds(loop)
    jump = np.abs(music[e] - music[e + n]).max()
    print(f"loop {loop:.1f} s, seam difference {jump:.5f}, total {size / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
