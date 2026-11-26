"""
mission1_pipe.py -- Mission 1 (TODO 2): Measure raw link throughput vs. baud rate
AI255TBD Edge AI, Module 2 ("The Doorbell's Ears")

Usage:
    python mission1_pipe.py --port /dev/cu.usbmodem5C830573291 --label COM
    python mission1_pipe.py --port /dev/cu.usbmodem112101 --label USB --seconds 1
    python mission1_pipe.py --port /dev/cu.usbmodem112101 --label USB --seconds 5
"""

import argparse
import numpy as np

from board_link import Board

BAUD_RATES = [115200, 921600, 2000000]
FS = 16000
SAMPLES_PER_PACKET = 320
HEADER_CRC_BYTES = 13  # 2 magic + 1 type + 4 seq + 2 len + 4 crc32


def make_payload(seconds: int) -> bytes:
    """Create `seconds` of silent 16 kHz int16 audio (2 bytes/sample)."""
    return np.zeros(FS * seconds, dtype="<i2").tobytes()


def measure_once(board: Board, payload: bytes, samples_per_packet: int = SAMPLES_PER_PACKET) -> dict:
    """Stream payload at max speed (speed=0) with features and storage turned off."""
    r = board.stream(
        payload,
        fs=FS,
        fmt="i16",
        feat=False,
        store="none",
        speed=0,
        samples_per_packet=samples_per_packet,
    )
    b = r["board"]
    if b is None:
        raise RuntimeError("Board did not return a stream summary (timed out?)")

    board_s = b["ms"] / 1000.0
    send_s = r["send_seconds"]

    # Use samples ACTUALLY received by the board so dropped/corrupted packets
    # cannot artificially inflate throughput when board["ms"] stops advancing.
    rx_payload_bytes = b["samples"] * 2
    rx_wire_bytes = rx_payload_bytes + HEADER_CRC_BYTES * b["frames_ok"]

    return {
        "rx_payload_bps": rx_payload_bytes / board_s if board_s > 0 else 0.0,
        "rx_wire_bps": rx_wire_bytes / board_s if board_s > 0 else 0.0,
        "laptop_bps": r["bytes_sent"] / send_s if send_s > 0 else 0.0,
        "frames_ok": b["frames_ok"],
        "packets_sent": r["packets_sent"],
        "seq_gaps": b["seq_gaps"],
        "bad_crc": b["bad_crc"],
        "uart_errors": b["uart_errors"],
        "why": b.get("why", "?"),
    }


def main():
    ap = argparse.ArgumentParser(description="Mission 1 (TODO 2): Link speed vs baud rate")
    ap.add_argument("--port", required=True, help="Serial port path (from `python board_link.py ports`)")
    ap.add_argument("--label", default="", help="Friendly label for printout, e.g. COM or USB")
    ap.add_argument("--runs", type=int, default=3, help="Timed runs per baud rate (after 1 warm-up)")
    ap.add_argument(
        "--seconds",
        type=int,
        default=0,
        help="Fixed payload length in seconds for all baud rates (0 = auto per baud)",
    )
    args = ap.parse_args()

    label = args.label or args.port
    print(f"\n=== Speed vs. Baud Benchmark ({label} @ {args.port}) ===")
    print(
        f"{'Baud':>10} | {'Rx Payload B/s':>15} | {'Rx Wire B/s':>12} | "
        f"{'Laptop B/s':>11} | {'Frames OK':>11} | {'Gaps':>4} {'CRC':>4} | {'Why'}"
    )
    print("-" * 94)

    board = Board(args.port, baud=921600)
    try:
        for baud in BAUD_RATES:
            board.set_baud(baud)

            if args.seconds > 0:
                seconds = args.seconds
            else:
                seconds = 1 if baud <= 115200 else (5 if baud <= 921600 else 10)
            payload = make_payload(seconds)

            # Warm-up run
            measure_once(board, payload)

            results = [measure_once(board, payload) for _ in range(args.runs)]
            avg_rx_pay = np.mean([x["rx_payload_bps"] for x in results])
            avg_rx_wire = np.mean([x["rx_wire_bps"] for x in results])
            avg_laptop = np.mean([x["laptop_bps"] for x in results])
            ok_sum = sum(x["frames_ok"] for x in results)
            # Note: frames_ok includes the 1 END ('E') frame per run
            sent_sum = sum(x["packets_sent"] + 1 for x in results)
            total_gaps = sum(x["seq_gaps"] for x in results)
            total_crc = sum(x["bad_crc"] for x in results)
            whys = ",".join(sorted({str(x["why"]) for x in results}))

            print(
                f"{baud:>10,d} | {avg_rx_pay:>15,.1f} | {avg_rx_wire:>12,.1f} | "
                f"{avg_laptop:>11,.1f} | {ok_sum:>5d}/{sent_sum:<5d} | "
                f"{total_gaps:>4d} {total_crc:>4d} | {whys}"
            )
    finally:
        try:
            board.set_baud(921600)
        except Exception:
            pass
        board.close()


if __name__ == "__main__":
    main()
