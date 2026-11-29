"""
mission5_cause.py -- Mission 5 Task 2: separate the causes of the laptop-vs-board difference
AI255TBD Edge AI, Module 2 ("The Doorbell's Ears")

The board's features differ from the laptop's float32 features for two possible reasons:
  A. Quantisation: the board only ever sees int16 samples, not the original float32 audio.
  B. Board arithmetic: float32 maths on the ESP32-S3 vs. float64 NumPy on the laptop.

To separate them, we run NumPy on the SAME quantised samples the board received:
  board vs NumPy(quantised)   -> cause B only (board arithmetic)
  NumPy(quantised) vs NumPy(float32 original) -> cause A only (quantisation)
  board vs NumPy(float32 original)            -> A + B (what Task 1 measured)

Needs no board: it uses the board features saved in team_16_dataset.npz.
    python mission5_cause.py
"""
import numpy as np

from team_audio import clip_list, get_clip
from audio_codec import quantise
from features_numpy import extract_features

TEAM = 16
FS, WIN, HOP, NFFT, MELS = 16000, 480, 320, 512, 40


def stats(name: str, d: np.ndarray) -> None:
    print(f"  {name:<44}: mean={np.mean(d):.8f} dB  worst={np.max(d):.6f} dB  rms={np.sqrt(np.mean(d**2)):.8f} dB")


def main():
    data = np.load("team_16_dataset.npz")
    board = data["features"].astype(np.float64)        # (7056, 40), computed ON THE BOARD
    first = data["first_sample"]                       # board's own index of each frame's first sample
    assert np.all(first % HOP == 0), "first_sample should be a multiple of hop"
    idx = first // HOP                                 # frame number in the continuous 144 s stream

    audio = np.concatenate([get_clip(TEAM, cid, fs=FS, antialias=True) for cid, _ in clip_list(TEAM)])
    _, xq = quantise(audio, fmt="i16", scale=1.0)      # exactly what the board dequantises to
    xq32 = xq.astype(np.float32)                       # the board stores samples as float32

    print("Computing NumPy features on the original float32 audio and on the quantised samples...")
    lap_orig = extract_features(audio, fs=FS, win=WIN, hop=HOP, nfft=NFFT, mels=MELS)[idx]
    lap_quant = extract_features(xq32, fs=FS, win=WIN, hop=HOP, nfft=NFFT, mels=MELS)[idx]

    d_total = np.abs(board - lap_orig)
    d_board_math = np.abs(board - lap_quant)
    d_quant = np.abs(lap_quant - lap_orig)

    print(f"\n=== Mission 5 Task 2: cause separation over {len(board):,} board frames ===")
    stats("Total: board vs laptop float32 (A+B)", d_total)
    stats("Cause B: board vs NumPy on SAME quantised", d_board_math)
    stats("Cause A: NumPy quantised vs NumPy float32", d_quant)
    share = 100.0 * np.mean(d_quant) / np.mean(d_total)
    print(f"\n  Quantisation explains {share:.2f}% of the mean total difference;")
    print(f"  board arithmetic stays {0.05 / np.max(d_board_math):,.0f}x inside the 0.05 dB limit.")


if __name__ == "__main__":
    main()
