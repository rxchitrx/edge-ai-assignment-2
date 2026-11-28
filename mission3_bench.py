"""
mission3_bench.py -- Benchmark Starter vs Optimized Features on Board
Measures:
  1. 10 s audio stream at speed=1.0 with features enabled
  2. compute_us and lag_s
  3. Fastest speed with features off vs features on (bottleneck check)
  4. Compare win=25ms/hop=10ms 13 MFCCs vs 40 log-mel values
"""
import argparse
import time
import numpy as np

from board_link import Board
from team_audio import get_clip
from audio_codec import pack

TEAM = 16


def stream_bench(port: str, baud=921600, duration_s=10.0, feat=True,
                 win=480, hop=320, nfft=512, mels=40, mfcc=0, speed=1.0):
    b = Board(port, baud=baud)
    try:
        # Build duration_s of audio (repeat clip #0)
        clip = get_clip(TEAM, 0, fs=16000, antialias=True)
        n_repeats = int(np.ceil(duration_s))
        audio = np.tile(clip, n_repeats)[:int(duration_s * 16000)]
        payload = pack(audio, fmt="i16", scale=1.0)

        print(f"\n--- Streaming {duration_s:.1f}s audio at speed={speed} (feat={feat}, mels={mels}, mfcc={mfcc}) ---")
        t0 = time.perf_counter()
        r = b.stream(payload, fs=16000, fmt="i16", win=win, hop=hop, nfft=nfft,
                     mels=mels, mfcc=mfcc, feat=feat, store="none", speed=speed)
        t1 = time.perf_counter()

        bd = r.get("board", {})
        compute_us = r.get("compute_us", [])
        lag_s = r.get("lag_s", [])

        print(f"  Wall time: {t1 - t0:.2f} s")
        if bd:
            print(f"  Board stats: max_us={bd.get('max_us')} us, avg_us={bd.get('avg_us')} us, "
                  f"features_sent={bd.get('features')}, seq_gaps={bd.get('seq_gaps')}, bad_crc={bd.get('bad_crc')}")
        if compute_us:
            print(f"  Compute time per frame: avg = {np.mean(compute_us):.1f} us, max = {np.max(compute_us):.1f} us")
        if lag_s:
            print(f"  Lag (lateness) per frame: avg = {np.mean(lag_s):.3f} s, max = {np.max(lag_s):.3f} s")
            print(f"  Is keeping up: {'YES' if np.max(lag_s) < 0.1 else 'NO (Lagging)'}")

        return r
    finally:
        b.close()


def main():
    parser = argparse.ArgumentParser(description="Run Mission 3 Benchmarks")
    parser.add_argument("--port", required=True, help="Serial port to board")
    parser.add_argument("--baud", type=int, default=921600)
    args = parser.parse_args()

    print("==========================================================")
    print("MISSION 3 BOARD BENCHMARK")
    print(f"Port: {args.port} | Baud: {args.baud}")
    print("==========================================================")

    # 1. 10 s stream at speed=1.0 with 40 log-mels
    stream_bench(args.port, baud=args.baud, duration_s=10.0, feat=True,
                 win=480, hop=320, nfft=512, mels=40, mfcc=0, speed=1.0)

    # 2. win 25ms (400 samples) / hop 10ms (160 samples), 13 MFCCs
    print("\n[Testing 13 MFCCs at win=25ms (400), hop=10ms (160)]")
    stream_bench(args.port, baud=args.baud, duration_s=5.0, feat=True,
                 win=400, hop=160, nfft=512, mels=40, mfcc=13, speed=1.0)


if __name__ == "__main__":
    main()
