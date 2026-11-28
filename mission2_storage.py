"""
mission2_storage.py -- Mission 2 Part B: SRAM limit, PSRAM, LittleFS SAVE, and power-cut check
AI255TBD Edge AI, Module 2 ("The Doorbell's Ears")

Subcommands:
    sram-test        Step 1: binary-search max recording in SRAM, then test PSRAM
    save-all         Step 3: stream all 144 Team 16 clips (16 kHz, aa=True, i16, S=1.0)
                             to PSRAM and call SAVE to write them to LittleFS flash
    verify-powercut  Step 4: after unplugging & replugging, check PSRAM CRC, Flash CRC,
                             and dump("flash") byte-for-byte against original payload

Usage:
    python mission2_storage.py --port /dev/cu.usbmodem5C830573291 sram-test
    python mission2_storage.py --port /dev/cu.usbmodem5C830573291 save-all
    python mission2_storage.py --port /dev/cu.usbmodem5C830573291 verify-powercut
"""

import argparse
import time
import zlib
import numpy as np

from board_link import Board
from team_audio import clip_list, get_clip
from audio_codec import pack

TEAM = 16
FS = 16000
FMT = "i16"
SCALE = 1.0
BPS = 2  # int16 = 2 bytes/sample


def build_team16_payload() -> bytes:
    """Build the exact 144-clip packed payload for Team 16 (16 kHz, antialias=True, i16, S=1.0)."""
    clips = clip_list(TEAM)
    parts = [get_clip(TEAM, cid, fs=FS, antialias=True) for cid, _ in clips]
    audio = np.concatenate(parts)
    return pack(audio, fmt=FMT, scale=SCALE)


