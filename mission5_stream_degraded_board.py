"""
mission5_stream_degraded_board.py
Streams the 3 degraded audio settings to the ESP32-S3 board to collect 100% board-measured features:
  1. 16 kHz int8, S = 1.0 (antialias=True)
  2. 16 kHz int8, S = 0.25 (antialias=True)
  3. 8 kHz int16, S = 1.0 (antialias=False)
Streams each full continuous audio payload in one session at speed=0.0 and saves
results to 'mission5_board_degraded_dataset.npz'.
"""

import sys
import time
import numpy as np
from team_audio import clip_list, get_clip
from audio_codec import pack
from board_link import Board
import serial.tools.list_ports

TEAM = 16
BAUD = 921600

def find_esp32_port():
    ports = serial.tools.list_ports.comports()
    for p in ports:
        desc = p.description.lower()
        if "ch34" in desc or "cp210" in desc or "uart" in desc or "serial" in desc:
            if "bluetooth" not in desc:
                return p.device
    return "COM14"

def main():
    port = sys.argv[1] if len(sys.argv) > 1 else find_esp32_port()
    clips = clip_list(TEAM)
    print(f"ESP32 Port: {port} @ {BAUD} baud")
    print(f"Total clips to stream per setting: {len(clips)}\n")

    settings = [
        {"name": "i8_s10", "fs": 16000, "fmt": "i8", "scale": 1.0, "antialias": True, "win": 480, "hop": 320},
        {"name": "i8_s025", "fs": 16000, "fmt": "i8", "scale": 0.25, "antialias": True, "win": 480, "hop": 320},
        {"name": "8k_noalias", "fs": 8000, "fmt": "i16", "scale": 1.0, "antialias": False, "win": 240, "hop": 160},
    ]

    results = {}

    for cfg in settings:
        tag = cfg["name"]
        fs = cfg["fs"]
        fmt = cfg["fmt"]
        scale = cfg["scale"]
        aa = cfg["antialias"]
        win = cfg["win"]
        hop = cfg["hop"]

        print(f"============================================================")
        print(f"Setting: {tag} (fs={fs}, fmt={fmt}, S={scale}, antialias={aa})")
        print(f"Concatenating audio across all {len(clips)} clips...")
        audio = np.concatenate([get_clip(TEAM, cid, fs=fs, antialias=aa) for cid, _ in clips])
        
        # Use pack() so it returns raw python bytes instead of a numpy array
        payload = pack(audio, fmt=fmt, scale=scale)

        print(f"Total audio: {len(audio):,} samples ({len(payload):,} bytes)")
        print(f"Connecting to {port}...")

        # Open dedicated connection per setting to ensure clean serial state
        b = Board(port, baud=BAUD, timeout=10.0)
        time.sleep(0.5)

        try:
            if not b.ping():
                print("Warning: Board did not respond to PING, attempting STREAM anyway...")

            print(f"Streaming {tag} to board at speed=0 (burst mode)...")
            t0 = time.perf_counter()
            r = b.stream(
                payload=payload,
                fs=fs,
                fmt=fmt,
                scale=scale,
                win=win,
                hop=hop,
                nfft=512,
                mels=40,
                mfcc=0,
                feat=True,
                store="none",
                speed=0.0,
                samples_per_packet=hop,
            )
            elapsed = time.perf_counter() - t0

            feats = r["features"]
            fsamp = r["first_sample"]
            bd = r["board"] or {}
            print(f"Done in {elapsed:.2f} s!")
            print(f"  Received feature frames: {len(feats):,} (expected {r['expected_features']:,})")
            print(f"  Lost features          : {r['lost_features']}")
            print(f"  Board bad CRC          : {bd.get('bad_crc', 0)}")
            print(f"  Board UART errors      : {bd.get('uart_errors', 0)}")

            results[f"feat_{tag}"] = feats
            results[f"first_sample_{tag}"] = fsamp

        finally:
            b.close()
            time.sleep(1.0)  # Brief pause between settings to let Windows release COM handle
        print()

    out_file = "mission5_board_degraded_dataset.npz"
    np.savez_compressed(out_file, **results)
    print(f"All 3 settings saved to '{out_file}' successfully!")

if __name__ == "__main__":
    main()
