"""Joins picture, overlay and sound.

  uv run python edit.py [--quality draft] [--fps 24|12] [--size 960x540] [--shots s01,s02] [--out rough] [--jobs 10]
Writes renders/<out>.mp4, .srt and .chapters.txt, and audio/events.json (sound events from the real loom phases)."""
import argparse, importlib, json, math, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
FILM = Path(__file__).resolve().parent; sys.path.insert(0, str(FILM))
import imageio_ffmpeg, numpy as np
from shots.timing import Clock, FPS, shots, table, heavy

BEATS = [(.005, "treadle_down"), (.02, "griffe_up"), (.06, "hooks_tick"), (.085, "cylinder_out"), (.25, "catch_click"), (.38, "shuttle_throw"), (.55, "shuttle_catch"), (.60, "treadle_up"), (.75, "beat"), (.80, "cylinder_in"), (.83, "needles_push"), (.88, "hooks_drop"), (.90, "griffe_land")]
NEAR = {"s01": .8, "s02": .9, "s03": .6, "s04": .6, "s05": 1.0, "s06": .9, "s07": .9, "s08": .5, "s09": .5, "s10": .4, "s11": .7, "s12": .2}
SKIP = {"s05": {"shuttle_throw", "shuttle_catch", "beat"}, "s06": {"shuttle_throw", "shuttle_catch", "beat", "treadle_down", "treadle_up"}, "s07": {"shuttle_throw", "shuttle_catch", "beat"}, "s10": {"shuttle_throw", "shuttle_catch", "beat", "treadle_down", "treadle_up"}}


def events():
    out = []
    for sid in shots():
        c = Clock(sid); m = importlib.import_module("shots." + sid); t0 = c.f0 / FPS
        add = lambda t, typ, **k: out.append({"t": round(t0 + t, 4), "frame": c.f0 + round(t * FPS), "shot": sid, "type": typ, **{"gain": 1.0, "pan": 0.0, "speed": 1.0, "near": NEAR[sid], **k}})
        ph = m.loom_phase if sid != "s10" else (lambda t: m.S(t) + 60 if t >= m.TIES[1] else None)
        dt = 1 / 240; prev = ph(0)
        for i in range(1, int(c.dur / dt)):
            t = i * dt; p = ph(t)
            if p is None or prev is None: prev = p; continue
            if 0 < p - prev < .12:
                v = (p - prev) / dt
                for n in range(math.floor(prev), math.floor(p) + 1):
                    for b, typ in BEATS:
                        if prev < n + b <= p and typ not in SKIP.get(sid, ()) and not (sid == "s05" and typ.startswith(("cylinder", "catch", "needles")) and t < c.w(5, "now")):
                            k = {}
                            if typ in ("griffe_up", "hooks_drop", "hooks_tick"): k["hooks"] = {"s05": 1, "s02": 10, "s03": 12, "s09": 60}.get(sid, 140)
                            if typ == "shuttle_throw": k["dir"] = 1 if n % 2 == 0 else -1
                            if typ in ("shuttle_throw", "shuttle_catch"): k["pan"] = (-.5 if (n % 2 == 0) == (typ == "shuttle_throw") else .5)
                            add(t, typ, speed=round(min(2.5, v * 2.0), 3), **k)
            prev = p
        if sid == "s01": add(c.w(3, "works", end=True) + .55, "title")
        if sid == "s03":
            for x in m.PULLS:
                if m.DRAW < x < c.dur - .3: add(x + .1, "lingo_rattle", gain=.8)
        if sid == "s10":
            for k in range(50): add(m.group_start(k) + m.group_len(k), "punch", gain=1.0 if k == 0 else .55, pan=round(-.6 + 1.2 * k / 49, 2))
        if sid == "s12": add(m.TURN[0] + .1, "cloth_turn", dur=round(m.TURN[1] - m.TURN[0], 2)); [add(x, "lingo_rattle", gain=.25) for x in (2.6, 9.0)]; add(3.4, "ratchet", gain=.5); add(m.TABLE + .3, "card_fold", gain=.35, dur=1.2); add(c.dur - 10.5, "title", gain=.6)
        if sid == "s06":                                   # hooks and needles falling into their places
            for r in range(1, 9): add(m.STACK + .25 * abs(r - 3) + .8, "hooks_tick", gain=.6, hooks=1, pan=round(-.4 + .1 * r, 2))
            for q in range(2, 51): add(m.MARCH[0] + (q - 2) / 48 * (m.MARCH[1] - m.MARCH[0] - .9) + .75, "hooks_tick", gain=.35 + .006 * q, hooks=8, pan=round(-.3 + .012 * q, 2))
        if sid == "s04":
            add(c.w(2, "down"), "lingo_rattle", gain=.4); add(c.w(3, "hook"), "hooks_tick", gain=.5, hooks=1); add(c.w(2, "eye"), "lingo_rattle", gain=.25, dur=1.0); add(c.w(3, "drilled"), "lingo_rattle", gain=.2, dur=1.4)
    out.sort(key=lambda e: e["t"])
    (FILM / "audio" / "events.json").write_text(json.dumps({"fps": FPS, "events": out}, indent=0), "utf-8"); print(f"[edit] {len(out)} sound events")