def cmd_sram_test(port: str):
    board = Board(port, baud=921600)
    try:
        info = board.info()
        print("=== Board Info (before storage test) ===")
        for k in ("heap_free", "heap_largest", "psram_size", "psram_largest", "flash_chip", "fs_total"):
            print(f"  {k:<15}: {info.get(k, 0):,} bytes")

        # Binary search for the largest number of 16 kHz i16 samples that fits in SRAM.
        # Note: each sample = 2 bytes; heap_largest is the upper bound.
        lo_bytes = 0
        hi_bytes = info["heap_largest"] + 16384
        best_bytes = 0

        print("\n=== Finding longest 16 kHz i16 recording that fits in SRAM ===")
        while hi_bytes - lo_bytes > 2048:
            mid = ((lo_bytes + hi_bytes) // 2) & ~1  # even byte count (whole int16 samples)
            test_payload = np.zeros(mid // BPS, dtype="<i2").tobytes()
            try:
                r = board.stream(
                    test_payload, fs=FS, fmt=FMT, scale=SCALE,
                    feat=False, store="sram", max_bytes=mid, speed=0,
                )
                if r["board"] and r["board"]["stored"] == mid and r["board"]["store_full"] == 0:
                    best_bytes = mid
                    lo_bytes = mid
                    print(f"  [FIT]  {mid:>9,} bytes ({mid / (FS * BPS):.3f} s)")
                else:
                    hi_bytes = mid
                    print(f"  [FULL] {mid:>9,} bytes")
            except RuntimeError as e:
                hi_bytes = mid
                print(f"  [FAIL] {mid:>9,} bytes -> {e}")
            board.free()

        print(
            f"\n=> Max SRAM recording: ~{best_bytes:,} bytes "
            f"= {best_bytes / (FS * BPS):.3f} s of 16 kHz i16 "
            f"(all 144 clips need {144 * FS * BPS:,} bytes!)"
        )

        # Now try PSRAM with 10 seconds (320,000 bytes)
        print("\n=== Testing store='psram' (10 s = 320,000 bytes) ===")
        payload_10s = np.zeros(FS * 10, dtype="<i2").tobytes()
        try:
            r = board.stream(
                payload_10s, fs=FS, fmt=FMT, scale=SCALE,
                feat=False, store="psram", max_bytes=len(payload_10s), speed=0,
            )
            b = r["board"]
            print(f"  [OK] Stored {b['stored']:,} bytes in PSRAM (store_full={b['store_full']})")
        except RuntimeError as e:
            print(f"  [EXPECTED ERROR before Tools fix] {e}")
        finally:
            board.free()
    finally:
        board.close()


def cmd_save_all(port: str, baud: int):
    print(f"Building all 144 clips for Team {TEAM} ({FS} Hz, antialias=True, {FMT}, S={SCALE})...")
    payload = build_team16_payload()
    expected_crc = zlib.crc32(payload) & 0xFFFFFFFF
    print(f"  Payload size : {len(payload):,} bytes ({len(payload) / (1024*1024):.2f} MiB)")
    print(f"  Expected CRC : {expected_crc:08x}\n")

    board = Board(port, baud=921600)
    try:
        info = board.info()
        print(f"Board psram_largest = {info['psram_largest']:,} B | fs_total = {info['fs_total']:,} B")
        if info["psram_largest"] < len(payload):
            raise RuntimeError("PSRAM too small or disabled! Enable Tools > PSRAM: OPI PSRAM.")
        if info["fs_total"] < len(payload):
            raise RuntimeError("LittleFS partition too small! Check Flash Size & Partition Scheme.")

        if baud != 921600:
            board.set_baud(baud)

        print(f"\nStreaming {len(payload):,} bytes to PSRAM at {baud:,} baud (speed=0, feat=False)...")
        t0 = time.perf_counter()
        r = board.stream(
            payload, fs=FS, fmt=FMT, scale=SCALE,
            feat=False, store="psram", max_bytes=len(payload), speed=0,
        )
        t_stream = time.perf_counter() - t0
        b = r["board"]
        print(
            f"  Stream done in {t_stream:.1f} s | stored={b['stored']:,} B | "
            f"gaps={b['seq_gaps']} bad_crc={b['bad_crc']} store_full={b['store_full']}"
        )

        psram_crc = board.crc("psram")
        print(f"  PSRAM CRC    : {psram_crc['crc']:08x} (n={psram_crc['n']:,}) -> "
              f"{'MATCH' if psram_crc['crc'] == expected_crc else 'MISMATCH!'}")

        print("\nCalling SAVE (copying PSRAM -> LittleFS /rec.bin)...")
        save_res = board.save()
        print(
            f"  SAVE reply   : n={save_res['n']:,} B | "
            f"time={save_res['us']/1e6:.2f} s | crc={save_res['crc']:08x}"
        )

        flash_crc = board.crc("flash")
        print(f"  Flash CRC    : {flash_crc['crc']:08x} (n={flash_crc['n']:,}) -> "
              f"{'MATCH' if flash_crc['crc'] == expected_crc else 'MISMATCH!'}")
        print("\nNow UNPLUG the board, wait 2 seconds, REPLUG it, and run `verify-powercut`!")
    finally:
        try:
            if baud != 921600:
                board.set_baud(921600)
        except Exception:
            pass
        board.close()


def cmd_verify_powercut(port: str, baud: int):
    print(f"Recomputing Team {TEAM} expected payload & CRC locally...")
    payload = build_team16_payload()
    expected_crc = zlib.crc32(payload) & 0xFFFFFFFF
    print(f"  Expected     : n={len(payload):,} B | crc={expected_crc:08x}\n")

    board = Board(port, baud=921600)
    try:
        if baud != 921600:
            board.set_baud(baud)

        psram_crc = board.crc("psram")
        flash_crc = board.crc("flash")
        print(f"  After power cut — PSRAM CRC : n={psram_crc['n']:,} B | crc={psram_crc['crc']:08x}")
        print(f"  After power cut — Flash CRC : n={flash_crc['n']:,} B | crc={flash_crc['crc']:08x}")

        print(f"\nDumping flash ({flash_crc['n']:,} bytes) back to laptop at {baud:,} baud...")
        t0 = time.perf_counter()
        dumped = board.dump("flash")
        dt = time.perf_counter() - t0
        dump_crc = zlib.crc32(dumped) & 0xFFFFFFFF
        print(f"  Dumped       : n={len(dumped):,} B in {dt:.1f} s | crc={dump_crc:08x}")
        print(f"  Exact match? : {'YES — 100% identical!' if dumped == payload else 'NO — MISMATCH!'}")
    finally:
        try:
            if baud != 921600:
                board.set_baud(921600)
        except Exception:
            pass
        board.close()


def main():
    ap = argparse.ArgumentParser(description="Mission 2 Part B: SRAM, PSRAM, and Flash persistence")
    ap.add_argument("--port", required=True, help="Serial port path (use COM port)")
    ap.add_argument("--baud", type=int, default=2000000, help="Baud rate for save-all / verify-powercut")
    ap.add_argument("action", choices=["sram-test", "save-all", "verify-powercut"])
    args = ap.parse_args()

    if args.action == "sram-test":
        cmd_sram_test(args.port)
    elif args.action == "save-all":
        cmd_save_all(args.port, args.baud)
    elif args.action == "verify-powercut":
        cmd_verify_powercut(args.port, args.baud)


if __name__ == "__main__":
    main()
