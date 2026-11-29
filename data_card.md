# Data Card: Team 16 Smart Doorbell Log-Mel Dataset (`team_16_dataset.npz`)

**Course:** AI255TBD Edge AI · Module 2 ("The Doorbell's Ears")  
**Team:** Team 16 (Team MH — Rachit Mittal, Sambhav Badaya, Rishi Agarwal, Samith D)  
**Hardware:** ESP32-S3-DevKitC-1 N16R8 (240 MHz, 8 MB OPI PSRAM, 16 MB Flash)

## 1. Source
Generated via `team_audio.py` (`team=16`) from `speech_pool.npz` (synthesised speech across multiple voices, accents, speeds, and pitches), mixed with Team 16's fixed room acoustics: ambient noise, **50.0 Hz** mains hum (`-40.0 dB`), and a **6,186.0 Hz** switching-regulator whine (`-24.8 dB`). Contains **144 one-second clips** (24 clips per class across `on`, `off`, `stop`, `go`, `_unknown`, `_silence`).

## 2. Stream & Feature Settings
- **Audio capture:** `fs = 16,000 Hz`, `antialias = True`, `fmt = i16` (little-endian signed 16-bit), `scale = 1.0` (`4,608,000 bytes` total).
- **Transport:** COM UART bridge (`/dev/cu.usbmodem5C830573291`) at `921,600 baud`, `speed = 1.0` (real time, wall time `144.07 s`), `samples_per_packet = 320` (20 ms), `store = psram`.
- **On-board features:** `win = 480` (30 ms, symmetric Hann), `hop = 320` (20 ms), `nfft = 512` (in-place Radix-2 FFT), `40` HTK log-mel bands (`20 Hz – 8,000 Hz`), `10·log10(max(m, 1e-10))`. Average on-board compute: `1,718 µs/frame` (`max = 1,866 µs`, 8.6% of the `20,000 µs` budget); max lag `23.9 ms`.

## 3. Dataset Composition & Frames per Class
- **Arrays stored in `team_16_dataset.npz`:** `features` `(7056, 40)` `float32`, `labels` `(7056,)`, `clip_ids` `(7056,)` `int32`, `first_sample` `(7056,)` `int64`, plus stream metadata.
- **Boundary handling:** Of the `7,199` whole frames returned by the board, **143 frames straddled two consecutive 1 s clips** (`first_sample // 16000 != (first_sample + 479) // 16000`) and were dropped to avoid mixing acoustic energy from two different classes.
- **Pure frames kept:** **7,056 frames** — **1,176 frames per class** (`49` frames/clip × `24` clips/class) for each of `on`, `off`, `stop`, `go`, `_unknown`, and `_silence`.

## 4. Loss Accounting (What Was Lost & How We Know)
**Zero packets, samples, or feature frames were lost:**
- `packets_sent = 7,200` vs `board["frames_ok"] = 7,201` (7,200 data + 1 `END` frame).
- `seq_gaps = 0`, `bad_crc = 0`, `uart_errors = 0`, `bad_crc_back = 0`, `store_full = 0`.
- `board["samples"] = 2,304,000` (exact match to `144 × 16,000`) and `board["stored"] = 4,608,000 B` (CRC-32 verified `586c50c6` in PSRAM before power cut and in Flash after power cycle; PSRAM is volatile and wiped to `n=0, crc=00000000` on replug).
- `received_features = 7,199` vs `expected_features = 7,199` (`lost_features = 0`).
- Sequence-gap resilience was independently verified using `skip=(10, 11, 200)`: our firmware resets the sliding window and anchors `first_sample` to `seq * pktSamples`, pinpointing `[10, 11, 200]` with zero downstream label drift.

## 5. Known Problems & Limitations
- **Persistent room artifacts:** Every frame carries Team 16's `50 Hz` hum (mel bands 0–1) and `6,186 Hz` regulator whine (mel bands 36–37).
- **Synthetic speech & small size:** Only 24 one-second synthesised clips per class (144 s total), not real human microphones in diverse outdoor weather/traffic noise.
- **Frame-level silence inside word clips:** Because each spoken word occupies only ~0.3–0.6 s of its 1.0 s clip, many frames labelled with a command word actually contain background room noise before/after the word.

## 6. Out-of-Scope Uses (Do Not Use For)
- Do **not** deploy a model trained solely on this dataset to a real outdoor doorbell without real-microphone, multi-environment, and real-speaker data (it will overfit to synthetic voices and Team 16's specific `6,186 Hz` whine).
- Do **not** use for speaker identification, continuous conversational ASR, noisy street-level wake-word detection, or safety-critical/security access control.
