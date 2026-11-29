"""
mission3_bench.py -- Mission 3 Board Benchmarks (TODOs 3, 4, 5, 6)
AI255TBD Edge AI, Module 2 ("The Doorbell's Ears")

Measures:
  1. 10 s audio stream at speed=1.0 with 40 log-mel features + <= 0.05 dB check vs NumPy
  2. 25 ms / 10 ms (win=400, hop=160) with 13 MFCCs + return bandwidth + <= 0.05 dB check
  3. Fastest zero-loss `speed` with feat=False vs feat=True (pipe vs compute bottleneck)

Usage:
    python mission3_bench.py --port /dev/cu.usbmodem5C830573291
    python mission3_bench.py --port /dev/cu.usbmodem5C830573291 --baud 2000000
"""
import argparse
import time
import numpy as np

from board_link import Board
from team_audio import get_clip
from audio_codec import pack, unpack
from features_numpy import extract_features

TEAM = 16
FS = 16000
HEADER_CRC_BYTES = 13


def build_payload(duration_s: float) -> tuple[bytes, np.ndarray]:
    clip = get_clip(TEAM, 0, fs=FS, antialias=True)
    n_repeats = int(np.ceil(duration_s))
    audio = np.tile(clip, n_repeats)[: int(duration_s * FS)]
    payload = pack(audio, fmt="i16", scale=1.0)
    xhat = unpack(payload, fmt="i16", scale=1.0)
    return payload, xhat


def stream_bench(
    b: Board,
    duration_s: float = 10.0,
    feat: bool = True,
    win: int = 480,
    hop: int = 320,
    nfft: int = 512,
    mels: int = 40,
    mfcc: int = 0,
    speed: float = 1.0,
    verify_numpy: bool = True,
):
    payload, xhat = build_payload(duration_s)
    print(
        f"\n--- Streaming {duration_s:.1f}s @ speed={speed} "
        f"(feat={feat}, win={win}, hop={hop}, mels={mels}, mfcc={mfcc}) ---"
    )
    t0 = time.perf_counter()
    r = b.stream(
        payload, fs=FS, fmt="i16", scale=1.0,
        win=win, hop=hop, nfft=nfft, mels=mels, mfcc=mfcc,
        feat=feat, store="none", speed=speed,
    )
    t1 = time.perf_counter()

    bd = r.get("board") or {}
    compute_us = r["compute_us"]
    lag_s = r["lag_s"]
    dim = mfcc if mfcc else mels
    fps = FS / hop
    back_pay_bps = fps * (8 + 4 * dim)
    back_wire_bps = fps * (HEADER_CRC_BYTES + 8 + 4 * dim)

    print(f"  Wall time          : {t1 - t0:.2f} s  (board ms = {bd.get('ms', 0)} ms)")
    print(
        f"  Board stats        : avg_us={bd.get('avg_us')} us, max_us={bd.get('max_us')} us, "
        f"features={bd.get('features')}/{r['expected_features']}, "
        f"gaps={bd.get('seq_gaps')}, bad_crc={bd.get('bad_crc')}, uart_err={bd.get('uart_errors')}"
    )
    if len(compute_us):
        budget_us = 1e6 * hop / FS
        print(
            f"  Compute time/frame : avg={np.mean(compute_us):.1f} us, max={np.max(compute_us):.1f} us "
            f"(budget={budget_us:,.0f} us -> {100.0 * np.mean(compute_us) / budget_us:.1f}% used)"
        )
    if len(lag_s):
        print(
            f"  Lag (lateness)     : avg={np.mean(lag_s):.3f} s, max={np.max(lag_s):.3f} s -> "
            f"{'KEEPING UP' if np.max(lag_s) < 0.1 else 'LAGGING'}"
        )
    if feat:
        print(f"  Return bandwidth   : {back_pay_bps:,.0f} B/s payload | {back_wire_bps:,.0f} B/s wire")

    if feat and verify_numpy and len(r["features"]) == r["expected_features"]:
        ref = extract_features(xhat, fs=FS, win=win, hop=hop, nfft=nfft, mels=mels, mfcc=mfcc)
        diff = np.abs(r["features"] - ref)
        print(
            f"  vs NumPy (quant)   : mean={np.mean(diff):.5f} dB, max={np.max(diff):.5f} dB "
            f"-> {'PASS (<= 0.05 dB)' if np.max(diff) <= 0.05 else 'FAIL (> 0.05 dB)'}"
        )
    return r


