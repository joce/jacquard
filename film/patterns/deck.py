"""Deck files (docs/SPEC.md) and the checker for cloth that would hold."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from binding import longest_floats, runs, tie_order  # noqa: E402

DECKS = Path(__file__).resolve().parents[2] / "shared" / "decks"
GOLD, BLUE = "#E3A93B", "#1D3E73"


def encode(row: np.ndarray) -> str:
    return np.packbits(np.asarray(row, dtype=np.uint8)).tobytes().hex()


def write_deck(slug, name, about, holes, tie="straight", repeats=3, warp=GOLD,
               shuttles=(("Raymond blue", BLUE),), shuttle=None) -> Path:
    holes = np.asarray(holes, dtype=np.uint8)
    picks, hooks = holes.shape
    assert hooks % 8 == 0 and hooks <= 400, hooks
    ends = hooks * repeats if tie == "straight" else repeats * (2 * hooks - 2) + 1
    assert ends <= 2401, ends
    cards = []
    for p in range(picks):
        c = {"holes": encode(holes[p])}
        if shuttle is not None and shuttle[p]:
            c["shuttle"] = int(shuttle[p])
        cards.append(c)
    head = {"format": "jacquard-deck", "version": 1, "name": name, "about": about,
            "columns": hooks // 8, "tie": tie, "repeats": repeats, "warp": warp,
            "shuttles": [{"name": n, "color": c} for n, c in shuttles]}
    txt = json.dumps(head, ensure_ascii=False)[:-1] + ', "cards": [\n' + \
        ",\n".join(json.dumps(c, separators=(",", ":")) for c in cards) + "\n]}\n"
    DECKS.mkdir(parents=True, exist_ok=True)
    f = DECKS / f"{slug}.deck.json"
    f.write_text(txt, encoding="utf-8", newline="\n")
    return f


def read_deck(path) -> tuple[dict, np.ndarray]:
    p = Path(path)
    if not p.exists():
        p = DECKS / f"{path}.deck.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    raw = np.array([list(bytes.fromhex(c["holes"])) for c in d["cards"]], dtype=np.uint8)
    assert raw.shape[1] == d["columns"], "hex length does not match columns"
    return d, np.unpackbits(raw, axis=1)


def write_index(order: list[str]) -> Path:
    """Deck list for the app, in showing order; decks not named come last."""
    have = {f.name.replace(".deck.json", ""): f for f in sorted(DECKS.glob("*.deck.json"))}
    slugs = [s for s in order if s in have] + [s for s in have if s not in order]
    out = []
    for s in slugs:
        d = json.loads(have[s].read_text(encoding="utf-8"))
        out.append({"file": have[s].name, "name": d["name"], "about": d["about"],
                    "cards": len(d["cards"]), "columns": d["columns"]})
    f = DECKS / "index.json"
    f.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return f


def check(path, limit=9, edge_limit=11) -> tuple[bool, str]:
    """Floats on both faces, joined across the card loop and the repeats."""
    d, h = read_deck(path)
    f = longest_floats(h, d["tie"])
    over = 0
    for line in list(h.T) + list(h[:, tie_order(h.shape[1], d["tie"])]):
        over += sum(1 for _, l in runs(line) if l > limit)
    full = int((h.min(0) == h.max(0)).sum()), int((h.min(1) == h.max(1)).sum())
    ok = max(f.values()) <= edge_limit and over == 0 and full == (0, 0)
    ok &= all(0 <= c.get("shuttle", 0) < len(d["shuttles"]) for c in d["cards"])
    lift = h.mean()
    return ok, (f"{'ok  ' if ok else 'FAIL'} {Path(path).name.replace('.deck.json',''):20s} "
                f"{h.shape[1]:3d} hooks x {h.shape[0]:4d} cards  {d['tie']:8s} x{d['repeats']}  "
                f"longest: warp {f['warp_up']}/{f['warp_down']} weft {f['weft_up']}/{f['weft_down']} (up/under)  "
                f"over {limit}: {over}  constant hooks/cards: {full[0]}/{full[1]}  lifted {lift:.0%}")


if __name__ == "__main__":
    files = [Path(a) for a in sys.argv[1:]] or sorted(DECKS.glob("*.deck.json"))
    good = True
    for f in files:
        ok, msg = check(f)
        good &= ok
        print(msg)
    sys.exit(0 if good else 1)
