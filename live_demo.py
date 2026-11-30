"""
live_demo.py -- One-continuous-run demo script for Assignment 2 Video Submission
AI255TBD Edge AI, Module 2 ("The Doorbell's Ears") · Team 16 (Team MH)

Follows the exact 7-step continuous demo checklist using our Commitment Memo settings:
  COM @ 921,600 baud | 16 kHz | antialias=True | int16 | S=1.0 | 40 log-mel (30/20 ms)

Steps shown in one continuous run:
  1. Connect to board & print info() (PSRAM + LittleFS partition size)
  2. Stream all 144 Team 16 clips (default speed=2.0x -> ~72 s; pass --speed 1.0 for 144 s)
  3. Print full board summary (frames_ok, bad_crc, seq_gaps, features, compute_us)
  4. SAVE PSRAM buffer to LittleFS /rec.bin (~75-90 s)
  5. Pause for physical UNPLUG & REPLUG on camera (press Enter once replugged)
  6. Verify CRC psram (n=0), CRC flash (586c50c6), and dump("flash") byte-for-byte match
  7. Print loss counts and open team_16_dataset.npz from disk showing frames per class

Usage:
    python live_demo.py --port /dev/cu.usbmodem5C830573291 --speed 2.0
    python live_demo.py --port /dev/cu.usbmodem5C830573291 --speed 1.0
"""

import argparse
import time
import zlib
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
SPP = 320
BAUD = 921600
DATASET_PATH = "team_16_dataset.npz"


def banner(step: str):
    print("\n" + "=" * 72)
    print(f"  {step}")
    print("=" * 72)