def sound(wav):
    mix = FILM / "audio" / "mix.py"
    if mix.exists():
        r = subprocess.run(["uv", "run", "python", "audio/mix.py", "--events", "audio/events.json", "--out", str(wav)], cwd=FILM, capture_output=True, text=True)
        if r.returncode == 0 and wav.exists(): print("[edit] sound from audio/mix.py"); return
        print("[edit] mix.py failed, narration only:", (r.stderr or "")[-400:])
    import soundfile as sf
    a = np.zeros((int(table()["duration"] * 48000) + 48000, 2), np.float32)
    from scipy.signal import resample_poly
    for s in table()["shots"]:
        for l in s["lines"]:
            x, sr = sf.read(FILM / l["wav"], dtype="float32", always_2d=True)
            if sr != 48000: x = resample_poly(x, 48000 // math.gcd(sr, 48000), sr // math.gcd(sr, 48000), axis=0)
            i = int((l["filmStart"] - l.get("wavLead", 0)) * 48000); a[i:i + len(x)] += x[: len(a) - i]
    sf.write(wav, a[: int(table()["duration"] * 48000)], 48000); print("[edit] sound: narration only")


def titles(out):
    st = lambda x, s=",": f"{int(x//3600):02d}:{int(x//60%60):02d}:{int(x%60):02d}{s}{int(round(x%1*1000))%1000:03d}"; n = 0; L = []
    for s in table()["shots"]:
        for l in s["lines"]:
            for q in l["sentences"]:                       # long sentences are split near the middle, at a comma if there is one
                W = q["text"].split(); ws = [w for w in l["words"] if q["start"] - .01 <= w["start"] <= q["end"] + .01]; parts = [(0, len(W))]
                if len(q["text"]) > 84 and len(ws) >= len(W) - 1:
                    mid = min(range(3, len(W) - 2), key=lambda i: abs(i - len(W) / 2) - (3 if W[i - 1][-1] in ",.;" else 0)); parts = [(0, mid), (mid, len(W))]
                for a, b in parts:
                    t0 = ws[min(a, len(ws) - 1)]["filmStart"]; t1 = ws[min(b, len(ws)) - 1]["filmEnd"] + .25; n += 1; x = " ".join(W[a:b])
                    if len(x) > 42: i = min((i for i, ch in enumerate(x) if ch == " "), key=lambda i: abs(i - len(x) / 2)); x = x[:i] + "\n" + x[i + 1:]
                    L.append(f"{n}\n{st(t0)} --> {st(t1)}\n{x}\n")
    out.with_suffix(".srt").write_text("\n".join(L), "utf-8")
    out.with_suffix(".chapters.txt").write_text("\n".join(f"{int(s['start']//60)}:{int(s['start']%60):02d} {s['name']}" for s in table()["shots"]), "utf-8")


def one(a):
    from overlay.compose import frame
    sid, f, q, size = a; return frame(sid, f, q, size).array().tobytes()


def main():
    p = argparse.ArgumentParser(); p.add_argument("--quality", default="draft"); p.add_argument("--fps", type=int, default=24); p.add_argument("--size", default="960x540"); p.add_argument("--shots"); p.add_argument("--out", default="rough"); p.add_argument("--jobs", type=int, default=10); p.add_argument("--events", action="store_true"); p.add_argument("--crf", default="19")
    a = p.parse_args(); events()
    if a.events: return
    W, H = map(int, a.size.split("x")); sel = a.shots.split(",") if a.shots else shots(); out = FILM / "renders" / f"{a.out}.mp4"; wav = FILM / "renders" / f"{a.out}.wav"
    sound(wav); titles(out); k = FPS // a.fps
    jobs = [(s, f, a.quality, (W, H)) for s in sel for f in range(0, Clock(s).frames) if (Clock(s).f0 + f) % k == 0]
    t0 = Clock(sel[0]).f0 / FPS; dur = sum(Clock(s).frames for s in sel) / FPS
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(a.fps), "-i", "-", "-ss", f"{t0:.4f}", "-t", f"{dur:.4f}", "-i", str(wav),
           "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "medium", "-crf", a.crf, "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    with ProcessPoolExecutor(a.jobs) as ex:
        for i, b in enumerate(ex.map(one, jobs, chunksize=8)):
            ff.stdin.write(b)
            if i % 1000 == 0: print(f"[edit] {i}/{len(jobs)}", flush=True)
    ff.stdin.close(); print("[edit] wrote", out, "ffmpeg", ff.wait())


if __name__ == "__main__":
    main()
