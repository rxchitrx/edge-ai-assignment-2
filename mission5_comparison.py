"""
mission5_comparison.py -- Mission 5 Task 1: Laptop vs Board Domain Shift Analysis
Properly aligned using first_sample for true frame-by-frame comparison.
"""
import numpy as np
import matplotlib.pyplot as plt
from team_audio import CLASSES, clip_list, get_clip
from features_numpy import extract_features_frame, build_mel_filterbank

TEAM = 16
DATASET_PATH = "team_16_dataset.npz"


def main():
    print("=====================================================================")
    print("MISSION 5: LAPTOP VS BOARD DOMAIN SHIFT ANALYSIS (Task 1)")
    print("Comparing original float32 (16 kHz antialias=True) vs board features")
    print("=====================================================================\n")

    # 1. Load board dataset
    data = np.load(DATASET_PATH, allow_pickle=True)
    board_features = data["features"]          # (7056, 40)
    labels = data["labels"]                    # (7056,)
    clip_ids = data["clip_ids"]                # (7056,)
    first_samples = data["first_sample"]       # (7056,)
    classes = list(data["classes"])

    fs = int(data["fs"])
    win = int(data["win"])
    hop = int(data["hop"])
    nfft = int(data["nfft"])
    mels = int(data["mels"])

    print(f"Loaded board features: {board_features.shape}")

    # 2. Reconstruct original unquantized float32 continuous audio stream
    clips = clip_list(TEAM)
    parts = [get_clip(TEAM, cid, fs=fs, antialias=True) for cid, _ in clips]
    full_audio = np.concatenate(parts)
    print(f"Concatenated 144 audio clips: {len(full_audio)} samples ({len(full_audio)/fs:.1f} s)")

    # 3. Compute exact matched laptop features using first_sample indices
    print("Extracting exact matching laptop float32 frames...")
    W_mel = build_mel_filterbank(fs, nfft, mels)
    n_frames = len(first_samples)
    laptop_features = np.zeros((n_frames, mels), dtype=np.float32)

    for i, s0 in enumerate(first_samples):
        frame = full_audio[s0:s0 + win]
        laptop_features[i] = extract_features_frame(frame, fs=fs, win=win, hop=hop,
                                                   nfft=nfft, mels=mels, W_mel=W_mel)

    # 4. Calculate Difference (|board - laptop| in dB)
    diff = np.abs(board_features - laptop_features)

    mean_diff_overall = float(np.mean(diff))
    worst_diff_overall = float(np.max(diff))
    rms_diff_overall = float(np.sqrt(np.mean(diff**2)))

    print("\n---------------------------------------------------------------------")
    print(f"OVERALL DIFFERENCE (dB):")
    print(f"  Mean Difference  : {mean_diff_overall:.4f} dB")
    print(f"  Worst Difference : {worst_diff_overall:.4f} dB")
    print(f"  RMS Difference   : {rms_diff_overall:.4f} dB")
    print("---------------------------------------------------------------------\n")

    # 5. Difference per Class
    print("=== PER-CLASS DIFFERENCE (dB) ===")
    print(f"{'Class':<12} | {'Frames':<8} | {'Mean Diff (dB)':<15} | {'Worst Diff (dB)':<16} | {'RMS Diff (dB)'}")
    print("-" * 65)
    class_stats = {}
    for cls in classes:
        mask = (labels == cls)
        c_diff = diff[mask]
        mean_c = float(np.mean(c_diff))
        worst_c = float(np.max(c_diff))
        rms_c = float(np.sqrt(np.mean(c_diff**2)))
        class_stats[cls] = (mean_c, worst_c, rms_c)
        print(f"{cls:<12} | {np.sum(mask):<8} | {mean_c:<15.4f} | {worst_c:<16.4f} | {rms_c:.4f}")

    # 6. Difference per Band
    print("\n=== PER-BAND DIFFERENCE (dB) ===")
    print(f"{'Band':<6} | {'Mean Diff (dB)':<15} | {'Worst Diff (dB)':<16} | {'RMS Diff (dB)'}")
    print("-" * 55)
    band_means = np.mean(diff, axis=0)
    band_worsts = np.max(diff, axis=0)
    band_rmss = np.sqrt(np.mean(diff**2, axis=0))

    for b in range(mels):
        print(f"Band {b:<2d} | {band_means[b]:<15.4f} | {band_worsts[b]:<16.4f} | {band_rmss[b]:.4f}")

    # 7. Heatmap & Band Plots
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 9), gridspec_kw={'height_ratios': [1.2, 1]})

    # Heatmap of absolute difference for first 500 frames (~10 seconds)
    show_frames = min(500, n_frames)
    im = ax1.imshow(diff[:show_frames].T, origin="lower", aspect="auto", cmap="inferno",
                    interpolation="nearest")
    ax1.set_title(f"Mission 5: Frame-by-Frame Difference |Board (i16) - Laptop (float32)| in dB (First {show_frames} frames)",
                  fontsize=13, fontweight="bold")
    ax1.set_ylabel("Mel Band Index (0–39)", fontsize=11)
    ax1.set_xlabel("Frame Index (20 ms hop)", fontsize=11)
    fig.colorbar(im, ax=ax1, label="|Difference| (dB)")

    # Per-band mean and worst curve
    bands = np.arange(mels)
    ax2.plot(bands, band_means, 'o-', color='#1f77b4', linewidth=2, label="Mean Diff per Band (dB)")
    ax2.plot(bands, band_worsts, 's--', color='#d62728', linewidth=1.5, label="Worst Diff per Band (dB)")
    ax2.set_title("Difference in dB across Mel Frequency Bands (Mean & Worst)", fontsize=13, fontweight="bold")
    ax2.set_xlabel("Mel Band Index (0 to 39)", fontsize=11)
    ax2.set_ylabel("Difference (dB)", fontsize=11)
    ax2.grid(True, linestyle="--", alpha=0.6)
    ax2.legend(fontsize=11)

    plt.tight_layout()
    plt.savefig("mission5_laptop_vs_board.png", dpi=300)
    print("\n[OK] Saved accurately aligned difference visualization to mission5_laptop_vs_board.png")


if __name__ == "__main__":
    main()
