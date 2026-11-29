"""
mission5_task3_settings.py -- Mission 5 Task 3: Evaluating Additional Audio Settings
Evaluates 3 additional signal acquisition settings against original filtered float32:
  1. int8 with S = 1.0 (16 kHz, antialias=True)
  2. int8 with smaller S (S = 0.25, 16 kHz, antialias=True)
  3. 8 kHz WITHOUT antialias filter (compared against 8 kHz WITH antialias filter)
Generates:
  - Quantitative error metrics (Mean, RMS, Worst-case dB difference)
  - Comparison Heatmaps saved to 'mission5_settings_heatmaps.png'
"""
import numpy as np
import matplotlib.pyplot as plt
from team_audio import clip_list, get_clip
from audio_codec import quantise
from features_numpy import extract_features, build_mel_filterbank

TEAM = 16
FS_16K = 16000
FS_8K = 8000
WIN_16K, HOP_16K = 480, 320
WIN_8K, HOP_8K = 240, 160
NFFT = 512
MELS = 40


def main():
    print("=====================================================================")
    print("MISSION 5 TASK 3: EVALUATING ADDITIONAL SETTINGS (Noise & Aliasing)")
    print("=====================================================================\n")

    clips = clip_list(TEAM)

    # 1. Load full 144 clips for 16 kHz (filtered)
    print("Loading 144 audio clips at 16 kHz (filtered)...")
    audio_16k_clean = np.concatenate([get_clip(TEAM, cid, fs=FS_16K, antialias=True) for cid, _ in clips])
    
    # Clean ground truth features at 16 kHz
    feat_16k_clean = extract_features(audio_16k_clean, fs=FS_16K, win=WIN_16K, hop=HOP_16K, nfft=NFFT, mels=MELS)

    # Setting 1: int8 with S = 1.0
    print("\n[Setting 1] Computing int8 with S = 1.0...")
    _, x_hat_i8_s1 = quantise(audio_16k_clean, fmt="i8", scale=1.0)
    feat_i8_s1 = extract_features(x_hat_i8_s1, fs=FS_16K, win=WIN_16K, hop=HOP_16K, nfft=NFFT, mels=MELS)
    diff_i8_s1 = np.abs(feat_i8_s1 - feat_16k_clean)

    print(f"  int8 (S=1.0) Mean Diff  : {np.mean(diff_i8_s1):.3f} dB")
    print(f"  int8 (S=1.0) RMS Diff   : {np.sqrt(np.mean(diff_i8_s1**2)):.3f} dB")
    print(f"  int8 (S=1.0) Worst Diff : {np.max(diff_i8_s1):.3f} dB")

    # Setting 2: int8 with smaller S (S = 0.25)
    print("\n[Setting 2] Computing int8 with S = 0.25...")
    _, x_hat_i8_s025 = quantise(audio_16k_clean, fmt="i8", scale=0.25)
    feat_i8_s025 = extract_features(x_hat_i8_s025, fs=FS_16K, win=WIN_16K, hop=HOP_16K, nfft=NFFT, mels=MELS)
    diff_i8_s025 = np.abs(feat_i8_s025 - feat_16k_clean)

    print(f"  int8 (S=0.25) Mean Diff  : {np.mean(diff_i8_s025):.3f} dB")
    print(f"  int8 (S=0.25) RMS Diff   : {np.sqrt(np.mean(diff_i8_s025**2)):.3f} dB")
    print(f"  int8 (S=0.25) Worst Diff : {np.max(diff_i8_s025):.3f} dB")

    # Setting 3: 8 kHz WITHOUT filter vs 8 kHz WITH filter
    print("\n[Setting 3] Computing 8 kHz (NO filter vs WITH filter)...")
    audio_8k_unfiltered = np.concatenate([get_clip(TEAM, cid, fs=FS_8K, antialias=False) for cid, _ in clips])
    audio_8k_filtered = np.concatenate([get_clip(TEAM, cid, fs=FS_8K, antialias=True) for cid, _ in clips])

    feat_8k_unfilt = extract_features(audio_8k_unfiltered, fs=FS_8K, win=WIN_8K, hop=HOP_8K, nfft=NFFT, mels=MELS)
    feat_8k_filt = extract_features(audio_8k_filtered, fs=FS_8K, win=WIN_8K, hop=HOP_8K, nfft=NFFT, mels=MELS)
    diff_8k_alias = np.abs(feat_8k_unfilt - feat_8k_filt)

    print(f"  8 kHz (Aliasing Noise) Mean Diff  : {np.mean(diff_8k_alias):.3f} dB")
    print(f"  8 kHz (Aliasing Noise) RMS Diff   : {np.sqrt(np.mean(diff_8k_alias**2)):.3f} dB")
    print(f"  8 kHz (Aliasing Noise) Worst Diff : {np.max(diff_8k_alias):.3f} dB")

    # 4. Plotting 3 Heatmaps
    fig, axes = plt.subplots(3, 1, figsize=(13, 11), sharex=True)

    n_show = 400  # first 400 frames (~8 seconds)

    # Heatmap 1: int8 S=1.0
    im1 = axes[0].imshow(diff_i8_s1[:n_show].T, origin="lower", aspect="auto", cmap="magma",
                         vmin=0, vmax=15, interpolation="nearest")
    axes[0].set_title(f"(A) Setting 1: int8 Quantisation Error (S = 1.0, 16 kHz) | "
                      f"Mean: {np.mean(diff_i8_s1):.2f} dB, Max: {np.max(diff_i8_s1):.1f} dB",
                      fontsize=12, fontweight="bold")
    axes[0].set_ylabel("Mel Band Index")
    fig.colorbar(im1, ax=axes[0], label="|dB| diff")

    # Heatmap 2: int8 S=0.25
    im2 = axes[1].imshow(diff_i8_s025[:n_show].T, origin="lower", aspect="auto", cmap="magma",
                         vmin=0, vmax=15, interpolation="nearest")
    axes[1].set_title(f"(B) Setting 2: int8 with Small Scale (S = 0.25, 16 kHz) | "
                      f"Mean: {np.mean(diff_i8_s025):.2f} dB, Max: {np.max(diff_i8_s025):.1f} dB (clipping)",
                      fontsize=12, fontweight="bold")
    axes[1].set_ylabel("Mel Band Index")
    fig.colorbar(im2, ax=axes[1], label="|dB| diff")

    # Heatmap 3: 8 kHz unfiltered vs filtered
    im3 = axes[2].imshow(diff_8k_alias[:n_show].T, origin="lower", aspect="auto", cmap="magma",
                         vmin=0, vmax=25, interpolation="nearest")
    axes[2].set_title(f"(C) Setting 3: 8 kHz Unfiltered vs Filtered (aliasing) | "
                      f"Mean: {np.mean(diff_8k_alias):.2f} dB, Max: {np.max(diff_8k_alias):.1f} dB",
                      fontsize=12, fontweight="bold")
    axes[2].set_ylabel("Mel Band Index")
    axes[2].set_xlabel("Frame Index (20 ms hop)")
    fig.colorbar(im3, ax=axes[2], label="|dB| diff")

    plt.suptitle("Mission 5 Task 3: Domain Shift Heatmaps across Acquisition Settings",
                 fontsize=14, fontweight="bold", y=0.98)
    plt.tight_layout()
    plt.savefig("mission5_settings_heatmaps.png", dpi=300)
    print("\n[OK] Saved all 3 heatmaps to mission5_settings_heatmaps.png")


if __name__ == "__main__":
    main()