def run_speed_sweep(b: Board, baud: int):
    payload, _ = build_payload(4.0)
    speeds = [1.0, 2.0, 2.5, 3.0, 4.0, 6.0, 8.0, 0.0]

    for feat_on in (False, True):
        tag = "feat=ON" if feat_on else "feat=OFF"
        print(f"\n=== Bottleneck Speed Sweep ({tag}, baud={baud:,}, 4.0 s audio) ===")
        print(
            f"{'Speed':>7} | {'Board s':>7} | {'Eff xRT':>7} | {'Avg us':>6} | "
            f"{'LostF':>5} | {'Gaps':>4} {'CRC':>4} {'UART':>4} | {'OK?'}"
        )
        print("-" * 74)
        for sp in speeds:
            r = b.stream(
                payload, fs=FS, fmt="i16", scale=1.0,
                win=480, hop=320, nfft=512, mels=40, mfcc=0,
                feat=feat_on, store="none", speed=sp,
            )
            bd = r.get("board") or {}
            bs = bd.get("ms", 0) / 1000.0
            eff_x = (4.0 / bs) if bs > 0 else 0.0
            zero_loss = (
                bd.get("why") == "end"
                and bd.get("frames_ok") == r["packets_sent"] + 1
                and bd.get("seq_gaps") == 0
                and bd.get("bad_crc") == 0
                and bd.get("uart_errors") == 0
                and r["lost_features"] == 0
                and r["bad_crc_back"] == 0
            )
            kept_up = True if sp == 0 else (bs <= (4.0 / sp) * 1.15)
            ok = "YES" if (zero_loss and kept_up) else "NO"
            sp_str = "max(0)" if sp == 0 else f"{sp:.1f}x"
            print(
                f"{sp_str:>7} | {bs:>7.2f} | {eff_x:>6.2f}x | {bd.get('avg_us', 0):>6,d} | "
                f"{r['lost_features']:>5d} | {bd.get('seq_gaps', -1):>4d} {bd.get('bad_crc', -1):>4d} "
                f"{bd.get('uart_errors', -1):>4d} | {ok}"
            )


def main():
    parser = argparse.ArgumentParser(description="Run Mission 3 Benchmarks")
    parser.add_argument("--port", required=True, help="Serial port to board")
    parser.add_argument("--baud", type=int, default=921600)
    args = parser.parse_args()

    print("==========================================================")
    print("MISSION 3 BOARD BENCHMARK (Accuracy + Configs + Bottleneck)")
    print(f"Port: {args.port} | Baud: {args.baud:,}")
    print("==========================================================")

    b = Board(args.port, baud=921600)
    try:
        if args.baud != 921600:
            b.set_baud(args.baud)

        # 1. 10 s @ speed=1.0, 30ms/20ms 40 log-mel + NumPy <= 0.05 dB check
        stream_bench(b, duration_s=10.0, feat=True, win=480, hop=320, nfft=512, mels=40, mfcc=0, speed=1.0)

        # 2. 5 s @ speed=1.0, 25ms/10ms 13 MFCCs + NumPy <= 0.05 dB check
        stream_bench(b, duration_s=5.0, feat=True, win=400, hop=160, nfft=512, mels=40, mfcc=13, speed=1.0)

        # 3. Fastest speed sweep: feat=OFF vs feat=ON (pipe vs compute bottleneck)
        run_speed_sweep(b, args.baud)
    finally:
        try:
            if args.baud != 921600:
                b.set_baud(921600)
        except Exception:
            pass
        b.close()


if __name__ == "__main__":
    main()
