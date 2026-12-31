"""Narration: script.json -> one wav per line + timing.json.

    uv run python audio/narrate.py                    Kokoro, the first voice in VOICES below
    uv run python audio/narrate.py --voice NAME --out DIR   another one, written to DIR for comparison
    uv run python audio/narrate.py --takes DIR        use DIR/s01_1.wav, s01_2.wav ... instead, where they exist
    ... --fit                                         keep the film as it is: every sentence starts where it starts in the
                                                      present timing.json, shots keep their length (after picture lock)

Pauses come from plan.json, pronunciation from lexicon.json. A line is spoken in one breath
by the model (so the melody of the voice runs through it), then cut at the sentence ends and
laid out again with the planned silences. A recording from elsewhere is cut the same way: its
words are found by lining it up with the Kokoro reading of the same line.
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

import numba as nb
import numpy as np
import soundfile as sf
from scipy.signal import butter, resample_poly, sosfiltfilt

sys.path.insert(0, str(Path(__file__).resolve().parent))
import measure
import pronounce

HERE = Path(__file__).resolve().parent
FILM = HERE.parent
RATE = 48000
# Chosen from 18 voices and blends by measurement (word errors of a speech recogniser, DNSMOS, pitch movement, sibilance).
VOICES = {
    "heart-emma-bella": {"blend": {"af_heart": 4, "bf_emma": 4, "af_bella": 2}, "speed": 0.88},
    "george-fable": {"blend": {"bm_george": 6, "bm_fable": 4}, "speed": 0.88},
}
PACE = 3.37  # syllables a second inside sentences (words of one syllable make words-a-minute misleading)
CACHE = FILM / "build/sound/pace.json"
LINE_LUFS = -20.0
EXTRA_WORDS = {"1804": 2, "1843": 2}  # spoken as three words each


# ---------------------------------------------------------------- sound helpers
def envelope_db(x: np.ndarray, sr: int, hop: float = 0.005) -> np.ndarray:
    n = int(sr * hop)
    m = len(x) // n
    e = np.sqrt((x[: m * n].reshape(m, n) ** 2).mean(1))
    e = np.sqrt(np.convolve(e**2, np.ones(3) / 3, "same"))
    return 20 * np.log10(e / (np.percentile(e, 98) + 1e-12) + 1e-9)


def speech_bounds(x: np.ndarray, sr: int, threshold: float = -42) -> tuple[float, float]:
    e = envelope_db(x, sr)
    on = np.flatnonzero(e > threshold)
    return (on[0] * 0.005, (on[-1] + 1) * 0.005) if len(on) else (0.0, len(x) / sr)


def cut(x: np.ndarray, sr: int, a: float, b: float, pre: float = 0.04, post: float = 0.12) -> tuple[np.ndarray, float]:
    """Audible part a..b with a little air and soft edges. Returns audio and the seconds of air before a."""
    i, j = max(0, int((a - pre) * sr)), min(len(x), int((b + post) * sr))
    y = x[i:j].copy()
    f1, f2 = min(len(y), int(min(0.02, pre + 0.005) * sr)), min(len(y), int(min(0.08, post + 0.01) * sr))
    y[:f1] *= np.sin(np.linspace(0, np.pi / 2, f1)) ** 2
    y[-f2:] *= np.cos(np.linspace(0, np.pi / 2, f2)) ** 2
    return y, a - i / sr


# ---------------------------------------------------------------- lining up a foreign recording
def _features(x: np.ndarray, sr: int, hop: float = 0.01) -> np.ndarray:
    y = resample_poly(x, 16000, sr) if sr != 16000 else x
    n, h = 400, int(16000 * hop)
    y = np.append(y[0], y[1:] - 0.95 * y[:-1])
    k = max(1, (len(y) - n) // h)
    spec = np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(y, n)[::h][:k] * np.hanning(n), 512)) ** 2
    mel = lambda f: 2595 * np.log10(1 + f / 700)
    pts = 700 * (10 ** (np.linspace(mel(80), mel(7600), 28) / 2595) - 1)
    f = np.fft.rfftfreq(512, 1 / 16000)
    bank = np.array([np.clip(np.minimum((f - a) / (b - a), (c - f) / (c - b)), 0, None) for a, b, c in zip(pts, pts[1:], pts[2:])])
    m = np.log(spec @ bank.T + 1e-8)
    c = m @ np.cos(np.pi * np.outer(np.arange(26) + 0.5, np.arange(13)) / 26)  # cepstrum: shape, not timbre
    level = np.clip((c[:, :1] - np.percentile(c[:, 0], 95)) / 26 / 8, -1.5, 0) * 3
    c = (c[:, 1:] - c[:, 1:].mean(0)) / (c[:, 1:].std(0) + 1e-6)
    speak = 1 + level / 4.5  # shapes of silence mean nothing
    d = np.gradient(c, axis=0)
    return np.hstack([c * speak, 1.5 * d * speak, 4 * level]).astype(np.float32)


@nb.njit(cache=True)
def _dtw(a, b):
    n, m = len(a), len(b)
    cost = np.full((n + 1, m + 1), np.inf, np.float32)
    move = np.zeros((n + 1, m + 1), np.int8)
    cost[0, 0] = 0
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            d = 0.0
            for k in range(a.shape[1]):
                d += (a[i - 1, k] - b[j - 1, k]) ** 2
            d = math.sqrt(d)
            x, y, z = cost[i - 1, j - 1] + d, cost[i - 1, j] + 0.7 * d, cost[i, j - 1] + 0.7 * d
            if x <= y and x <= z:
                cost[i, j], move[i, j] = x, 0
            elif y <= z:
                cost[i, j], move[i, j] = y, 1
            else:
                cost[i, j], move[i, j] = z, 2
    out = np.zeros(n)
    i, j = n, m
    while i > 0 and j > 0:
        out[i - 1] = j - 1
        if move[i, j] == 0:
            i -= 1; j -= 1
        elif move[i, j] == 1:
            i -= 1
        else:
            j -= 1
    return out


def align(ref: np.ndarray, ref_sr: int, spans: list, take: np.ndarray, sr: int, sents: list | None = None) -> list[tuple[float, float]]:
    ra, rb = speech_bounds(ref, ref_sr)
    ta, tb = speech_bounds(take, sr)
    f = _features(ref[int(ra * ref_sr): int(rb * ref_sr)], ref_sr)
    g = _features(take[int(ta * sr): int(tb * sr)], sr)
    path = _dtw(f, g)
    at = lambda t: ta + float(np.interp((t - ra) / 0.01, np.arange(len(path)), path)) * 0.01
    out = [[at(a), at(b)] for a, b in spans]
    # a sentence ends in a real silence of the recording: move each boundary into the nearest one
    quiet = np.concatenate([[0], (envelope_db(take, sr) < -42).astype(int), [0]])
    edge = np.flatnonzero(np.diff(quiet))
    runs = [(a * 0.005, b * 0.005) for a, b in zip(edge[::2], edge[1::2]) if (b - a) * 0.005 >= 0.09]
    floor = 0.0
    for (_, j), _next in zip(sents or [], (sents or [])[1:]):
        guess = (out[j - 1][1] + out[j][0]) / 2
        near = [r for r in runs if r[0] >= floor and r[0] - 0.7 < guess < r[1] + 0.7]
        if not near:
            continue
        a, b = min(near, key=lambda r: max(0.0, r[0] - guess, guess - r[1]) - 0.4 * min(r[1] - r[0], 0.8))
        floor = b
        for w in range(len(out)):
            if w < j:
                out[w] = [min(out[w][0], a - 0.03), min(out[w][1], a)]
            else:
                out[w] = [max(out[w][0], b), max(out[w][1], b + 0.03)]
    if out:  # nothing at either end may be lost
        out[0][0], out[-1][1] = min(out[0][0], ta), max(out[-1][1], tb)
    return [(a, max(b, a + 0.03)) for a, b in out]


# ---------------------------------------------------------------- one line
def sentences_of(words: list[dict]) -> list[tuple[int, int]]:
    out, a = [], 0
    for i, w in enumerate(words):
        if any(c in ".?!" for c in w["after"]) or i == len(words) - 1:
            out.append((a, i + 1))
            a = i + 1
    return out


def tighten(x: np.ndarray, sr: int, spans: list, sents: list) -> tuple[list, list]:
    """Word times that hug the sound, and the audible (start, end) of every sentence."""
    e = envelope_db(x, sr)
    loud = lambda a, b, thr: np.flatnonzero(e[max(0, int(a / 0.005)): max(1, int(b / 0.005))] > thr)
    bounds = []
    for k, (i, j) in enumerate(sents):
        lo = spans[i][0] - 0.12 if k == 0 else (spans[i - 1][1] + spans[i][0]) / 2
        hi = spans[j - 1][1] + 0.25 if k == len(sents) - 1 else (spans[j - 1][1] + spans[j][0]) / 2
        if k:  # start at the quietest place between the two sentences
            a, b = int(max(0, spans[i - 1][1] - 0.25) / 0.005), int((spans[i][0] + 0.1) / 0.005)
            lo = (a + int(np.argmin(np.convolve(e[a:b], np.ones(5) / 5, "same")))) * 0.005
            bounds[-1][1] = lo
        bounds.append([max(0.0, lo), min(len(x) / sr, hi)])
    fine = []
    for lo, hi in bounds:
        on = loud(lo, hi, -42)
        base = int(max(0.0, lo) / 0.005)
        fine.append(((base + on[0]) * 0.005, (base + on[-1] + 1) * 0.005) if len(on) else (lo, hi))
    words = []
    for k, (i, j) in enumerate(sents):
        for w in range(i, j):
            a, b = max(spans[w][0], fine[k][0]), min(spans[w][1], fine[k][1])
            if w == i:
                a = fine[k][0]
            on = loud(a, b, -32)
            if len(on):
                b = min(b, (int(a / 0.005) + on[-1] + 1) * 0.005 + 0.02)
            words.append((a, max(b, a + 0.04)))
    return words, fine


def syllables(words: list[dict]) -> int:
    return sum(c in "AIOQWYaiuɑɒɔəɛɜɪʊʌɐᵊ" for w in words for c in w["phonemes"].replace("ɪə", "ɪ").replace("Wə", "W").replace("Iə", "I"))


def pace_of(x: np.ndarray, spans: list, words: list[dict]) -> float:
    _, fine = tighten(x, 24000, spans, sentences_of(words))
    return syllables(words) / sum(b - a for a, b in fine)


def faster(y: np.ndarray, sr: int, ratio: float) -> np.ndarray:
    """Shorten speech without changing its pitch."""
    import imageio_ffmpeg
    raw = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-",
                          "-af", f"atempo={ratio:.4f}", "-f", "f32le", "-"], input=y.astype(np.float32).tobytes(), capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(float)


def lay_out(x: np.ndarray, sr: int, words: list[dict], spans: list, plan: dict, defaults: dict, slots: list | None = None, name: str = "") -> dict:
    sents = sentences_of(words)
    word_t, fine = tighten(x, sr, spans, sents)
    gaps = list(plan.get("gaps", []))
    gaps += [defaults["sentence"]] * (len(sents) - 1 - len(gaps))
    beat = plan.get("onset_every")
    parts, t, out_words, out_sents = [], 0.0, [], []
    # the air around a sentence stops in the middle of the silence next to it: else a scrap of the next word is heard twice
    middle = [0.0] + [max(b, (b + a) / 2) for (_, b), (a, _) in zip(fine, fine[1:])] + [len(x) / sr]
    for k, ((i, j), (a, b)) in enumerate(zip(sents, fine)):
        y, air = cut(x, sr, a, b, max(0.0, min(0.04, a - middle[k])), max(0.0, min(0.12, middle[k + 1] - b)))
        q = 1.0
        if slots:
            t, room, then = slots[k]
            q = max(1.0, (b - a) / room)
            if q == 1.0 and b - a < then:  # a little slower, so that the words stay near their place in the picture
                q = max(0.93, (b - a) / then)
            if q != 1.0:
                y, air = faster(y, sr, q), air / q
                if q > 1.10:
                    print(f"  {name} sentence {k + 1} is {100 * (q - 1):.0f}% too long for the picture and was sped up")
        parts.append((t, air, y))
        for w in range(i, j):
            out_words.append({"word": words[w]["word"], "start": t + (word_t[w][0] - a) / q, "end": t + (word_t[w][1] - a) / q})
        end = t + (b - a) / q
        out_sents.append({"text": " ".join(z["word"] + z["after"] for z in words[i:j]), "start": t, "end": end})
        t = k * beat + beat if beat else end + gaps[k] if k < len(sents) - 1 else end
    end = out_sents[-1]["end"]
    lead = 0.05
    audio = np.zeros(int((lead + end + 0.15) * sr) + 1)
    for at, air, y in parts:
        i = max(0, int((lead + at - air) * sr))
        audio[i: i + len(y)] += y[: len(audio) - i]
    return {"audio": audio, "lead": lead, "end": end, "words": out_words, "sentences": out_sents}


def polish(x: np.ndarray, sr: int) -> np.ndarray:
    """Remove rumble, set the loudness, keep peaks under -3 dB."""
    x = sosfiltfilt(butter(2, 65, "high", fs=sr, output="sos"), x)
    x *= 10 ** ((LINE_LUFS - measure.lufs(x, sr)) / 20)
    ceiling = 10 ** (-3 / 20)
    knee = ceiling * 0.7
    over = np.abs(x) > knee
    x[over] = np.sign(x[over]) * (knee + (ceiling - knee) * np.tanh((np.abs(x[over]) - knee) / (ceiling - knee)))
    return x


# ---------------------------------------------------------------- the whole film
def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--takes", type=Path, help="folder with other recordings, named by line id")
    ap.add_argument("--voice", choices=list(VOICES), default=next(iter(VOICES)))
    ap.add_argument("--out", type=Path, default=HERE, help="where narration/ and timing.json go")
    ap.add_argument("--fit", action="store_true", help="keep the shots and sentence starts of the present timing.json")
    ap.add_argument("--shots", help="with --fit: only these, as s01,s02; to do parts at the same time, each with its own --out")
    ap.add_argument("--moves", type=Path, help="with --fit: json {line: [seconds each sentence starts later, ...]} where a voice needs more room")
    args = ap.parse_args()
    old = {s["id"]: s for s in json.loads((HERE / "timing.json").read_text("utf-8"))["shots"]} if args.fit else {}
    for lid, by in (json.loads(args.moves.read_text("utf-8")) if args.moves else {}).items():
        line = next(l for s in old.values() for l in s["lines"] if l["id"] == lid)
        for k, d in enumerate(by):
            for e in ("start", "end"):
                line["sentences"][k][e] += d
        line["start"] = line["sentences"][0]["start"]
    from voice import SR, Voice

    script = json.loads((FILM / "script.json").read_text("utf-8"))
    plan = json.loads((HERE / "plan.json").read_text("utf-8"))
    voice = VOICES[args.voice]
    out = args.out / "narration"
    out.mkdir(exist_ok=True, parents=True)
    speaker = Voice()
    paces = json.loads(CACHE.read_text("utf-8")) if CACHE.exists() else {}
    fps = script["fps"]
    frame = lambda t: math.ceil(t * fps - 1e-6) / fps
    shots, film_t, spoken, talk = [], 0.0, 0, 0.0
    for shot in script["shots"]:
        if args.fit and args.shots and shot["id"] not in args.shots.split(","):
            film_t += old[shot["id"]]["duration"]
            continue
        sp = plan["shots"].get(shot["id"], {})
        t = sp.get("head", 1.0)
        lines = []
        for n, text in enumerate(shot["lines"], 1):
            lid = f"{shot['id']}_{n}"
            lp = (sp.get("lines", []) + [{}] * 99)[n - 1]
            words = pronounce.line_to_words(text, lid)
            count = sum(1 + EXTRA_WORDS.get(w["word"], 0) for w in words)
            speed = voice["speed"]
            if count > 8:  # the model hurries some lines and drags others: even that out, but not completely
                key = f"{args.voice} {speed} {pronounce.join(words)}"
                if key not in paces:
                    paces[key] = pace_of(*speaker.say(words, voice["blend"], speed), words)
                speed *= (PACE / paces[key]) ** 0.8
            speed = min(1.0, max(0.70, speed)) * lp.get("rate", 1.0)
            x, spans = speaker.say(words, voice["blend"], speed)
            source, sr = "kokoro", SR
            take = args.takes and next((p for p in (args.takes / f"{lid}{e}" for e in (".wav", ".flac", ".mp3", ".ogg")) if p.exists()), None)
            if take:
                y, sr = sf.read(take)
                y = y.mean(1) if y.ndim > 1 else y
                spans = align(x, SR, spans, y, sr, sentences_of(words))
                x, source = y, take.name
            if sr != RATE:
                x = resample_poly(x, RATE, sr)
            slots = None
            if args.fit:
                lines_then = old[shot["id"]]["lines"]
                then = lines_then[n - 1]
                t = then["start"]
                follow = lines_then[n]["start"] if n < len(lines_then) else old[shot["id"]]["duration"]
                starts = [z["start"] for z in then["sentences"]] + [follow]
                if len(starts) != len(sentences_of(words)) + 1:
                    sys.exit(f"{lid}: the text has other sentences than timing.json, --fit is not possible")
                slots = [(a - t, b - a - 0.15, z["end"] - z["start"]) for a, b, z in zip(starts, starts[1:], then["sentences"])]
            r = lay_out(x, RATE, words, spans, lp, plan["defaults"], slots, lid)
            wav = polish(r["audio"], RATE)
            sf.write(out / f"{lid}.wav", wav.astype(np.float32), RATE, subtype="PCM_16")
            last = n == len(shot["lines"])
            gaps = lp.get("gaps", [])
            k = len(r["sentences"])
            pause = sp.get("tail", 1.5) if last else gaps[k - 1] if len(gaps) >= k else plan["defaults"]["line"]
            move = lambda d: {**d, "start": round(t + d["start"], 3), "end": round(t + d["end"], 3),
                              "filmStart": round(film_t + t + d["start"], 3), "filmEnd": round(film_t + t + d["end"], 3)}
            line = move({"id": lid, "text": text, "wav": (out / f"{lid}.wav").resolve().relative_to(FILM).as_posix(), "start": 0.0, "end": r["end"]})
            line |= {"wavLead": r["lead"], "pauseAfter": round(pause, 3), "source": source,
                     "sentences": [move(s) for s in r["sentences"]], "words": [move(w) for w in r["words"]]}
            lines.append(line)
            spoken += count
            inside = sum(s["end"] - s["start"] for s in r["sentences"])
            line["syllablesPerSecond"] = round(syllables(words) / inside, 2)
            # words a minute as a listener counts them: with ordinary full stops, without the long pauses for the picture
            normal = inside + sum(min(0.5, b["start"] - a["end"]) for a, b in zip(r["sentences"], r["sentences"][1:]))
            line["wpm"], talk = round(60 * count / normal), talk + normal
            t += r["end"] + pause
        length = old[shot["id"]]["duration"] if args.fit else frame(t)
        shots.append({"id": shot["id"], "name": shot["name"], "start": round(film_t, 4), "end": round(film_t + length, 4),
                      "duration": round(length, 4), "startFrame": round(film_t * fps), "frames": round(length * fps), "lines": lines})
        film_t += length
    timing = {
        "_doc": "Seconds. start/end count from the start of the shot, filmStart/filmEnd from the start of the film. Shots start on whole frames. "
                "Play a wav wavLead seconds before the line's start. pauseAfter is silence after the line (the last one = tail of the shot).",
        "fps": fps, "voice": {"name": args.voice, **voice} if not args.takes else {"name": str(args.takes)}, "duration": round(film_t, 4), "frames": round(film_t * fps),
        "wordsPerMinute": round(60 * spoken / talk), "shots": shots}
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    if not args.shots:
        CACHE.write_text(json.dumps(paces, ensure_ascii=False, indent=0), "utf-8")
    (args.out / "timing.json").write_text(json.dumps(timing, indent=1, ensure_ascii=False), "utf-8")
    print(f"film {film_t:.1f} s = {film_t / 60:.2f} min, {spoken} words, {timing['wordsPerMinute']} wpm inside lines")
    for s in shots:
        print(s["id"], f"{s['start']:7.2f} {s['duration']:6.2f}", " ".join(f"{l['wpm']}/{l['syllablesPerSecond']}" for l in s["lines"]))


if __name__ == "__main__":
    main()
