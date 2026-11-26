"""
mission1_packets.py -- Mission 1 (TODO 5): Effect of samples_per_packet on throughput
AI255TBD Edge AI, Module 2 ("The Doorbell's Ears")

Sweeps samples_per_packet = [8, 64, 320, 1024] at speed=0 (feat=False, store="none")
for 16 kHz int16 audio, where every frame carries 13 bytes of header + CRC overhead.

Usage:
    python mission1_packets.py --port /dev/cu.usbmodem5C830573291 --baud 921600 --seconds 3 --label COM-921k
    python mission1_packets.py --port /dev/cu.usbmodem112101 --seconds 0.5 --label USB
"""

import argparse
import numpy as np

from board_link import Board

PACKET_SIZES = [8, 64, 320, 1024]
FS = 16000
BPS = 2               # int16 = 2 bytes/sample
HEADER_CRC_BYTES = 13  # 2 magic + 1 type + 4 seq + 2 len + 4 crc32


def measure_once(board: Board, payload: bytes, spp: int) -> dict:
    r = board.stream(
        payload,
        fs=FS,
        fmt="i16",
        feat=False,
        store="none",
        speed=0,
        samples_per_packet=spp,
    )
    b = r["board"]
    if b is None:
        raise RuntimeError("Board did not return a stream summary (timed out?)")

    board_s = b["ms"] / 1000.0
    rx_payload_bytes = b["samples"] * BPS
    rx_wire_bytes = rx_payload_bytes + HEADER_CRC_BYTES * b["frames_ok"]

    return {
        "rx_payload_bps": rx_payload_bytes / board_s if board_s > 0 else 0.0,
        "rx_wire_bps": rx_wire_bytes / board_s if board_s > 0 else 0.0,
        "frames_ok": b["frames_ok"],
        "packets_sent": r["packets_sent"],
        "seq_gaps": b["seq_gaps"],
        "bad_crc": b["bad_crc"],
        "why": b.get("why", "?"),
    }


def main():
    ap = argparse.ArgumentParser(description="Mission 1 (TODO 5): Packet-size sweep")
    ap.add_argument("--port", required=True, help="Serial port path")
    ap.add_argument("--baud", type=int, default=921600, help="UART baud rate (ignored on USB)")
    ap.add_argument("--seconds", type=float, default=3.0, help="Audio duration per run (use 0.5 for USB)")
    ap.add_argument("--runs", type=int, default=3, help="Timed runs per packet size (after 1 warm-up)")
    ap.add_argument("--label", default="", help="Friendly label for header")
    args = ap.parse_args()

    # Round sample count to a multiple of 1024 so every packet size divides evenly
    n_samples = max(1024, (int(FS * args.seconds) // 1024) * 1024)
    payload = np.zeros(n_samples, dtype="<i2").tobytes()

    label = args.label or f"{args.port}@{args.baud}"
    print(f"\n=== Packet Size Sweep ({label}, {len(payload):,} payload bytes) ===")
    print(
        f"{'Smp/pkt':>7} | {'Pay+Hdr B':>9} | {'Eff %':>6} | {'Rx Payload B/s':>15} | "
        f"{'Rx Wire B/s':>12} | {'Frames OK':>11} | {'Gaps':>4} {'CRC':>4} | {'Why'}"
    )
    print("-" * 98)

    board = Board(args.port, baud=921600)
    try:
        if args.baud != 921600:
            board.set_baud(args.baud)

        for spp in PACKET_SIZES:
            pay_b = spp * BPS
            wire_b = pay_b + HEADER_CRC_BYTES
            eff = 100.0 * pay_b / wire_b

            # Warm-up run
            measure_once(board, payload, spp)

            results = [measure_once(board, payload, spp) for _ in range(args.runs)]
            avg_pay = np.mean([x["rx_payload_bps"] for x in results])
            avg_wire = np.mean([x["rx_wire_bps"] for x in results])
            ok_sum = sum(x["frames_ok"] for x in results)
            sent_sum = sum(x["packets_sent"] + 1 for x in results)
            gaps_sum = sum(x["seq_gaps"] for x in results)
            crc_sum = sum(x["bad_crc"] for x in results)
            whys = ",".join(sorted({str(x["why"]) for x in results}))

            print(
                f"{spp:>7d} | {wire_b:>9d} | {eff:>5.1f}% | {avg_pay:>15,.1f} | "
                f"{avg_wire:>12,.1f} | {ok_sum:>5d}/{sent_sum:<5d} | "
                f"{gaps_sum:>4d} {crc_sum:>4d} | {whys}"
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
