"""
mission2_signal.py -- Mission 2 Part A: Aliasing spectra and quantisation SQNR
AI255TBD Edge AI, Module 2 ("The Doorbell's Ears")

Runs entirely on the laptop (no board needed) for Team 16:
  1. Verifies pack()/unpack() round-trip against quantise().
  2. Plots spectra of a silence clip at 48 kHz, 8 kHz (no filter), and 8 kHz (antialias=True)
     -> saves mission2_aliasing.png and prints the exact whine + aliased peak frequencies.
  3. Measures SQNR (and clipping %) for int16 and int8 across multiple scales S on a word
     clip and a silence clip.

Usage:
    python mission2_signal.py
"""

import numpy as np
import matplotlib.pyplot as plt

from team_audio import clip_list, get_clip
from audio_codec import quantise, pack, unpack, sqnr_db

TEAM = 16


def spectrum_db(x: np.ndarray, fs: int) -> tuple[np.ndarray, np.ndarray]:
    """Return (freqs_hz, magnitude_db) using a Hann-windowed one-sided rFFT."""
    w = np.hanning(len(x))
    # Normalize by sum(w)/2 so a sine wave of amplitude A peaks near 20*log10(A)
    X = np.fft.rfft(x * w)
    mag = (2.0 / np.sum(w)) * np.abs(X)
    freqs = np.fft.rfftfreq(len(x), d=1.0 / fs)
    db = 20.0 * np.log10(np.maximum(mag, 1e-12))
    return freqs, db


def find_peak_hz(freqs: np.ndarray, db: np.ndarray, f_min: float, f_max: float) -> tuple[float, float]:
    """Find the strongest spectral peak within [f_min, f_max] Hz."""
    mask = (freqs >= f_min) & (freqs <= f_max)
    idx = np.argmax(db[mask])
    return float(freqs[mask][idx]), float(db[mask][idx])