def main():
    ap = argparse.ArgumentParser(description="Team 16 Continuous Demo Video Runner")
    ap.add_argument("--port", required=True, help="COM port path (e.g. /dev/cu.usbmodem5C830573291)")
    ap.add_argument("--speed", type=float, default=2.0, help="Stream speed multiplier (1.0=144s, 2.0=72s)")
    args = ap.parse_args()

    # Pre-build the 144 Team 16 clips before starting the board timer
    clips = clip_list(TEAM)
    audio = np.concatenate([get_clip(TEAM, cid, fs=FS, antialias=True) for cid, _ in clips])
    payload = pack(audio, fmt=FMT, scale=SCALE)
    expected_crc = zlib.crc32(payload) & 0xFFFFFFFF

    # --------------------------------------------------------- STEP 1: info()
    banner("STEP 1: Board Connected — info() (PSRAM & LittleFS Flash)")
    b = Board(args.port, baud=BAUD)
    info = b.info()
    print(f"  Port            : {args.port} @ {BAUD:,} baud")
    print(f"  cpu_mhz         : {info['cpu_mhz']} MHz")
    print(f"  heap_largest    : {info['heap_largest']:,} B")
    print(f"  psram_size      : {info['psram_size']:,} B  (psram_largest = {info['psram_largest']:,} B)")
    print(f"  flash_chip      : {info['flash_chip']:,} B")
    print(f"  fs_total        : {info['fs_total']:,} B  (fs_used = {info['fs_used']:,} B)")

    # --------------------------------------------------------- STEP 2: Stream all 144 clips
    banner(f"STEP 2: Streaming All 144 Team 16 Clips (speed={args.speed}x, COM @ {BAUD:,} baud)")
    print(
        f"  Memo Settings   : fs={FS} Hz, antialias=True, fmt={FMT}, scale={SCALE}, "
        f"win={WIN}, hop={HOP}, nfft={NFFT}, mels={MELS}, store=psram"
    )
    print(f"  Payload         : {len(payload):,} bytes (Expected CRC32 = {expected_crc:08x})")
    print(f"  Streaming now (~{144.0 / args.speed:.0f} s)...")
    t0 = time.perf_counter()
    r = b.stream(
        payload, fs=FS, fmt=FMT, scale=SCALE,
        win=WIN, hop=HOP, nfft=NFFT, mels=MELS, mfcc=0,
        feat=True, store="psram", max_bytes=len(payload),
        speed=args.speed, samples_per_packet=SPP,
    )
    wall_s = time.perf_counter() - t0
    bd = r["board"] or {}

    # --------------------------------------------------------- STEP 3: Board summary & loss counts
    banner("STEP 3: Board Summary & Zero-Loss Accounting")
    print(f"  Stream wall time   : {wall_s:.2f} s  (speed={args.speed}x)")
    print(f"  packets_sent       : {r['packets_sent']:,} data packets")
    print(f"  board frames_ok    : {bd.get('frames_ok', -1):,} (7,200 data + 1 END)")
    print(f"  board bad_crc      : {bd.get('bad_crc', -1)}")
    print(f"  board seq_gaps     : {bd.get('seq_gaps', -1)}")
    print(f"  board uart_errors  : {bd.get('uart_errors', -1)}")
    print(f"  board samples      : {bd.get('samples', -1):,} / {len(audio):,}")
    print(f"  board stored       : {bd.get('stored', -1):,} B (store_full={bd.get('store_full', -1)})")
    print(f"  features received  : {len(r['features']):,} / {r['expected_features']:,} (lost={r['lost_features']}, bad_crc_back={r['bad_crc_back']})")
    print(f"  compute_us         : avg={bd.get('avg_us', 0):,} us | max={bd.get('max_us', 0):,} us  (budget=20,000 us)")

    # Save labelled dataset (dropping clip-straddling frames)
    feats, fsamp = r["features"], r["first_sample"]
    keep, cids, labs, straddled = [], [], [], 0
    for i, s0 in enumerate(fsamp):
        c0, c1 = int(s0) // FS, (int(s0) + WIN - 1) // FS
        if c0 != c1 or c0 >= len(clips):
            straddled += 1
            continue
        keep.append(i)
        cids.append(clips[c0][0])
        labs.append(clips[c0][1])
    keep = np.array(keep, dtype=np.int64)
    np.savez_compressed(
        DATASET_PATH,
        features=feats[keep].astype(np.float32),
        labels=np.array(labs),
        clip_ids=np.array(cids, dtype=np.int32),
        first_sample=fsamp[keep].astype(np.int64),
        classes=np.array(CLASSES),
        fs=FS, fmt=FMT, scale=SCALE, win=WIN, hop=HOP, nfft=NFFT, mels=MELS,
    )

    # --------------------------------------------------------- STEP 4: SAVE to Flash
    banner("STEP 4: SAVE Recording from PSRAM -> LittleFS Flash (/rec.bin)")
    psram_before = b.crc("psram")
    print(f"  PSRAM CRC before SAVE : {psram_before['crc']:08x} (n={psram_before['n']:,} B)")
    print("  Writing 4,608,000 B to NOR Flash (~75-90 s)...")
    save_res = b.save()
    print(
        f"  OK SAVE               : n={save_res['n']:,} B | "
        f"time={save_res['us']/1e6:.2f} s | crc={save_res['crc']:08x}"
    )
    b.close()

    # --------------------------------------------------------- STEP 5: Unplug & Replug
    banner("STEP 5: POWER-CUT TEST — UNPLUG & REPLUG THE BOARD NOW")
    print("  1. Physically UNPLUG the USB-C cable from the ESP32-S3 on camera.")
    print("  2. Wait 2-3 seconds, then REPLUG it into the COM port.")
    print("  3. Note this video timestamp for the Google Form!")
    input("\n  >>> Press ENTER once the board is plugged back in... ")
    time.sleep(1.5)

    # --------------------------------------------------------- STEP 6: dump("flash") + CRC check
    banner("STEP 6: Post-Power-Cut Verification — CRC & dump('flash')")
    b2 = Board(args.port, baud=BAUD)
    try:
        psram_after = b2.crc("psram")
        flash_after = b2.crc("flash")
        print(f"  After replug — PSRAM CRC : n={psram_after['n']:,} B | crc={psram_after['crc']:08x}  (volatile RAM wiped!)")
        print(f"  After replug — Flash CRC : n={flash_after['n']:,} B | crc={flash_after['crc']:08x}")
        print(f"  Dumping {flash_after['n']:,} B from Flash @ {BAUD:,} baud (~50 s)...")
        t_dump = time.perf_counter()
        dumped = b2.dump("flash")
        dt_dump = time.perf_counter() - t_dump
        dump_crc = zlib.crc32(dumped) & 0xFFFFFFFF
        print(f"  Dumped                   : {len(dumped):,} B in {dt_dump:.1f} s | crc={dump_crc:08x}")
        print(f"  Sent CRC vs Flash CRC    : {expected_crc:08x} vs {dump_crc:08x} -> "
              f"{'EXACT MATCH!' if dumped == payload else 'MISMATCH!'}")
    finally:
        b2.close()

    # --------------------------------------------------------- STEP 7: Open dataset & show frames/class
    banner(f"STEP 7: Dataset File Opened ({DATASET_PATH}) — Frames per Class")
    ds = np.load(DATASET_PATH, allow_pickle=False)
    print(f"  Keys in .npz       : {list(ds.keys())}")
    print(f"  features shape     : {ds['features'].shape}  dtype={ds['features'].dtype}")
    print(f"  Dropped straddling : {straddled} boundary frames (7,199 - 143 = 7,056 pure frames)")
    print("  Frames per class   :")
    for cls in CLASSES:
        print(f"    {cls:<10} : {int(np.sum(ds['labels'] == cls)):,}")
    print("\n=== DEMO COMPLETE ===")


if __name__ == "__main__":
    main()
