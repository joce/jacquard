"""Kokoro with word timings.

The released model computes how long every phoneme lasts and throws it away. A protobuf
file can be extended by appending to it, so we append one node and one output to the graph
and get exact durations back, with no extra dependency.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import onnxruntime as ort

FILM = Path(__file__).resolve().parents[1]
MODEL, VOICES = FILM / "models/kokoro-v1.0.onnx", FILM / "models/voices-v1.0.bin"
SR = 24000


def _varint(n: int) -> bytes:
    out = b""
    while True:
        b, n = n & 127, n >> 7
        out += bytes([b | 128 if n else b])
        if not n:
            return out


def _field(num: int, payload: bytes) -> bytes:
    return _varint(num << 3 | 2) + _varint(len(payload)) + payload


def timed_session() -> ort.InferenceSession:
    cast_to_int64 = _field(5, _field(1, b"to") + _varint(3 << 3) + _varint(7) + _varint(20 << 3) + _varint(2))
    node = (_field(1, b"/encoder/Clip_output_0") + _field(2, b"duration") + _field(3, b"narration_durations")
            + _field(4, b"Cast") + cast_to_int64)
    output = _field(1, b"duration") + _field(2, _field(1, _varint(1 << 3) + _varint(7)))  # int64, shape left open
    extra = _field(7, _field(1, node) + _field(12, output))
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 8
    opts.log_severity_level = 3
    s = ort.InferenceSession(MODEL.read_bytes() + extra, opts, providers=["CPUExecutionProvider"])
    s._model_path = str(MODEL)
    return s


class Voice:
    def __init__(self) -> None:
        from kokoro_onnx import Kokoro
        self.k = Kokoro.from_session(timed_session(), str(VOICES))
        assert self.k.has_timings
        self.vocab = self.k.tokenizer.vocab

    def style(self, blend: dict[str, float]) -> np.ndarray:
        total = sum(blend.values())
        return sum(self.k.voices[v] * (w / total) for v, w in blend.items()).astype(np.float32)

    def say(self, words: list[dict], blend: dict[str, float], speed: float) -> tuple[np.ndarray, list[tuple[float, float]]]:
        """Audio, and (start, end) seconds of every word, punctuation not included."""
        tokens: list[int] = []
        spans = []
        for i, w in enumerate(words):
            if i:
                tokens.append(self.vocab[" "])
            a = len(tokens)
            tokens += [self.vocab[c] for c in w["phonemes"]]
            spans.append((a, len(tokens)))
            tokens += [self.vocab[c] for c in w["after"]]
        voice = self.style(blend)
        audio, dur = self.k._infer(tokens, self.k._style_for(voice, len(tokens)), speed)
        dur = np.asarray(dur).ravel()
        edges = np.concatenate([[0], np.cumsum(dur)]) * (len(audio) / dur.sum() / SR)
        edges = edges[1:]  # drop the pad token
        return audio.astype(np.float64), [(float(edges[a]), float(edges[b])) for a, b in spans]
