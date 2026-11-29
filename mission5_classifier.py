"""
mission5_classifier.py -- Mission 5 Tasks 4 & 5: Nearest-Centroid Classifier
Trains a nearest-centroid classifier on laptop features (2/3 train, 1/3 test):
  Features: Per-clip mean and standard deviation of each Mel band (80-D vector per clip).
Tests classification accuracy under:
  1. Laptop features (ideal / matched condition)
  2. Board features (16 kHz, i16, S=1.0) -> Domain shift evaluation
  3. int8 (S = 1.0)
  4. int8 (S = 0.25)
  5. 8 kHz without antialias filter, against the 16 kHz centroids (cross-rate: unfair,
     because the 40 mel bands cover different frequencies at 8 kHz and at 16 kHz)
  6. Fair 8 kHz baseline: centroids trained on 8 kHz filtered, tested on 8 kHz filtered
  7. Fair 8 kHz aliasing: centroids trained on 8 kHz filtered, tested on 8 kHz unfiltered
Provides numbers to justify final choice of configuration to ship.
"""
from collections import Counter

import numpy as np
import matplotlib.pyplot as plt
from team_audio import CLASSES, clip_list, get_clip
from audio_codec import quantise
from features_numpy import extract_features

TEAM = 16
FS = 16000
WIN, HOP = 480, 320
NFFT = 512
MELS = 40


def extract_clip_vector(feat_frames: np.ndarray) -> np.ndarray:
    """Computes mean and std of each band across the clip's frames (80-D vector)."""
    mu = np.mean(feat_frames, axis=0)
    sigma = np.std(feat_frames, axis=0)
    return np.concatenate([mu, sigma])


