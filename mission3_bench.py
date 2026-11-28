"""
mission3_bench.py -- Benchmark Starter vs Optimized Features on Board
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
        compute_us = r.get("compute_us", None)
        lag_s = r.get("lag_s", None)

        print(f"  Wall time: {t1 - t0:.2f} s (expected {duration_s:.2f} s)")
        if bd:
            print(f"  Board summary: max_us={bd.get('max_us')} us, avg_us={bd.get('avg_us')} us, "
                  f"features_sent={bd.get('features')}, seq_gaps={bd.get('seq_gaps')}, bad_crc={bd.get('bad_crc')}")
        if compute_us is not None and len(compute_us) > 0:
            print(f"  Compute time per frame (from {len(compute_us)} frames):")
            print(f"    Average : {np.mean(compute_us):.1f} us ({np.mean(compute_us)/1000.0:.2f} ms)")
            print(f"    Max     : {np.max(compute_us):.1f} us ({np.max(compute_us)/1000.0:.2f} ms)")
            print(f"    Min     : {np.min(compute_us):.1f} us ({np.min(compute_us)/1000.0:.2f} ms)")
        if lag_s is not None and len(lag_s) > 0:
            print(f"  Lag (lateness) per frame:")
            print(f"    Average lag : {np.mean(lag_s):.3f} s")
            print(f"    Final lag   : {lag_s[-1]:.3f} s")
            print(f"    Max lag     : {np.max(lag_s):.3f} s")
            print(f"  --> Is the board keeping up? {'YES (Keeping up)' if lag_s[-1] < 0.1 else 'NO (Lagging severely!)'}")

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

    # 10 s stream at speed=1.0 with 40 log-mels
    stream_bench(args.port, baud=args.baud, duration_s=10.0, feat=True,
                 win=480, hop=320, nfft=512, mels=40, mfcc=0, speed=1.0)


if __name__ == "__main__":
    main()
