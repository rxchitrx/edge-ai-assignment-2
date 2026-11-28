"""
mission4_accounting.py -- Mission 4: Loss accounting, skip=(10,11,200) test, and full 144-clip dataset
AI255TBD Edge AI, Module 2 ("The Doorbell's Ears")

Subcommands:
    skip-test      Stream 10 s with skip=(10, 11, 200) to inspect first_sample shift and
                   verify that our accounting pinpoints the exact missing packets.
    com-limit      Raise `speed` on COM until data goes missing (at 921,600 and 2,000,000 baud).
    build-dataset  Stream all 144 Team 16 clips at speed=1.0 (~144 s), verify zero loss,
                   label frames (dropping boundary-straddling frames), and save team_16_dataset.npz.

Usage:
    python mission4_accounting.py --port /dev/cu.usbmodem5C830573291 skip-test
    python mission4_accounting.py --port /dev/cu.usbmodem5C830573291 com-limit
    python mission4_accounting.py --port /dev/cu.usbmodem5C830573291 build-dataset
"""

import argparse
import time
import numpy as np

from board_link import Board
from team_audio import CLASSES, clip_list, get_clip
from audio_codec import pack

TEAM = 16
FS = 16000
FMT = "i16"
SCALE = 1.0
WIN = 480
HOP = 320
NFFT = 512
MELS = 40
SPP = 320  # samples per packet


def find_missing_packets_from_frames(first_sample: np.ndarray, total_packets: int, spp: int = SPP, win: int = WIN) -> list[int]:
    """Identify packet indices whose sample range [p*spp, (p+1)*spp) has zero overlap with any received frame."""
    covered = np.zeros(total_packets, dtype=bool)
    for fsamp in first_sample:
        start_p = int(fsamp) // spp
        end_p = (int(fsamp) + win - 1) // spp
        for p in range(max(0, start_p), min(total_packets, end_p + 1)):
            covered[p] = True
    return [int(p) for p in np.flatnonzero(~covered)]


