"""
audio_codec.py -- Quantisation, packing, unpacking, and SQNR helpers
AI255TBD Edge AI, Module 2 ("The Doorbell's Ears")

Reusable across Missions 2, 3, 4, and 5. Matches doorbell_board_starter.ino:
  q    = clip(round(x / S * (2^(b-1) - 1)), -2^(b-1), 2^(b-1) - 1)
  xhat = q * S / (2^(b-1) - 1)
"""

import numpy as np

_FMT_SPEC = {
    "i16": (16, np.dtype("<i2")),
    "i8":  (8,  np.dtype(np.int8)),
    "f32": (32, np.dtype("<f4")),
}


def quantise(x: np.ndarray, fmt: str = "i16", scale: float = 1.0) -> tuple[np.ndarray, np.ndarray]:
    """Quantise float samples `x` into format `fmt` ('i16', 'i8', or 'f32') with full-scale `scale`.

    Returns:
        q    : integer array (or float32 for 'f32') ready for packing
        xhat : dequantised float32 reconstruction (what the board actually sees)
    """
    if fmt not in _FMT_SPEC:
        raise ValueError(f"Unsupported fmt '{fmt}'; choose from {list(_FMT_SPEC)}")
    if scale <= 0:
        raise ValueError("scale must be positive")

    x = np.asarray(x, dtype=np.float64)
    bits, dtype = _FMT_SPEC[fmt]

    if fmt == "f32":
        q = x.astype(dtype)
        return q, q.copy()

    qmax = (1 << (bits - 1)) - 1   # 32767 for i16, 127 for i8
    qmin = -(1 << (bits - 1))      # -32768 for i16, -128 for i8

    q = np.clip(np.round((x / scale) * qmax), qmin, qmax).astype(dtype)
    xhat = (q.astype(np.float64) * scale / qmax).astype(np.float32)
    return q, xhat


def pack(x: np.ndarray, fmt: str = "i16", scale: float = 1.0) -> bytes:
    """Quantise `x` and pack into little-endian bytes for board_link.Board.stream()."""
    q, _ = quantise(x, fmt=fmt, scale=scale)
    return q.tobytes()


def unpack(buf: bytes, fmt: str = "i16", scale: float = 1.0) -> np.ndarray:
    """Unpack raw bytes back into dequantised float32 samples."""
    if fmt not in _FMT_SPEC:
        raise ValueError(f"Unsupported fmt '{fmt}'; choose from {list(_FMT_SPEC)}")
    bits, dtype = _FMT_SPEC[fmt]
    q = np.frombuffer(buf, dtype=dtype)
    if fmt == "f32":
        return q.astype(np.float32).copy()
    qmax = (1 << (bits - 1)) - 1
    return (q.astype(np.float64) * scale / qmax).astype(np.float32)


def sqnr_db(x: np.ndarray, xhat: np.ndarray) -> float:
    """Signal-to-Quantisation-Noise Ratio in dB: 10 * log10(P_signal / P_error)."""
    x = np.asarray(x, dtype=np.float64)
    err = x - np.asarray(xhat, dtype=np.float64)
    p_sig = np.mean(x ** 2)
    p_err = np.mean(err ** 2)
    if p_err == 0:
        return float("inf")
    return float(10.0 * np.log10(p_sig / p_err))