def main():
    clips = clip_list(TEAM)
    # Pick first "on" clip (id=0) and first "_silence" clip (id=120)
    word_id, word_lab = next((cid, lab) for cid, lab in clips if lab == "on")
    sil_id, sil_lab = next((cid, lab) for cid, lab in clips if lab == "_silence")

    # --------------------------------------------------------- 1. Round-trip sanity check
    x_test = get_clip(TEAM, word_id, fs=16000, antialias=True)
    for fmt in ("i16", "i8", "f32"):
        _, xhat = quantise(x_test, fmt=fmt, scale=1.0)
        unpacked = unpack(pack(x_test, fmt=fmt, scale=1.0), fmt=fmt, scale=1.0)
        assert np.allclose(xhat, unpacked, atol=1e-7), f"Round-trip mismatch for {fmt}"
    print("[OK] quantise / pack / unpack round-trip verified for i16, i8, f32.\n")

    # --------------------------------------------------------- 2. Aliasing experiment
    s48 = get_clip(TEAM, sil_id, fs=48000, antialias=False)
    s8_raw = get_clip(TEAM, sil_id, fs=8000, antialias=False)
    s8_aa = get_clip(TEAM, sil_id, fs=8000, antialias=True)

    f48, db48 = spectrum_db(s48, 48000)
    f8_raw, db8_raw = spectrum_db(s8_raw, 8000)
    f8_aa, db8_aa = spectrum_db(s8_aa, 8000)

    # Find mains hum (40-150 Hz) and switching-regulator whine (> 4000 Hz at 48 kHz)
    hum_hz, hum_db = find_peak_hz(f48, db48, 30, 150)
    whine_hz, whine_db = find_peak_hz(f48, db48, 4000, 12000)
    alias_hz, alias_db = find_peak_hz(f8_raw, db8_raw, 300, 4000)
    predicted_alias = abs(whine_hz - 8000.0 * round(whine_hz / 8000.0))

    print(f"=== Aliasing Analysis (Team {TEAM}, silence clip #{sil_id}) ===")
    print(f"  48 kHz mains hum peak          : {hum_hz:7.1f} Hz ({hum_db:6.1f} dB)")
    print(f"  48 kHz true regulator whine    : {whine_hz:7.1f} Hz ({whine_db:6.1f} dB)")
    print(f"  8 kHz NO filter extra peak     : {alias_hz:7.1f} Hz ({alias_db:6.1f} dB)")
    print(f"  Formula |f - round(f/fs)*fs|   : {predicted_alias:7.1f} Hz  (8000 - {whine_hz:.1f} = {8000 - whine_hz:.1f} Hz)")
    aa_at_alias = float(db8_aa[np.argmin(np.abs(f8_aa - alias_hz))])
    print(f"  8 kHz WITH filter @ {alias_hz:.0f} Hz   : {aa_at_alias:6.1f} dB  (attenuated by {alias_db - aa_at_alias:.1f} dB)\n")

    fig, axes = plt.subplots(3, 1, figsize=(10, 8), sharey=True)
    axes[0].plot(f48, db48, lw=0.8, color="#1f77b4")
    axes[0].axvline(whine_hz, color="crimson", ls="--", lw=1, label=f"True whine: {whine_hz:.0f} Hz")
    axes[0].set_xlim(0, 12000)
    axes[0].set_title(f"Team {TEAM} Silence Clip #{sil_id} — 48 kHz (zoomed 0–12 kHz)")
    axes[0].legend(loc="upper right")

    axes[1].plot(f8_raw, db8_raw, lw=0.8, color="#d62728")
    axes[1].axvline(alias_hz, color="black", ls="--", lw=1, label=f"Aliased peak: {alias_hz:.0f} Hz")
    axes[1].set_xlim(0, 4000)
    axes[1].set_title("8 kHz WITHOUT Anti-Alias Filter (antialias=False)")
    axes[1].legend(loc="upper right")

    axes[2].plot(f8_aa, db8_aa, lw=0.8, color="#2ca02c")
    axes[2].axvline(alias_hz, color="gray", ls=":", lw=1, label=f"Former alias @ {alias_hz:.0f} Hz (gone)")
    axes[2].set_xlim(0, 4000)
    axes[2].set_title("8 kHz WITH Anti-Alias Filter (antialias=True)")
    axes[2].set_xlabel("Frequency (Hz)")
    axes[2].legend(loc="upper right")

    for ax in axes:
        ax.set_ylabel("Magnitude (dB)")
        ax.set_ylim(-110, 0)
        ax.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig("mission2_aliasing.png", dpi=150)
    print("Saved spectrum plot to mission2_aliasing.png\n")

    # --------------------------------------------------------- 3. SQNR experiment (16 kHz filtered)
    word_x = get_clip(TEAM, word_id, fs=16000, antialias=True)
    sil_x = get_clip(TEAM, sil_id, fs=16000, antialias=True)

    configs = [
        ("i16", 1.0),
        ("i8",  1.0),
        ("i8",  0.5),
        ("i8",  0.25),
        ("i8",  0.1),
        ("i8",  0.05),
    ]

    print(f"=== SQNR Analysis @ 16 kHz antialias=True (Team {TEAM}) ===")
    for name, sig in [(f"Word '{word_lab}' (clip #{word_id})", word_x),
                      (f"Silence '{sil_lab}' (clip #{sil_id})", sil_x)]:
        peak = float(np.max(np.abs(sig)))
        rms = float(np.sqrt(np.mean(sig ** 2)))
        print(f"\n{name}  |  peak |x| = {peak:.4f}, RMS = {rms:.4f}")
        print(f"  {'Format':<6} | {'Scale S':>7} | {'SQNR (dB)':>10} | {'Clipped %':>10}")
        print("  " + "-" * 42)
        for fmt, S in configs:
            _, xhat = quantise(sig, fmt=fmt, scale=S)
            sq = sqnr_db(sig, xhat)
            clipped_pct = 100.0 * float(np.mean(np.abs(sig) > S))
            print(f"  {fmt:<6} | {S:>7.2f} | {sq:>10.2f} | {clipped_pct:>9.3f}%")


if __name__ == "__main__":
    main()
