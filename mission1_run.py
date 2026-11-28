"""
mission1_run.py -- Automated Benchmarking for Mission 1
Supports running on both ports or on a single port at a time.
"""
import sys
import time
import argparse
import numpy as np
import matplotlib.pyplot as plt
from board_link import Board

def generate_dummy_payload(seconds=3.0, fs=16000, fmt="i16"):
    n_samples = int(seconds * fs)
    if fmt == "f32":
        x = (np.random.uniform(-0.5, 0.5, n_samples)).astype("<f4")
        return x.tobytes()
    elif fmt == "i16":
        x = (np.random.randint(-16000, 16000, n_samples)).astype("<i2")
        return x.tobytes()
    elif fmt == "i8":
        x = (np.random.randint(-64, 64, n_samples)).astype("<i1")
        return x.tobytes()
    else:
        raise ValueError(f"Unknown format: {fmt}")

def benchmark_max_speed(port, baud=921600, seconds=3.0, set_board_baud=False):
    print(f"\n--- Testing Max Speed on {port} at {baud} baud (speed=0) ---")
    # Always connect at default 921600 first if changing UART baud
    if set_board_baud and baud != 921600:
        b = Board(port, baud=921600)
        try:
            b.set_baud(baud)
        except Exception:
            b.close()
            b = Board(port, baud=baud)
    else:
        b = Board(port, baud=baud)

    try:
        payload = generate_dummy_payload(seconds=seconds, fs=16000, fmt="i16")
        n_bytes = len(payload)
        
        t0 = time.perf_counter()
        res = b.stream(payload, fs=16000, fmt="i16", feat=False, store="none", speed=0, samples_per_packet=320)
        t1 = time.perf_counter()
        
        dur = t1 - t0
        speed_kb = (n_bytes / dur) / 1024.0
        print(f"Sent {n_bytes} bytes in {dur:.3f} s -> {speed_kb:.2f} KB/s ({n_bytes/dur:.1f} B/s)")
        print(f"Board summary: {res.get('board')}")
        
        # Reset back to default 921600 if we changed it
        if set_board_baud and baud != 921600:
            try:
                b.set_baud(921600)
            except Exception:
                pass
        return speed_kb
    finally:
        b.close()

def benchmark_packet_sizes(port, baud=921600, packet_sizes=(8, 64, 320, 1024)):
    print(f"\n--- Testing Packet Sizes on {port} (speed=0) ---")
    results = {}
    b = Board(port, baud=baud)
    try:
        for spp in packet_sizes:
            payload = generate_dummy_payload(seconds=2.0, fs=16000, fmt="i16")
            n_bytes = len(payload)
            t0 = time.perf_counter()
            res = b.stream(payload, fs=16000, fmt="i16", feat=False, store="none", speed=0, samples_per_packet=spp)
            t1 = time.perf_counter()
            dur = t1 - t0
            speed_kb = (n_bytes / dur) / 1024.0
            results[spp] = speed_kb
            print(f"  samples_per_packet = {spp:4d}: {speed_kb:6.2f} KB/s ({dur:.3f} s)")
        return results
    finally:
        b.close()

def benchmark_realtime(port, baud=921600, set_board_baud=False):
    print(f"\n--- Testing Real-Time Table on {port} at baud={baud} (speed=1.0) ---")
    configs = [
        ("16kHz f32", 16000, "f32"),
        ("16kHz i16", 16000, "i16"),
        ("16kHz i8",  16000, "i8"),
        ("8kHz i16",   8000, "i16"),
        ("8kHz i8",    8000, "i8"),
    ]
    if set_board_baud and baud != 921600:
        b = Board(port, baud=921600)
        try:
            b.set_baud(baud)
        except Exception:
            b.close()
            b = Board(port, baud=baud)
    else:
        b = Board(port, baud=baud)

    table = {}
    try:
        for name, fs, fmt in configs:
            payload = generate_dummy_payload(seconds=2.0, fs=fs, fmt=fmt)
            t0 = time.perf_counter()
            try:
                res = b.stream(payload, fs=fs, fmt=fmt, feat=False, store="none", speed=1.0, samples_per_packet=320)
                t1 = time.perf_counter()
                dur = t1 - t0
                summary = res.get("board", {})
                gaps = summary.get("seq_gaps", 0) if summary else 0
                bad = summary.get("bad_crc", 0) if summary else 0
                ok = (gaps == 0 and bad == 0 and dur >= 1.8)
                table[name] = "YES" if ok else f"FAIL (gaps={gaps})"
                print(f"  {name:10s}: {'YES' if ok else 'FAIL'} (elapsed={dur:.2f}s, gaps={gaps}, bad={bad})")
            except Exception as e:
                table[name] = f"FAIL ({e})"
                print(f"  {name:10s}: FAIL ({e})")
        if set_board_baud and baud != 921600:
            try:
                b.set_baud(921600)
            except Exception:
                pass
        return table
    finally:
        b.close()

def main():
    parser = argparse.ArgumentParser(description="Run Mission 1 Benchmarks")
    parser.add_argument("--port", type=str, default="COM14", help="Target serial port to benchmark")
    parser.add_argument("--is-com", action="store_true", help="Set this flag if testing the UART / COM port")
    args = parser.parse_args()

    print("==========================================================")
    print("MISSION 1 BENCHMARKING")
    print(f"Target Port: {args.port} (Type: {'COM / UART' if args.is_com else 'Native USB'})")
    print("==========================================================")

    if args.is_com:
        # First test at default 921600
        s921 = benchmark_max_speed(args.port, baud=921600, set_board_baud=False)
        # Then test at 115200
        s115 = benchmark_max_speed(args.port, baud=115200, set_board_baud=True)
        # Then test at 2000000
        s2m = benchmark_max_speed(args.port, baud=2000000, set_board_baud=True)

        print("\nReal-Time Check at 115200 baud:")
        benchmark_realtime(args.port, baud=115200, set_board_baud=True)
        print("\nReal-Time Check at 921600 baud:")
        benchmark_realtime(args.port, baud=921600, set_board_baud=False)
    else:
        # Native USB
        spd = benchmark_max_speed(args.port, baud=921600)
        print("\nReal-Time Check on Native USB:")
        benchmark_realtime(args.port, baud=921600)
        print("\nTesting Packet Sizes on Native USB:")
        pkt_res = benchmark_packet_sizes(args.port, baud=921600)

if __name__ == "__main__":
    main()