def main():
    print("=====================================================================")
    print("MISSION 5 TASKS 4 & 5: NEAREST-CENTROID CLASSIFIER & SHIP DECISION")
    print("=====================================================================\n")

    clips = clip_list(TEAM)  # 144 clips: 24 of each class
    n_clips = len(clips)

    # 1. Stratified 2/3 train, 1/3 test split (16 train, 8 test per class)
    train_indices = []
    test_indices = []
    for cls in CLASSES:
        cls_idx = [i for i, (_, lab) in enumerate(clips) if lab == cls]
        train_indices.extend(cls_idx[:16])  # 16 per class = 96 train
        test_indices.extend(cls_idx[16:])   # 8 per class = 48 test

    print(f"Total Clips: {n_clips} | Train Clips: {len(train_indices)} (66.7%) | Test Clips: {len(test_indices)} (33.3%)")

    # 2. Extract Laptop features for all clips
    print("\nComputing Laptop features for all 144 clips...")
    laptop_clip_feats = []
    labels = []
    for cid, lab in clips:
        audio = get_clip(TEAM, cid, fs=FS, antialias=True)
        feats = extract_features(audio, fs=FS, win=WIN, hop=HOP, nfft=NFFT, mels=MELS)
        vec = extract_clip_vector(feats)
        laptop_clip_feats.append(vec)
        labels.append(lab)

    laptop_X = np.array(laptop_clip_feats)  # (144, 80)
    y = np.array(labels)

    X_train = laptop_X[train_indices]
    y_train = y[train_indices]

    # Standardize dimensions using training set mean and std
    train_mean = np.mean(X_train, axis=0)
    train_std = np.std(X_train, axis=0) + 1e-8  # avoid div by zero

    X_train_norm = (X_train - train_mean) / train_std

    # Compute Centroids for each class
    centroids = {}
    for cls in CLASSES:
        cls_vectors = X_train_norm[y_train == cls]
        centroids[cls] = np.mean(cls_vectors, axis=0)

    def evaluate_test(X_raw, name):
        X_norm = (X_raw - train_mean) / train_std
        preds = []
        for vec in X_norm:
            dists = {cls: np.linalg.norm(vec - centroids[cls]) for cls in CLASSES}
            preds.append(min(dists, key=dists.get))
        preds = np.array(preds)
        acc = np.mean(preds == y[test_indices]) * 100.0
        print(f"  {name:<38} : Accuracy = {acc:6.2f}% ({np.sum(preds == y[test_indices])}/{len(test_indices)})")
        return acc, preds

    print("\n=== EVALUATING CLASSIFIER ACCURACY ON 48 TEST CLIPS ===")
    
    # A. Test on Laptop features (Clean baseline)
    acc_laptop, _ = evaluate_test(laptop_X[test_indices], "1. Laptop Features (Original float32)")

    # B. Test on Board features (from team_16_dataset.npz)
    board_data = np.load("team_16_dataset.npz", allow_pickle=True)
    board_feats_all = board_data["features"]
    board_first_samp = board_data["first_sample"]

    # Reconstruct per-clip features for board
    board_clip_feats = []
    for i in test_indices:
        s_min = i * FS
        s_max = (i + 1) * FS - WIN
        mask = (board_first_samp >= s_min) & (board_first_samp <= s_max)
        clip_f = board_feats_all[mask]
        board_clip_feats.append(extract_clip_vector(clip_f))
    acc_board, _ = evaluate_test(np.array(board_clip_feats), "2. Board Features (16 kHz, i16, S=1.0)")

    # C. Test on int8 with S = 1.0
    i8_s1_clip_feats = []
    for i in test_indices:
        cid, _ = clips[i]
        audio = get_clip(TEAM, cid, fs=FS, antialias=True)
        _, x_hat = quantise(audio, fmt="i8", scale=1.0)
        feats = extract_features(x_hat, fs=FS, win=WIN, hop=HOP, nfft=NFFT, mels=MELS)
        i8_s1_clip_feats.append(extract_clip_vector(feats))
    acc_i8_s1, _ = evaluate_test(np.array(i8_s1_clip_feats), "3. int8 Quantised (S = 1.0)")

    # D. Test on int8 with S = 0.25
    i8_s025_clip_feats = []
    for i in test_indices:
        cid, _ = clips[i]
        audio = get_clip(TEAM, cid, fs=FS, antialias=True)
        _, x_hat = quantise(audio, fmt="i8", scale=0.25)
        feats = extract_features(x_hat, fs=FS, win=WIN, hop=HOP, nfft=NFFT, mels=MELS)
        i8_s025_clip_feats.append(extract_clip_vector(feats))
    acc_i8_s025, _ = evaluate_test(np.array(i8_s025_clip_feats), "4. int8 Quantised (Small S = 0.25)")

    # E. Test on 8 kHz without antialias filter
    alias_8k_clip_feats = []
    for i in test_indices:
        cid, _ = clips[i]
        audio_8k = get_clip(TEAM, cid, fs=8000, antialias=False)
        feats = extract_features(audio_8k, fs=8000, win=240, hop=160, nfft=NFFT, mels=MELS)
        alias_8k_clip_feats.append(extract_clip_vector(feats))
    acc_alias_8k, preds_cross = evaluate_test(np.array(alias_8k_clip_feats),
                                              "5. 8 kHz Unfiltered (CROSS-RATE, unfair)")
    print(f"     predictions: {dict(Counter(preds_cross.tolist()))}")
    print("     NOTE: centroids above were trained on 16 kHz features (40 bands over 20-8000 Hz),")
    print("     but these test vectors are 8 kHz features (40 bands over 20-4000 Hz). Band n means a")
    print("     different frequency in the two, so this result measures the rate mismatch, not aliasing.")

    # F. Fair matched-rate 8 kHz evaluation: train AND test at 8 kHz
    #    Baseline: 8 kHz filtered -> 8 kHz filtered.  Shift: 8 kHz filtered -> 8 kHz unfiltered.
    def clip_vecs_8k(indices, antialias):
        out = []
        for i in indices:
            cid, _ = clips[i]
            a = get_clip(TEAM, cid, fs=8000, antialias=antialias)
            out.append(extract_clip_vector(
                extract_features(a, fs=8000, win=240, hop=160, nfft=NFFT, mels=MELS)))
        return np.array(out)

    X8_train = clip_vecs_8k(train_indices, antialias=True)
    m8 = np.mean(X8_train, axis=0)
    s8 = np.std(X8_train, axis=0) + 1e-8
    cent8 = {cls: np.mean(((X8_train - m8) / s8)[y_train == cls], axis=0) for cls in CLASSES}

    def evaluate_8k(X_raw, name):
        Xn = (X_raw - m8) / s8
        preds = np.array([min(cent8, key=lambda c: np.linalg.norm(v - cent8[c])) for v in Xn])
        n_ok = int(np.sum(preds == y[test_indices]))
        acc = 100.0 * n_ok / len(test_indices)
        print(f"  {name:<38} : Accuracy = {acc:6.2f}% ({n_ok}/{len(test_indices)})")
        print(f"     predictions: {dict(Counter(preds.tolist()))}")
        return acc

    acc_8k_fair_base = evaluate_8k(clip_vecs_8k(test_indices, antialias=True),
                                   "6. 8 kHz Filtered (fair 8k baseline)")
    acc_8k_fair_alias = evaluate_8k(clip_vecs_8k(test_indices, antialias=False),
                                    "7. 8 kHz Unfiltered (fair 8k aliasing)")
    print(f"\n  Aliasing effect at matched rate: {acc_8k_fair_base:.2f}% -> {acc_8k_fair_alias:.2f}% "
          f"({acc_8k_fair_alias - acc_8k_fair_base:+.2f} points)")

    # 4. Accuracy Comparison Plot
    fig, ax = plt.subplots(figsize=(13, 5.8))
    names = [
        "Laptop (float32)\nBaseline",
        "Board (i16, S=1)\nHardware Match",
        "int8 (S=1.0)\nQuantised",
        "int8 (S=0.25)\nClipped",
        "8 kHz Unfiltered\ncross-rate\n(16k-trained, unfair)",
        "8 kHz Filtered\nfair 8k baseline\n(8k-trained)",
        "8 kHz Unfiltered\nfair 8k aliasing\n(8k-trained)",
    ]
    accs = [acc_laptop, acc_board, acc_i8_s1, acc_i8_s025, acc_alias_8k,
            acc_8k_fair_base, acc_8k_fair_alias]
    colors = ['#2ca02c', '#1f77b4', '#ff7f0e', '#d62728', '#c7c7c7', '#9467bd', '#7f7f7f']

    bars = ax.bar(names, accs, color=colors, width=0.55)
    ax.set_ylabel("Classification Accuracy (%)", fontsize=12, fontweight="bold")
    ax.set_title("Mission 5: Nearest-Centroid Classifier Accuracy across Domain Shifts", fontsize=13, fontweight="bold")
    ax.set_ylim(0, 105)
    ax.grid(True, axis='y', linestyle='--', alpha=0.7)

    for bar in bars:
        h = bar.get_height()
        ax.annotate(f"{h:.1f}%",
                    xy=(bar.get_x() + bar.get_width() / 2, h),
                    xytext=(0, 4), textcoords="offset points",
                    ha='center', va='bottom', fontsize=11, fontweight='bold')

    plt.tight_layout()
    plt.savefig("mission5_classifier_accuracies.png", dpi=300)
    print("\n[OK] Saved accuracy comparison plot to mission5_classifier_accuracies.png")


if __name__ == "__main__":
    main()
