"""
mission1_realtime.py -- Mission 1 (TODO 4): Real-time capability table at speed=1
AI255TBD Edge AI, Module 2 ("The Doorbell's Ears")

Tests whether a given port (and baud rate) can sustain real-time audio streaming
(speed=1.0, feat=False, store="none") for all 5 required (fs, fmt) combinations:
    16 kHz f32, 16 kHz i16, 16 kHz i8, 8 kHz i16, 8 kHz i8.

Usage:
    python mission1_realtime.py --port /dev/cu.usbmodem5C830573291 --baud 115200 --label COM-115k
    python mission1_realtime.py --port /dev/cu.usbmodem5C830573291 --baud 921600 --label COM-921k
    python mission1_realtime.py --port /dev/cu.usbmodem5C830573291 --baud 2000000 --label COM-2M
    python mission1_realtime.py --port /dev/cu.usbmodem112101 --label USB
"""

import argparse
import numpy as np

from board_link import Board

CASES = [
    (16000, "f32", "<f4", 4),
    (16000, "i16", "<i2", 2),
    (16000, "i8",  np.int8, 1),
    (8000,  "i16", "<i2", 2),
    (8000,  "i8",  np.int8, 1),
]
SAMPLES_PER_PACKET = 320


def main():
    ap = argparse.ArgumentParser(description="Mission 1 (TODO 4): Real-time streaming table")
    ap.add_argument("--port", required=True, help="Serial port path")
    ap.add_argument("--baud", type=int, default=921600, help="UART baud rate (ignored on native USB)")
    ap.add_argument("--label", default="", help="Friendly label for table header")
    ap.add_argument("--seconds", type=float, default=2.0, help="Audio duration per case (seconds)")
    args = ap.parse_args()

    label = args.label or f"{args.port}@{args.baud}"
    print(f"\n=== Real-Time Table at speed=1 ({label}) ===")
    print(
        f"{'Format':<12} | {'Req B/s':>9} | {'Board s':>8} | {'Audio s':>7} | "
        f"{'Rx B/s':>10} | {'Gaps':>4} {'CRC':>4} {'UART':>4} | {'Why':<7} | {'Real-time?'}"
    )
    print("-" * 98)

    board = Board(args.port, baud=921600)
    try:
        if args.baud != 921600:
            board.set_baud(args.baud)

        for fs, fmt, dtype, bps in CASES:
            n_samples = int(fs * args.seconds)
            payload = np.zeros(n_samples, dtype=dtype).tobytes()
            req_bps = fs * bps

            r = board.stream(
                payload,
                fs=fs,
                fmt=fmt,
                feat=False,
                store="none",
                speed=1.0,
                samples_per_packet=SAMPLES_PER_PACKET,
            )
            b = r["board"]
            if b is None:
                print(f"{fs//1000}kHz {fmt:<6} | {req_bps:>9,d} | {'TIMEOUT':>8} | {args.seconds:>7.2f} | {'-':>10} |    -    -    - | none    | NO")
                continue

            board_s = b["ms"] / 1000.0
            rx_bps = (b["samples"] * bps) / board_s if board_s > 0 else 0.0
            why = b.get("why", "?")

            # Real-time requires BOTH:
            # 1) Zero dropped/corrupted packets and clean END
            # 2) Board finished in ~audio_seconds (did not fall behind real time)
            zero_loss = (
                why == "end"
                and b["frames_ok"] == r["packets_sent"] + 1
                and b["seq_gaps"] == 0
                and b["bad_crc"] == 0
                and b["uart_errors"] == 0
            )
            kept_up = board_s <= args.seconds * 1.15
            verdict = "YES" if (zero_loss and kept_up) else "NO"

            print(
                f"{fs//1000}kHz {fmt:<6} | {req_bps:>9,d} | {board_s:>8.2f} | {args.seconds:>7.2f} | "
                f"{rx_bps:>10,.1f} | {b['seq_gaps']:>4d} {b['bad_crc']:>4d} {b['uart_errors']:>4d} | "
                f"{why:<7} | {verdict}"
            )
    finally:
        try:
            if args.baud != 921600:
                board.set_baud(921600)
        except Exception:
            pass
        board.close()


if __name__ == "__main__":
    main()
