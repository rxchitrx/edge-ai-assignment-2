"""
mission3_plots.py -- Generate log-mel spectrogram plots for one clip of each class
Classes: 'on', 'off', 'stop', 'go', '_unknown', '_silence'
"""
import matplotlib.pyplot as plt
import numpy as np

from team_audio import CLASSES, clip_list, get_clip
from features_numpy import extract_features

TEAM = 16
FS = 16000
WIN = 480   # 30 ms
HOP = 320   # 20 ms
NFFT = 512
MELS = 40


def main():
    clips = clip_list(TEAM)
    class_clips = {}
    for cid, label in clips:
        if label not in class_clips:
            class_clips[label] = cid
        if len(class_clips) == len(CLASSES):
            break

    fig, axes = plt.subplots(3, 2, figsize=(12, 10), sharex=True, sharey=True)
    axes = axes.flatten()

    for idx, cls_name in enumerate(CLASSES):
        cid = class_clips[cls_name]
        audio = get_clip(TEAM, cid, fs=FS, antialias=True)
        feats = extract_features(audio, fs=FS, win=WIN, hop=HOP, nfft=NFFT, mels=MELS)

        # feats shape: (frames, mels). Transpose for (mels, frames)
        im = axes[idx].imshow(feats.T, origin="lower", aspect="auto", cmap="viridis",
                              interpolation="nearest")
        axes[idx].set_title(f"Class: '{cls_name}' (Clip #{cid})", fontsize=12, fontweight="bold")
        axes[idx].set_ylabel("Mel Band Index")
        if idx >= 4:
            axes[idx].set_xlabel("Frame Index (20 ms hop)")
        fig.colorbar(im, ax=axes[idx], format="%.0f dB")

    plt.suptitle("Mission 3: Log-Mel Spectrograms per Class (Team 16)", fontsize=15, fontweight="bold", y=0.98)
    plt.tight_layout()
    plt.savefig("mission3_classes_mel.png", dpi=300)
    print("Saved Mission 3 classes log-mel plots to mission3_classes_mel.png successfully!")


if __name__ == "__main__":
    main()
