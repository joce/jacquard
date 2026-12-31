"""Bakes the acting of the weaver's legs: the channels of weaver_act and a cloth simulation of the trousers through time.

  uv run python loomlib/weaver_bake.py [take ...]      processor only, no Blender, no graphics card; about a minute a take

A take is baked with the running phase of its scene, at the speed of the film. If a scene is retimed, bake it again:
weaver.pose() notices and says so. Output: loomlib/assets/weaver/<take>.npz.

The cloth: points every 5 mm, moved in steps of half a millisecond (extended position based dynamics, one pass a step).
The numbers are those of a heavy fulled wool: weight, bending stiffness, friction; the hem is double and the side seams are
stiffer, the knee has been worn a little baggy. It touches the leg (measured against the very shape that is drawn) and itself."""
import math, sys, time
from pathlib import Path
import numpy as np
import numba as nb
if __name__ == "__main__" and "loomlib" not in sys.modules: sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
OUT = Path(__file__).resolve().parent / "assets" / "weaver"
SUB, RATE = 40, 48
CLOTH = dict(weight=.56, bend=9e-5, stretch=6000.0, shear=150.0, extra=1.035, bag=.040, worn=.024, crease=.88, hem=2.2, seam=2.0, friction=.6, own=.6, air=1.2, inner=.025, give=.004, thick=.0045, gap=.0048)


def takes():
    """name: (phase(t), first, last second, picks of the loop, legs)."""
    from loomlib import weaver_act as A
    n = A.NATURAL; out = {"one": (lambda t: t / n, 0.0, n, 1, "RL"), "loop": (lambda t: t / n, 0.0, 4 * n, 4, "RL")}
    from shots import s01, s05, s08, s11
    out["s01"] = (s01.loom_phase, s01.F1, s01.F2, 0, "RL"); out["s05"] = (s05.loom_phase, s05.FOOT, s05.c.dur, 0, "RL")
    T = s08.T
    out["s08a"] = (s08.loom_phase, T["pedal"], T["hooks"], 0, "R"); out["s08b"] = (s08.loom_phase, T["up"], T["weights"], 0, "R")
    C = s11.CUTS + [(s11.c.dur, "")]
    for (a, v), (b, _) in zip(C, C[1:]):
        if v in ("pedal", "foot"): out["s11" + v[0]] = (s11.loom_phase, a, b, 0, "RL" if v == "pedal" else "R")
    return out


SETTLE, LEAD = 1.2, 2.6                              # seconds: the cloth comes to rest on a still leg, then the leg gets into its swing


def channels(name):
    from loomlib import weaver_act as A
    f, a, b, loop, legs = takes()[name]; k = 1 / 24                                      # one picture more at both ends, for the shutter
    if loop: return A.act(f, 0.0, b, lead_in=8.0 * (2 if loop == 1 else 1), tail=1.0, repeat=loop, period=b, calm=0.0 if loop == 1 else 1.0), loop, legs
    return A.act(lambda t: f(min(max(t, a), b - 1e-4)), a, b, keep=LEAD + k, tail=k), 0, legs


# ---- the cloth ---------------------------------------------------------------------------------------------------
def pairs(M, N, dr, dc):
    r, c = np.mgrid[0:M - dr, 0:N]; i = r * N + c; j = (r + dr) * N + (c + dc) % N; return i, j, r, c


def _cloudy(M, N, z, seed):
    """years of wear: the cloth is a little longer here and shorter there, in patches of some centimetres; about -1..1."""
    r = np.random.default_rng(seed); a = np.arange(N) / N * 2 * math.pi; out = 0
    for _ in range(26): f, m, p = r.uniform(4, 26), r.integers(0, 9), r.uniform(0, 7); out = out + r.normal() * np.sin(2 * math.pi * f * z[:, None] + m * a + p)
    return out / 26 ** .5 * 1.2


CREASES = np.array([-.075, -.045, -.015, .015, .045, .075])       # heights about the knee


def _creases(z, a):
    """years of sitting: behind the knee the cloth has broken along the same lines every day. 0..1 on the lines, which rise a
    little towards the sides; and which way each fold goes (+ out, - in)."""
    from loomlib import weaver_geo as G
    b = np.abs((a + math.pi) % (2 * math.pi) - math.pi); back = np.clip((b - math.radians(70)) / math.radians(35), 0, 1); back = back * back * (3 - 2 * back)
    h = (z[:, None] - G.KNEE) / (1 - .35 * (1 - np.clip((b - math.radians(70)) / math.radians(110), 0, 1)))[None] + .006 * np.sin(a * 2 + 1)[None]; on = 0; way = 0
    for i, c in enumerate(CREASES): g = np.exp(-((h - c) / .0075) ** 2); on = np.maximum(on, g); way = way + (1 if i % 2 else -1) * np.exp(-((h - c) / .012) ** 2)
    return on * back, way * back