def cmd_skip_test(port: str):
    # 10 clips = 10 s = 160,000 samples = 500 packets (so packets 10, 11, 200 are well inside)
    clips = clip_list(TEAM)[:10]
    audio = np.concatenate([get_clip(TEAM, cid, fs=FS, antialias=True) for cid, _ in clips])
    payload = pack(audio, fmt=FMT, scale=SCALE)
    total_pkts = len(audio) // SPP
    skip = (10, 11, 200)

    print(f"\n=== Mission 4 Skip Test (10 s = {total_pkts} packets, skip={skip}) ===")
    b = Board(port, baud=921600)
    try:
        r = b.stream(
            payload, fs=FS, fmt=FMT, scale=SCALE,
            win=WIN, hop=HOP, nfft=NFFT, mels=MELS, mfcc=0,
            feat=True, store="none", speed=2.0, samples_per_packet=SPP, skip=skip,
        )
        bd = r["board"] or {}
        fsamp = r["first_sample"]
        diffs = np.diff(fsamp)
        jumps = np.flatnonzero(diffs != HOP)

        print(f"  packets_sent       : {r['packets_sent']} (expected {total_pkts - len(skip)} data packets)")
        print(f"  board frames_ok    : {bd.get('frames_ok')} (data + 1 END)")
        print(f"  board seq_gaps     : {bd.get('seq_gaps')} (expected {len(skip)})")
        print(f"  board bad_crc      : {bd.get('bad_crc')}")
        print(f"  board samples      : {bd.get('samples'):,} (missing {len(audio) - bd.get('samples', 0):,} samples)")
        print(f"  features received  : {len(fsamp)} / {r['expected_features']} expected (no-loss)")
        true_last = ((len(audio) - WIN) // HOP) * HOP
        print(f"  last first_sample  : {fsamp[-1]:,} (true last frame should be {true_last:,})")

        if len(jumps):
            print("  first_sample jumps :")
            for idx in jumps:
                print(
                    f"    frame {idx} -> {idx+1}: {fsamp[idx]:,} -> {fsamp[idx+1]:,} "
                    f"(jump = {fsamp[idx+1] - fsamp[idx]:,} samples)"
                )
        else:
            print("  first_sample jumps : NONE! (Board shifted all downstream first_sample earlier!)")

        detected = find_missing_packets_from_frames(fsamp, total_pkts, spp=SPP, win=WIN)
        print(f"  Detected missing packets from first_sample coverage: {detected}")
        if detected == list(skip) and fsamp[-1] == true_last:
            print("  [PASS] Exact 3 skipped packets pinpointed AND downstream labels stayed 100% aligned!")
        else:
            print("  [SHIFT DETECTED] Downstream first_sample shifted — firmware fix needed!")
    finally:
        b.close()


def cmd_com_limit(port: str):
    clips = clip_list(TEAM)[:4]
    audio = np.concatenate([get_clip(TEAM, cid, fs=FS, antialias=True) for cid, _ in clips])
    payload = pack(audio, fmt=FMT, scale=SCALE)

    b = Board(port, baud=921600)
    try:
        for baud in (921600, 2000000):
            b.set_baud(baud)
            speeds = [1.0, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0, 0.0]
            print(f"\n=== COM Zero-Loss Limit (baud={baud:,}, 4 s, feat=ON) ===")
            print(f"{'Speed':>7} | {'Board s':>7} | {'Eff xRT':>7} | {'LostF':>5} | {'Gaps':>4} {'CRC':>4} {'UART':>4} | {'Zero-Loss?'}")
            print("-" * 68)
            for sp in speeds:
                r = b.stream(
                    payload, fs=FS, fmt=FMT, scale=SCALE,
                    win=WIN, hop=HOP, nfft=NFFT, mels=MELS, mfcc=0,
                    feat=True, store="none", speed=sp, samples_per_packet=SPP,
                )
                bd = r["board"] or {}
                bs = bd.get("ms", 0) / 1000.0
                eff = 4.0 / bs if bs > 0 else 0.0
                zl = (
                    bd.get("why") == "end"
                    and bd.get("frames_ok") == r["packets_sent"] + 1
                    and bd.get("seq_gaps") == 0
                    and bd.get("bad_crc") == 0
                    and bd.get("uart_errors") == 0
                    and r["lost_features"] == 0
                    and r["bad_crc_back"] == 0
                )
                sp_str = "max(0)" if sp == 0 else f"{sp:.1f}x"
                print(
                    f"{sp_str:>7} | {bs:>7.2f} | {eff:>6.2f}x | {r['lost_features']:>5d} | "
                    f"{bd.get('seq_gaps', -1):>4d} {bd.get('bad_crc', -1):>4d} {bd.get('uart_errors', -1):>4d} | "
                    f"{'YES' if zl else 'LOSS!'}"
                )
    finally:
        try:
            b.set_baud(921600)
        except Exception:
            pass
        b.close()


def cmd_build_dataset(port: str):
    clips = clip_list(TEAM)
    n_clips = len(clips)
    print(f"Building all {n_clips} clips for Team {TEAM} ({FS} Hz, antialias=True, {FMT}, S={SCALE})...")
    audio = np.concatenate([get_clip(TEAM, cid, fs=FS, antialias=True) for cid, _ in clips])
    payload = pack(audio, fmt=FMT, scale=SCALE)

    pred_samples = n_clips * FS
    pred_packets = pred_samples // SPP
    pred_frames = 1 + (pred_samples - WIN) // HOP
    print(f"  Predicted samples  : {pred_samples:,}")
    print(f"  Predicted packets  : {pred_packets:,} data (+ 1 END = {pred_packets + 1:,} frames_ok)")
    print(f"  Predicted features : {pred_frames:,}\n")

    print("Streaming all 144 clips at speed=1.0 with feat=True (~2 min 24 s)...")
    b = Board(port, baud=921600)
    try:
        t0 = time.perf_counter()
        r = b.stream(
            payload, fs=FS, fmt=FMT, scale=SCALE,
            win=WIN, hop=HOP, nfft=NFFT, mels=MELS, mfcc=0,
            feat=True, store="psram", max_bytes=len(payload),
            speed=1.0, samples_per_packet=SPP,
        )
        wall_s = time.perf_counter() - t0
        bd = r["board"] or {}

        print(f"\n=== Full 144-Clip Zero-Loss Audit (wall={wall_s:.2f} s) ===")
        print(f"  packets_sent       : {r['packets_sent']:,}  (predicted {pred_packets:,})")
        print(f"  board frames_ok    : {bd.get('frames_ok', -1):,}  (predicted {pred_packets + 1:,})")
        print(f"  board seq_gaps     : {bd.get('seq_gaps', -1)}")
        print(f"  board bad_crc      : {bd.get('bad_crc', -1)}")
        print(f"  board uart_errors  : {bd.get('uart_errors', -1)}")
        print(f"  board samples      : {bd.get('samples', -1):,}  (predicted {pred_samples:,})")
        print(f"  board stored       : {bd.get('stored', -1):,} B (store_full={bd.get('store_full', -1)})")
        print(f"  expected_features  : {r['expected_features']:,}  (predicted {pred_frames:,})")
        print(f"  received_features  : {len(r['features']):,}  (lost={r['lost_features']}, bad_crc_back={r['bad_crc_back']})")
        print(f"  compute_us         : avg={bd.get('avg_us', 0):,} us | max={bd.get('max_us', 0):,} us")
        if len(r["lag_s"]):
            print(f"  lag_s              : avg={np.mean(r['lag_s']):.4f} s | max={np.max(r['lag_s']):.4f} s")

        # Label every frame using first_sample, dropping frames that straddle two clips
        feats = r["features"]
        fsamp = r["first_sample"]
        keep_idx = []
        clip_ids = []
        labels = []
        straddled = 0
        for i, s0 in enumerate(fsamp):
            c_start = int(s0) // FS
            c_end = (int(s0) + WIN - 1) // FS
            if c_start != c_end or c_start >= n_clips:
                straddled += 1
                continue
            keep_idx.append(i)
            cid, lab = clips[c_start]
            clip_ids.append(cid)
            labels.append(lab)

        keep_idx = np.array(keep_idx, dtype=np.int64)
        ds_feats = feats[keep_idx].astype(np.float32)
        ds_labels = np.array(labels)
        ds_clip_ids = np.array(clip_ids, dtype=np.int32)
        ds_first_sample = fsamp[keep_idx].astype(np.int64)

        out_path = "team_16_dataset.npz"
        np.savez_compressed(
            out_path,
            features=ds_feats,
            labels=ds_labels,
            clip_ids=ds_clip_ids,
            first_sample=ds_first_sample,
            classes=np.array(CLASSES),
            fs=FS, fmt=FMT, scale=SCALE, win=WIN, hop=HOP, nfft=NFFT, mels=MELS,
        )

        print(f"\n=== Labelled Dataset Saved: {out_path} ===")
        print(f"  Total received frames : {len(feats):,}")
        print(f"  Dropped straddling    : {straddled:,} (frames crossing a 1 s clip boundary)")
        print(f"  Kept pure frames      : {len(ds_feats):,}  shape={ds_feats.shape}")
        print("  Frames per class:")
        for cls in CLASSES:
            cnt = int(np.sum(ds_labels == cls))
            print(f"    {cls:<10}: {cnt:,}")
    finally:
        b.close()


def main():
    ap = argparse.ArgumentParser(description="Mission 4: Loss accounting and dataset builder")
    ap.add_argument("--port", required=True, help="Serial port path (COM port recommended)")
    ap.add_argument("action", choices=["skip-test", "com-limit", "build-dataset"])
    args = ap.parse_args()

    if args.action == "skip-test":
        cmd_skip_test(args.port)
    elif args.action == "com-limit":
        cmd_com_limit(args.port)
    elif args.action == "build-dataset":
        cmd_build_dataset(args.port)


if __name__ == "__main__":
    main()
