"""The film's sound: narration on top, score and loom beneath it. 48 kHz stereo, -16 LUFS, true peak under -1 dB.

    uv run python audio/mix.py --events audio/events.json --out renders/mix.wav [--stems]
    --timing build/sound/fit/timing.json   try another narration without touching the real one

events.json: {"events": [{"t": 12.3, "type": "beat", "gain": 1, "pan": 0, "speed": 1, "near": 0.5, "dur": s?, "hooks": n?, "dir": 1?}]}
t = film seconds. speed < 1 = slow motion: longer and lower. near = how close the camera is: level, brightness, less room.
A missing or empty file is fine. {"t", "type": "pick", "pick_seconds": 1.7} plays a whole pick.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.ndimage import maximum_filter1d, minimum_filter1d, uniform_filter1d
from scipy.signal import resample_poly

sys.path.insert(0, str(Path(__file__).resolve().parent))
import measure
import sfx
from dsp import SR, add, band, db, fade, pan, reverb, seconds

HERE = Path(__file__).resolve().parent
FILM = HERE.parent
WORK = FILM / "build/sound"

TARGET, CEILING = -16.0, -1.3
MUSIC_UNDER, LOOM_UNDER = 15.0, 12.0  # LU the voice stands above them
VARIANTS = 6

# type: (maker, natural length in seconds or None, level). Makers with a length can be stretched properly.
MAKERS = {
    "treadle_down": (lambda r, d, h: sfx.treadle_down(r, d), 0.50, 0.8),
    "treadle_up": (lambda r, d, h: sfx.treadle_up(r, d), 0.50, 0.8),
    "griffe_up": (lambda r, d, h: sfx.griffe_slide(r, d), 0.50, 0.9),
    "griffe_land": (lambda r, d, h: sfx.griffe_land(r), None, 0.8),
    "hooks_tick": (lambda r, d, h: sfx.hooks_tick(r, h), None, 0.8),
    "hooks_drop": (lambda r, d, h: sfx.hooks_drop(r, h), None, 0.9),
    "cylinder_out": (lambda r, d, h: sfx.cylinder_out(r, d), 0.20, 0.9),
    "catch_click": (lambda r, d, h: sfx.catch_click(r), None, 0.75),
    "cylinder_in": (lambda r, d, h: sfx.card_press(r, h), None, 0.9),
    "needles_push": (lambda r, d, h: 0.6 * sfx.card_press(r, max(1, h // 2)), None, 0.7),
    "shuttle_throw": (lambda r, d, h: sfx.shuttle_run(r, d, land=False), 0.29, 1.1),
    "shuttle_catch": (lambda r, d, h: sfx.shuttle_catch(r), None, 0.85),
    "beat": (lambda r, d, h: sfx.beat(r), None, 1.0),
    "lingo_rattle": (lambda r, d, h: sfx.lingo_rattle(r, d), 0.70, 0.8),
    "card_fold": (lambda r, d, h: sfx.card_fold(r, 7, d), 0.45, 0.9),
    "ratchet": (lambda r, d, h: sfx.ratchet(r), None, 0.8),
    "punch": (lambda r, d, h: sfx.punch(r), None, 0.8),
    "cloth_turn": (lambda r, d, h: sfx.cloth_turn(r, d), 1.80, 1.0),
}
ALIAS = {"treadle": "treadle_down", "griffe-up": "griffe_up", "cylinder-turn": "catch_click", "shuttle": "shuttle_throw",
         "griffe-down": "hooks_drop", "card-press": "cylinder_in"}


@lru_cache(None)
def one(kind: str, variant: int, dur: float | None, hooks: int, lower: float) -> np.ndarray:
    make, natural, level = MAKERS[kind]
    rng = np.random.default_rng(abs(hash_text(kind)) % 10000 * 100 + variant)
    x = make(rng, dur or natural or 0.0, hooks) * level
    if lower < 0.98:  # slow motion: the same blow, on a bigger, slower thing
        up = 40
        x = resample_poly(x, up, max(1, round(up * lower)))
    return x


def hash_text(s: str) -> int:
    return sum((i + 1) * ord(c) for i, c in enumerate(s))


def loom(events: list[dict], length: float) -> np.ndarray:
    n = seconds(length + 3)
    dry, send = np.zeros((n, 2)), np.zeros((n, 2))
    rng = np.random.default_rng(1804)
    last: dict[str, int] = {}
    skipped: Counter = Counter()
    for e in sorted(events, key=lambda e: e.get("t", e.get("time", 0))):
        t, kind = e.get("t", e.get("time", 0.0)), e.get("type", e.get("cue", ""))
        kind = ALIAS.get(kind, kind)
        gain, where, near = float(e.get("gain", 1)), float(e.get("pan", 0)), float(np.clip(e.get("near", 0.5), 0, 1))
        speed = float(np.clip(e.get("speed", 1) or 1, 0.05, 4))
        if kind == "pick":
            x = sfx.render_pick(float(e.get("pick_seconds", 1.7)), int(e.get("hooks", 200)), direction=int(e.get("dir", 1)), seed=int(t * 1000), wet=0.0)
            add(dry, x, t, gain * 0.6); add(send, x, t, gain * 0.25)
            continue
        if kind not in MAKERS:
            if kind != "title":
                skipped[kind] += 1
            continue
        v = int(rng.integers(VARIANTS))
        if v == last.get(kind):
            v = (v + 1) % VARIANTS
        last[kind] = v
        natural = MAKERS[kind][1]
        dur = e.get("dur") or (natural / speed if natural else None)
        dur = round(float(np.clip(dur, 0.04, 4.0)), 2) if dur else None
        lower = 1.0 if natural and speed > 0.5 else round(float(np.clip(speed, 0.1, 1.0)) ** 0.3, 2)
        x = one(kind, v, dur, int(e.get("hooks", 200)), lower) * db(rng.normal(0, 1.0))
        if near < 0.45:  # far away: the air and the room take the edge off
            x = band(x, None, 2500 + 16000 * near, 1)
        path = where
        if kind == "shuttle_throw" and "dir" in e:
            run = len(x) / SR
            path = np.interp(np.arange(len(x)) / SR, [0, min(run, dur)], [-0.7, 0.7]) * int(np.sign(e["dir"]) or 1) * (0.4 + 0.6 * near)
        y = pan(x, path)
        add(dry, y, t, gain * db(-13 + 13 * near))
        add(send, y, t, gain * db(-15 + 5 * near))
    if skipped:
        print("unknown event types, left out:", dict(skipped))
    wet = reverb(send, "workshop")[:n] if events else send
    return (dry + wet)[: seconds(length)]


def de_ess(v: np.ndarray, threshold: float = -30.0, ratio: float = 3.0) -> np.ndarray:
    """Turn down the hiss of s and sh when it stands out, and nothing else."""
    high = v - band(v, None, 5000, 2, zero_phase=True)
    e = uniform_filter1d(high**2, seconds(0.006))
    e = maximum_filter1d(10 * np.log10(e + 1e-12), seconds(0.012))
    g = np.minimum(0, (threshold - e) * (1 - 1 / ratio))
    g = uniform_filter1d(g, seconds(0.012))
    return v - high + high * db(1) ** g


def narration(timing: dict) -> np.ndarray:
    v = np.zeros(seconds(timing["duration"]))
    for shot in timing["shots"]:
        for line in shot["lines"]:
            x, sr = sf.read(FILM / line["wav"])
            x = x.mean(1) if x.ndim > 1 else x
            if sr != SR:
                x = resample_poly(x, SR, sr)
            add(v, x, line["filmStart"] - line["wavLead"])
    v = de_ess(v)
    v = v - 0.35 * band(v, 8500, None, 1)
    presence = band(v, 2000, 5000, 1)
    low = band(v, None, 240, 1)
    return v + 0.12 * presence + 0.08 * low


HOP = 0.05


def talking(timing: dict, n: int) -> np.ndarray:
    """1 while a sentence is spoken (per HOP), opening early and closing gently; short pauses do not reopen the music."""
    on = np.zeros(n)
    spans = [(s["filmStart"], s["filmEnd"]) for shot in timing["shots"] for line in shot["lines"] for s in line["sentences"]]
    for a, b in spans:
        on[max(0, int((a - 0.12) / HOP)): int((b + 0.10) / HOP) + 1] = 1
    k = int(1.3 / HOP)
    closed = minimum_filter1d(maximum_filter1d(on, k), k)
    return np.maximum(on, closed)


def under(bed: np.ndarray, voice_level: float, gap: float, speech: np.ndarray, open_in: float, ratio: float, memory: float,
          free: list[tuple[float, float]] = ()) -> np.ndarray:
    """Gain in dB per HOP that puts the bed under the voice while somebody speaks.

    Loudness above (voice - gap) is reduced by `ratio`, so loud music stays a little louder than soft music and the
    score keeps its shape. `memory` seconds of loudness are averaged, so single notes are not flattened. free: moments
    that belong to the music, where it opens at once.
    """
    level = measure.loudness_blocks(bed, SR, 0.4, HOP)
    level = np.concatenate([np.full(4, level[0]), level, np.full(max(0, len(speech) - len(level) - 4), level[-1])])[: len(speech)]
    power = uniform_filter1d(10 ** (level / 10), max(1, int(memory / HOP)))
    level = 10 * np.log10(maximum_filter1d(power, int(0.6 / HOP)) + 1e-12)
    want = np.where(speech > 0, np.minimum(0, voice_level - gap - level) * ratio, 0.0)
    ahead = int(0.35 / HOP)
    want = np.array([want[i: i + ahead + 1].min() for i in range(len(want))])  # closes before the first word
    quick = np.zeros(len(want), bool)
    for t0, t1 in free:
        want[int(t0 / HOP): int(t1 / HOP)] = 0
        quick[int(t0 / HOP) - 1: int((t0 + 1) / HOP)] = True
    out, g = np.zeros_like(want), want[0]
    for i, w in enumerate(want):
        g += (w - g) * (1 - np.exp(-HOP / (0.12 if w < g else 0.06 if quick[i] else open_in)))
        out[i] = g
    return out


def curve(per_hop: np.ndarray, n: int) -> np.ndarray:
    return np.interp(np.arange(n) / SR, np.arange(len(per_hop)) * HOP, per_hop)


def limiter(x: np.ndarray, ceiling_db: float) -> np.ndarray:
    """Look-ahead limiter on the 4x oversampled peak."""
    c = db(ceiling_db)
    peak = np.zeros(len(x))
    for ch in range(x.shape[1]):
        up = np.abs(resample_poly(x[:, ch], 4, 1))[: 4 * len(x)].reshape(-1, 4).max(1)
        peak = np.maximum(peak, up)
    need = np.minimum(1, c / np.maximum(peak, 1e-9))
    w = seconds(0.004)
    g = uniform_filter1d(minimum_filter1d(need, 2 * w + 1), w)
    slow = g.copy()  # release about 80 ms
    k = np.exp(-1 / (0.08 * SR / 16))
    blocks = np.minimum.reduceat(g, np.arange(0, len(g), 16))
    for i in range(1, len(blocks)):
        blocks[i] = min(blocks[i], 1 - (1 - blocks[i - 1]) * k)
    slow = np.minimum(g, np.interp(np.arange(len(g)), np.arange(len(blocks)) * 16 + 8, blocks))
    return x * uniform_filter1d(slow, w // 2)[:, None]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", type=Path, default=HERE / "events.json")
    ap.add_argument("--out", type=Path, default=FILM / "renders/mix.wav")
    ap.add_argument("--timing", type=Path, default=HERE / "timing.json", help="another narration, to try it")
    ap.add_argument("--stems", action="store_true", help="also write voice, music and loom as separate files")
    args = ap.parse_args()
    timing = json.loads(args.timing.read_text("utf-8"))
    length = timing["duration"]
    n = seconds(length)

    music_file = WORK / "score.wav"
    newest = max((HERE / f).stat().st_mtime for f in ("timing.json", "score.py", "instruments.py", "dsp.py"))
    if not music_file.exists() or music_file.stat().st_mtime < newest:
        print("rendering the score, about a minute")
        subprocess.run([sys.executable, str(HERE / "score.py")], check=True)
    music = sf.read(music_file)[0]
    music = np.pad(music, ((0, max(0, n - len(music))), (0, 0)))[:n]

    events = []
    if args.events.exists():
        data = json.loads(args.events.read_text("utf-8") or "{}")
        events = data.get("events", []) if isinstance(data, dict) else data
    voice = narration(timing)
    machine = loom(events, length) * db(-5)
    air = sfx.room_tone(length, np.random.default_rng(7))
    air = fade(air, 1.5, 2.0)

    speech = talking(timing, int(length / HOP) + 2)
    voice_level = measure.lufs(voice, SR)
    marks = json.loads((HERE / "music.json").read_text("utf-8"))["bars"]
    free = [(m["t"] - 0.12, m["t"] + m["seconds"]) for m in marks if m["what"] in ("title", "the single push", "reveal")]
    gm = under(music, voice_level, MUSIC_UNDER, speech, 0.45, 0.72, 4.0, free)
    gl = under(machine, voice_level, LOOM_UNDER, speech, 0.25, 0.8, 0.8) if events else np.zeros_like(speech)
    # while the voice speaks, the music also makes room where consonants live
    open_ = curve(uniform_filter1d(speech, 9), n)[:, None]
    music = music * db(1) ** curve(gm, n)[:, None]
    music = music - 0.42 * open_ * band(music, 1100, 4200, 1)
    machine = machine * db(1) ** curve(gl, n)[:, None]
    voice2 = np.stack([voice, voice], 1)
    voice2 += 0.05 * reverb(voice, "workshop")[:n]
    bed = music + machine + air
    x = voice2 + bed
    x = band(x, 28, None, 2)
    for _ in range(4):
        x *= db(TARGET - measure.lufs(x, SR))
        x = limiter(x, CEILING)
        if abs(measure.lufs(x, SR) - TARGET) < 0.1:
            break
    x = fade(x, 0.01, 0.6)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    sf.write(args.out, x.astype(np.float32), SR, subtype="PCM_24")
    if args.stems:
        for name, y in (("voice", voice2), ("music", music), ("loom", machine + air)):
            sf.write(args.out.with_name(f"{args.out.stem}_{name}.wav"), y.astype(np.float32), SR, subtype="PCM_24")

    lv, lb = measure.loudness_blocks(voice2, SR), measure.loudness_blocks(bed, SR)
    spoken = lv > voice_level - 8
    gap = (lv - lb)[spoken]
    print(f"{length:.1f} s, {len(events)} events. {measure.lufs(x, SR):.1f} LUFS, true peak {measure.true_peak(x):.1f} dBTP")
    print(f"voice above everything else while speaking: median {np.median(gap):.1f} LU, worst 1% {np.percentile(gap, 1):.1f} LU")


if __name__ == "__main__":
    main()