def constraints(P):
    """distance constraints (i, j, rest, softness) and bending triples (a, b, c, softness), in groups that share no point."""
    from loomlib import weaver_geo as G
    M, N = G.CV, G.CU; tube = G._tube(N, M).reshape(M, N, 3); z = tube[..., 2]; pat = tube.copy()
    a = np.arange(N) / N * 2 * math.pi; front = np.clip(np.cos(a), 0, 1) ** 2                       # 0 = towards the toes: the knee
    worn = _cloudy(M, N, z[:, 0], 5) * P["worn"]; low = np.clip((G.KNEE + .10 - z[:, :1]) / .12, 0, 1); grow = .012 + (P["extra"] - 1.012) * low + worn * (.35 + .65 * low) + P["bag"] * front * np.exp(-((z[:, :1] - G.KNEE) / .075) ** 2); dz = np.diff(z[:, 0])[:, None] * (1 + .5 * (grow[1:] + grow[:-1]))
    pat[1:, :, 2] = pat[0, :, 2] + np.cumsum(dz, 0); pat = pat.reshape(-1, 3); around = np.linalg.norm(np.diff(np.concatenate([tube, tube[:, :1]], 1), axis=1), axis=-1) * (1 + _cloudy(M, N, z[:, 0], 6) * P["worn"]); cell = around.mean(1); hz = float(np.diff(z[:, 0])[0])
    D = []; E = P["stretch"]
    for dr, dc, soft in ((0, 1, 0), (1, 0, 0), (1, 1, 1), (1, -1, 1)):
        i, j, r, c = pairs(M, N, dr, dc); up = np.linalg.norm(pat[i] - pat[j], axis=-1) if dc == 0 else None
        if dr == 0: L = around
        elif dc == 0: L = up
        else: L = np.sqrt(np.linalg.norm(pat[i] - pat[r * N + (c + dc) % N], axis=-1) ** 2 + (dz[r, c]) ** 2)
        w = cell[r]; k = (E * (hz / w if dr == 0 else w / hz)) if not soft else np.full(i.shape, P["shear"])
        g = (c % 2 if dr == 0 else r % 2)
        for q in (0, 1): m = g == q; D.append((i[m], j[m], L[m], 1 / k[m]))
    T = []
    seam = 1 + (P["seam"] - 1) * np.exp(-((np.abs(np.abs((a + math.pi) % (2 * math.pi) - math.pi) - math.pi / 2)) * .08 / .007) ** 2); hem = lambda r: np.where(r < 5, 6.0, 1.0)
    worn_ = _creases(z[:, 0], a)[0]
    for s in (1, 3):                                        # two lengths, so that the stiffness reaches long folds quickly
        B = P["bend"] / 2
        r, c = np.mgrid[0:M - 2 * s, 0:N]; i = r * N + c; k = B * hz * cell[r] / (s * hz) ** 4 * seam[c] * hem(r + s) ** .5 * (1 - P["crease"] * worn_[r + s, c]); g = (r // s) % 3 * 1
        T += [(i[m], i[m] + s * N, i[m] + 2 * s * N, 1 / k[m]) for q in range(3) for m in (g == q,)]
        r, c = np.mgrid[0:M, 0:N]; w = cell[r]; k = B * hz * w / (s * w) ** 4 * hem(r); g = (c // s) % 3; tail = c >= N - N % (3 * s); g = np.where(tail, 3 + (c - (N - N % (3 * s))), g) if N % (3 * s) else g
        T += [(( r * N + c)[m], (r * N + (c + s) % N)[m], (r * N + (c + 2 * s) % N)[m], 1 / k[m]) for q in range(g.max() + 1) for m in (g == q,)]
    mass = P["weight"] * hz * np.repeat(cell, N) * (1 + (P["hem"] - 1) * (np.arange(M * N) // N < 5))
    flat = lambda L: ([np.concatenate([q[k].ravel() for q in L]) for k in range(len(L[0]))], np.cumsum([0] + [q[0].size for q in L]))
    return flat(D), flat(T), mass


@nb.njit(fastmath=True, cache=True)
def _solve(x, x0, w, dt, di, dj, dl, da, dg, ta, tb, tc, tk, tg, bd, bt):
    for g in range(len(dg) - 1):
        for q in range(dg[g], dg[g + 1]):
            i, j = di[q], dj[q]; s = w[i] + w[j]
            if s == 0: continue
            d0, d1, d2 = x[i, 0] - x[j, 0], x[i, 1] - x[j, 1], x[i, 2] - x[j, 2]; L = math.sqrt(d0 * d0 + d1 * d1 + d2 * d2) + 1e-12; d0 /= L; d1 /= L; d2 /= L
            al = da[q] / dt / dt; ga = bd / dt; cd = d0 * (x[i, 0] - x0[i, 0] - x[j, 0] + x0[j, 0]) + d1 * (x[i, 1] - x0[i, 1] - x[j, 1] + x0[j, 1]) + d2 * (x[i, 2] - x0[i, 2] - x[j, 2] + x0[j, 2])
            la = -((L - dl[q]) + ga * cd) / ((1 + ga) * s + al)
            x[i, 0] += w[i] * la * d0; x[i, 1] += w[i] * la * d1; x[i, 2] += w[i] * la * d2; x[j, 0] -= w[j] * la * d0; x[j, 1] -= w[j] * la * d1; x[j, 2] -= w[j] * la * d2
    for g in range(len(tg) - 1):
        for q in range(tg[g], tg[g + 1]):
            a, b, c = ta[q], tb[q], tc[q]; s = w[a] + 4 * w[b] + w[c]
            if s == 0: continue
            al = tk[q] / dt / dt; ga = bt / dt; den = (1 + ga) * s + al
            for k in range(3):                      # the bending vector xa - 2 xb + xc: linear, so each component by itself
                C = x[a, k] - 2 * x[b, k] + x[c, k]; C0 = x0[a, k] - 2 * x0[b, k] + x0[c, k]; la = -(C + ga * (C - C0)) / den
                x[a, k] += w[a] * la; x[b, k] -= 2 * w[b] * la; x[c, k] += w[c] * la


@nb.njit(fastmath=True, cache=True)
def _near(x, N, r, cap):
    """pairs of points closer than r that are not neighbours in the cloth."""
    n = len(x); lo = np.array([x[:, 0].min(), x[:, 1].min(), x[:, 2].min()]); size = 1 << 16; head = np.full(size, -1, np.int32); nxt = np.empty(n, np.int32); cell = np.empty((n, 3), np.int32)
    for i in range(n):
        for k in range(3): cell[i, k] = int((x[i, k] - lo[k]) / r)
        h = (cell[i, 0] * 73856093 ^ cell[i, 1] * 19349663 ^ cell[i, 2] * 83492791) & (size - 1); nxt[i] = head[h]; head[h] = i
    out = np.empty((cap, 2), np.int32); m = 0
    for i in range(n):
        for a in range(-1, 2):
            for b in range(-1, 2):
                for c in range(-1, 2):
                    p, q, s = cell[i, 0] + a, cell[i, 1] + b, cell[i, 2] + c; j = head[(p * 73856093 ^ q * 19349663 ^ s * 83492791) & (size - 1)]
                    while j >= 0:
                        if j > i and cell[j, 0] == p and cell[j, 1] == q and cell[j, 2] == s:
                            dr = abs(i // N - j // N); dc = abs(i % N - j % N); dc = min(dc, N - dc)
                            if dr > 2 or dc > 2:
                                d = (x[i, 0] - x[j, 0]) ** 2 + (x[i, 1] - x[j, 1]) ** 2 + (x[i, 2] - x[j, 2]) ** 2
                                if d < r * r and m < cap: out[m, 0] = i; out[m, 1] = j; m += 1
                        j = nxt[j]
    return out[:m]


@nb.njit(fastmath=True, cache=True)
def _self(x, x0, w, P, gap, mu):
    for q in range(len(P)):
        i, j = P[q, 0], P[q, 1]; s = w[i] + w[j]
        if s == 0: continue
        d0, d1, d2 = x[i, 0] - x[j, 0], x[i, 1] - x[j, 1], x[i, 2] - x[j, 2]; L2 = d0 * d0 + d1 * d1 + d2 * d2
        if L2 >= gap * gap: continue
        L = math.sqrt(L2) + 1e-9; d0 /= L; d1 /= L; d2 /= L; p = min(.5 * (gap - L), .0004); la = p / s
        x[i, 0] += w[i] * la * d0; x[i, 1] += w[i] * la * d1; x[i, 2] += w[i] * la * d2; x[j, 0] -= w[j] * la * d0; x[j, 1] -= w[j] * la * d1; x[j, 2] -= w[j] * la * d2
        t0, t1, t2 = x[i, 0] - x0[i, 0] - x[j, 0] + x0[j, 0], x[i, 1] - x0[i, 1] - x[j, 1] + x0[j, 1], x[i, 2] - x0[i, 2] - x[j, 2] + x0[j, 2]; n = t0 * d0 + t1 * d1 + t2 * d2; t0 -= n * d0; t1 -= n * d1; t2 -= n * d2
        T = math.sqrt(t0 * t0 + t1 * t1 + t2 * t2) + 1e-12; f = min(1.0, mu * p / T) / s; x[i, 0] -= w[i] * f * t0; x[i, 1] -= w[i] * f * t1; x[i, 2] -= w[i] * f * t2; x[j, 0] += w[j] * f * t0; x[j, 1] += w[j] * f * t1; x[j, 2] += w[j] * f * t2


@nb.njit(fastmath=True, cache=True)
def _leg(x, s0, w, S, A, flip, flex, R, k0, dk, thick, mu, KN, BE, ANK):
    """keeps the cloth out of the leg, with friction against the moving skin. s0: where each point was on the straight leg."""
    r = 2 * BE / max(flex, 1e-5)
    for i in range(len(x)):
        a0, a1, a2 = x[i, 0] - A[0], x[i, 1] - A[1], x[i, 2] - A[2]
        px = (a0 * S[0, 0] + a1 * S[1, 0] + a2 * S[2, 0]) * flip; py = a0 * S[0, 1] + a1 * S[1, 1] + a2 * S[2, 1]; pz = a0 * S[0, 2] + a1 * S[1, 2] + a2 * S[2, 2] + ANK[2]
        y = py + r; z = pz - (KN - BE); an = 0.0 if z < 0 else min(max(math.atan2(z, max(y, 1e-6)), 0.0), flex); c, s = math.cos(an), math.sin(an)
        qy = y * c + z * s - r; qz = KN - BE + an * r - y * s + z * c                       # on the straight leg, y from the axis
        if w[i] > 0:
            u = (qz - ANK[2] - k0) / dk; u = min(max(u, 0.0), len(R) - 1.001); m = int(u); u -= m; rx = R[m, 0] * (1 - u) + R[m + 1, 0] * u; ry = R[m, 1] * (1 - u) + R[m + 1, 1] * u; cy = R[m, 2] * (1 - u) + R[m + 1, 2] * u
            e0, e1 = px / rx, (qy - cy) / ry; e = math.sqrt(e0 * e0 + e1 * e1) + 1e-9; g0, g1 = e0 / rx, e1 / ry; g = math.sqrt(g0 * g0 + g1 * g1) + 1e-9; dist = (e - 1) * e / g
            if dist < thick:
                pen = min(thick - dist, .0007); n0, n1 = g0 / g, g1 / g; hx, hy, hz = px + pen * n0, qy + pen * n1, qz; t0, t1, t2 = hx - s0[i, 0], hy - s0[i, 1], hz - s0[i, 2]; nn = t0 * n0 + t1 * n1; t0 -= nn * n0; t1 -= nn * n1
                T = math.sqrt(t0 * t0 + t1 * t1 + t2 * t2) + 1e-12; f = min(1.0, mu * pen / T); px, qy, qz = hx - f * t0, hy - f * t1, hz - f * t2
                an = min(max(qz - (KN - BE), 0.0), 2 * BE) / r; rest = qz - (KN - BE) - min(max(qz - (KN - BE), 0.0), 2 * BE); c, s = math.cos(an), math.sin(an)
                b1 = -r * (1 - c) + qy * c - rest * s; b2 = KN - BE + r * s + qy * s + rest * c - ANK[2]; b0 = px * flip
                for k in range(3): x[i, k] = A[k] + S[k, 0] * b0 + S[k, 1] * b1 + S[k, 2] * b2
        s0[i, 0] = px; s0[i, 1] = qy; s0[i, 2] = qz


@nb.njit(fastmath=True, cache=True)
def _begin(x, x0, v, w, dt, air):
    for i in range(len(x)):
        for k in range(3): x0[i, k] = x[i, k]
        if w[i] > 0:
            v[i, 2] -= 9.81 * dt
            for k in range(3): v[i, k] *= 1 - air * dt; x[i, k] += v[i, k] * dt


@nb.njit(fastmath=True, cache=True)
def _end(x, x0, v, u, w, dt, inner, N):
    n = len(x)
    for i in range(n):
        for k in range(3): u[i, k] = (x[i, k] - x0[i, k]) / dt
    for i in range(n):                          # friction between the fibres: neighbours share a little of their speed
        r, c = i // N, i % N; a = r * N + (c + 1) % N; b = r * N + (c - 1) % N; d = i + N if i + N < n else i; e = i - N if i >= N else i
        for k in range(3): v[i, k] = u[i, k] + inner * (u[a, k] + u[b, k] + u[d, k] + u[e, k] - 4 * u[i, k])


@nb.njit(fastmath=True, cache=True)
def _seat(x, x0, w, top, front, back, half, thick):
    """the working thigh lies on the seat of the bench (a box: its top, front and back edge, half its width). The other leg
    is nearly stretched and slides off its edge; the bench is never drawn together with the legs, so it is left out there."""
    for i in range(len(x)):
        if w[i] == 0 or abs(x[i, 0]) > half or x[i, 1] > front + thick or x[i, 1] < back or x[i, 2] > top + thick or x[i, 2] < top - .05: continue
        a, b = top + thick - x[i, 2], front + thick - x[i, 1]
        if b < a and x0[i, 2] < top: x[i, 1] += b
        else: x[i, 2] += a; x[i, 0] -= .5 * (x[i, 0] - x0[i, 0]); x[i, 1] -= .5 * (x[i, 1] - x0[i, 1])


def simulate(q, side, settle=SETTLE, P=CLOTH, show=print):
    """trousers on a leg that follows the channels q (48 a second). -> folds [n, CU * CV, 3] in the frame of the leg."""
    from loomlib import weaver_geo as G, weaver_act as A
    M, N = G.CV, G.CU; (D, dg), (T, tg), mass = constraints(P); D = [D[0].astype(np.int32), D[1].astype(np.int32), D[2], D[3]]; T = [T[0].astype(np.int32), T[1].astype(np.int32), T[2].astype(np.int32), T[3]]
    k = np.linspace(-.02, TOPK := .97, 400); rx, ry, cy = G._leg_radii(k); grow = .0045 * (1 - np.clip((k - .10) / .08, 0, 1)); R = np.stack([rx + grow, ry + grow, cy], 1); tube = G._tube(N, M); n = len(q["t"]); ch = np.stack([q[m] for m in A.NAMES] + [q["P"]], 1)
    def frame(t):                                    # the bones between two samples, by the same curve as in the pictures
        i = min(max(int(t), 0), n - 2); u = min(t - i, 1.0); w = np.array([-.5 * u + u * u - .5 * u ** 3, 1 - 2.5 * u * u + 1.5 * u ** 3, .5 * u + 2 * u * u - 1.5 * u ** 3, -.5 * u * u + .5 * u ** 3]); c = w @ ch[np.clip(np.arange(i - 1, i + 3), 0, n - 1)]
        return G.bones(side, *G.stance(c[-1], dict(zip(A.NAMES, c)))[side])
    flip, foot, shank, S, (An, _, flex) = frame(0.0); way = _creases(tube.reshape(M, N, 3)[:, 0, 2], np.arange(N) / N * 2 * math.pi)[1]; out_ = np.stack([np.sin(np.arange(N) / N * 2 * math.pi), np.cos(np.arange(N) / N * 2 * math.pi), np.zeros(N)], 1); x = shank(G.bend(tube + (way[..., None] * out_[None] * .008 * (P["crease"] > 0)).reshape(-1, 3), flex)); rng = np.random.default_rng(3); x += rng.normal(size=x.shape) * 2e-4; x0 = x.copy(); v = np.zeros_like(x); u = v.copy(); s0 = tube - (0, G.ANKLE[1], 0)
    pin = np.arange(M * N) >= (M - 3) * N; w = np.where(pin, 0, 1 / mass); dt = 1 / RATE / SUB; out = np.empty((n, M * N, 3)); st = int(settle * RATE); near = np.empty((0, 2), np.int32); c0 = time.time(); fl = float(flip[0]); stretch = 0
    for t in range(-st, n):
        if t > -st:
            for b in range(SUB):
                now = max(t - 1 + (b + 1) / SUB, 0.0)
                if now > 0: flip, foot, shank, S, (An, _, flex) = frame(now)
                _begin(x, x0, v, w, dt, P["air"] + (4.0 if t < -st // 2 else 0)); x[pin] = shank(G.bend(tube[pin], flex))
                if b % 5 == 0: near = _near(x, N, P["gap"] + .003, 600000)
                _solve(x, x0, w, dt, *D, dg, *T, tg, 2e-4, P["give"]); _self(x, x0, w, near, P["gap"], P["own"]); _self(x, x0, w, near, P["gap"], P["own"])
                _leg(x, s0, w, S, An, fl, flex, R, k[0], k[1] - k[0], P["thick"], P["friction"], G.KNEE, G.BEND, G.ANKLE)
                if side == "R": _seat(x, x0, w, .6175, -.81, -1.05, .36, P["thick"])
                _end(x, x0, v, u, w, dt, P["inner"], N)
            if not np.isfinite(x).all(): raise RuntimeError(f"the cloth blew up at {t}")
        if t >= 0: out[t] = G.turn(((x - shank(G.bend(tube, flex))) @ S) * flip, flex, -1)
        if t % 48 == 0: L = np.linalg.norm(x[D[0]] - x[D[1]], axis=1) / D[2]; show(f"[bake] {side} {t}/{n} {time.time() - c0:.0f}s, threads {np.quantile(L, .01):.3f}..{np.quantile(L, .99):.3f} of their length, {len(near)} close pairs, speed {np.abs(v).max():.2f} m/s", flush=True)
    return out


def pack(d, tol=.0003, most=90):
    """[n, m, 3] -> mean, basis, weights: a few hundred pictures of cloth are mixtures of a few dozen shapes."""
    n = len(d); x = d.reshape(n, -1); mean = x.mean(0); y = x - mean; w, U = np.linalg.eigh(y @ y.T); o = np.argsort(-w); U = U[:, o]; K = 8
    while True:
        c = U[:, :K]; B = c.T @ y; e = np.abs(c @ B - y)
        if K >= min(most, n - 1) or np.quantile(e, .9999) < tol: break
        K += 4
    sc = np.abs(B).max(1) / 32000; return dict(mean=np.round(mean * 1e5).astype(np.int16), basis=np.round(B / sc[:, None]).astype(np.int16), scale=sc.astype(np.float32), c=c.astype(np.float32)), K, float(e.max())


def bake(name, P=CLOTH):
    from loomlib import weaver_act as A
    q, loop, legs = channels(name); OUT.mkdir(parents=True, exist_ok=True); z = {}
    for side in legs:
        if loop:                                        # run in with the end of the loop, go once round, and most of a second more to join the ends
            N = int(round((q["t"][-1] - 1.0) * RATE)); run = int(round(LEAD * RATE)) if loop > 1 else 5 * N; idx = np.arange(-run, N + 3 * RATE // 4) % N
            d = simulate({k: (v[idx] if k != "P" else v[idx] + (np.arange(-run, N + 3 * RATE // 4) // N) * loop) for k, v in q.items()}, side, P=P)[run:]; m = len(d) - N; w = np.linspace(0, 1, m + 1)[1:, None, None]; w = w * w * (3 - 2 * w)      # what follows after a whole round fades into the beginning
            gap = np.abs(d[N:] - d[:m]).max(); d[:m] = d[N:] * (1 - w) + d[:m] * w; d = d[:N]; ch = np.stack([q[k][:N] for k in A.NAMES], 1); Ph = q["P"][:N]; t0 = 0.0; print(f"[bake] the ends of the loop differed by {gap * 1000:.1f} mm")
        else: o = int(round(LEAD * RATE)); d = simulate(q, side, P=P)[o:]; ch = np.stack([q[k][o:] for k in A.NAMES], 1); Ph = q["P"][o:]; t0 = float(q["t"][o])
        p, K, e = pack(d); z.update({f"{side}_{k}": v for k, v in p.items()}); print(f"[bake] {name} {side}: {len(d)} samples, {K} shapes, worst error {e * 1000:.2f} mm, largest fold {np.abs(d).max() * 1000:.0f} mm", flush=True)
    np.savez_compressed(OUT / f"{name}.npz", t0=t0, rate=RATE, loop=loop * A.NATURAL, P=Ph, ch=ch.astype(np.float32), **z)


if __name__ == "__main__":

    for n in sys.argv[1:] or takes(): bake(n)
