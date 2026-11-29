# Edge AI Assignment 2 — Comprehensive Mission Records
**Course:** AI255TBD Edge AI · Module 2: Sensor Data Acquisition on the Board  
**Team 16 (Team MH):** Rachit Mittal, Sambhav Badaya, Rishi Agarwal, Samith D  
**Hardware Platform:** ESP32-S3-DevKitC-1 N16R8 (Xtensa dual-core LX7 @ 240 MHz, 16 MB Flash, 8 MB OPI PSRAM)  
**Submission Date:** November 29, 2026  

---

## Team Roles & Rotation Schedule
| Mission | Builder (Implementation) | Measurer (Benchmarking) | Skeptic (Verification) | Scribe (Documentation) |
|---|---|---|---|---|
| **Mission 1: The Pipe** | Rachit Mittal | Sambhav Badaya | Rishi Agarwal | Samith D |
| **Mission 2: What to Send & Where to Keep** | Sambhav Badaya | Rishi Agarwal | Samith D | Rachit Mittal |
| **Mission 3: Features on the Board** | Rishi Agarwal | Samith D | Rachit Mittal | Sambhav Badaya |
| **Mission 4: Loss Accounting & Dataset** | Samith D | Rachit Mittal | Sambhav Badaya | Rishi Agarwal |
| **Mission 5: Laptop vs Board Domain Shift** | Rachit Mittal | Rishi Agarwal | Sambhav Badaya | Samith D |

---

# MISSION 1: The Pipe (Data Rate & Data Type)

### 1. Aim
To predict, measure, and analyze the physical data transport throughput from a laptop host to the ESP32-S3 across the COM (UART bridge) and Native USB (USB CDC) ports, verify real-time streaming capability across audio formats, measure packet-framing overhead, and calculate return feature bandwidth.

### 2. Background
The ESP32-S3-DevKitC-1 exposes two USB-C ports:
- **COM Port (`/dev/cu.usbmodem5C830573291` / `COM14`):** Connects through a USB-to-UART bridge chip to ESP32-S3 `UART0` using 8N1 framing (1 start bit + 8 data bits + 1 stop bit = **10 bits/byte**).
- **Native USB Port (`/dev/cu.usbmodem112101` / `COM13`):** Connects directly to the ESP32-S3's internal USB Full-Speed (12 Mbps) Serial/JTAG peripheral. Software baud rate settings are virtual and ignored by hardware.

### 3. Prediction
1. **Audio Payload Bandwidth:**
   - $16\text{ kHz float32}$ (4 B): $64{,}000\text{ B/s}$ | $16\text{ kHz int16}$ (2 B): $32{,}000\text{ B/s}$ | $16\text{ kHz int8}$ (1 B): $16{,}000\text{ B/s}$
   - $8\text{ kHz int16}$ (2 B): $16{,}000\text{ B/s}$ | $8\text{ kHz int8}$ (1 B): $8{,}000\text{ B/s}$
2. **115,200 Baud UART Limit:** $\frac{115{,}200}{10} = \mathbf{11{,}520\text{ B/s}}$ wire ceiling. Only $8\text{ kHz int8}$ ($8{,}000\text{ B/s}$) can run in real time; all 16 kHz formats and $8\text{ kHz int16}$ will fail.
3. **Framing Overhead:** Each frame carries 13 bytes of header + CRC32 (`2` magic + `1` type + `4` seq + `2` len + `4` CRC). For `int16`: `8` samples = $55.2\%$ efficiency; `64` = $90.8\%$; `320` = $98.0\%$; `1,024` = $99.4\%$.
4. **Return Feature Bandwidth (`40` log-mel, `hop=320` → `50 fps`):** $50 \times (8 + 160) = \mathbf{8{,}400\text{ B/s}}$ payload ($50 \times 181 = \mathbf{9{,}050\text{ B/s}}$ wire).

### 4. Method
- Ran `mission1_pipe.py` (`feat=False, store="none", speed=0`, 1 warm-up + 3 timed runs) on COM at `115,200`, `921,600`, and `2,000,000` baud, and on Native USB with fixed durations (`--seconds 1` = 32 KB and `--seconds 5` = 160 KB).
- Ran `mission1_realtime.py` (`speed=1.0`, 2 s per format) across all 5 `(fs, fmt)` combinations on COM (`115k`, `921k`, `2M`) and Native USB.
- Ran `mission1_packets.py` sweeping `samples_per_packet = [8, 64, 320, 1024]` on **COM @ 921,600** (3 s = 94,208 B) and **Native USB** (0.5 s = 14,336 B).

### 5. Observations
- **Speed vs. Baud (`speed=0`, `samples_per_packet=320`):**
  - **COM @ 115,200:** $11{,}408.2\text{ B/s}$ payload | $11{,}639.9\text{ B/s}$ wire | 0 gaps, 0 CRC, 0 UART errors.
  - **COM @ 921,600:** $90{,}531.9\text{ B/s}$ payload | $92{,}370.8\text{ B/s}$ wire | 0 gaps, 0 CRC, 0 UART errors (**$2.83\times$** wire ratio over $32.65\text{ KB/s}$ = **$183\%$ headroom**).
  - **COM @ 2,000,000:** $194{,}686.7\text{ B/s}$ payload | $198{,}641.3\text{ B/s}$ wire | 0 gaps, 0 CRC, 0 UART errors.
  - **Native USB (fixed 1 s = 32 KB, `--seconds 1`):** **$218{,}184.1\text{ B/s}$ payload ($222{,}704.6\text{ B/s}$ wire)** identically at `115,200`, `921,600`, and `2,000,000` baud (`153/153` frames OK, 0 CRC, `why=end`).
  - **Native USB (fixed 5 s = 160 KB, `--seconds 5`):** Laptop pushed $\sim 660\text{ KB/s}$, overflowing the board's $32\text{ KB}$ RX buffer after $\sim 54$ frames/run (`162/753` frames OK, `142–150` CRC errors, `why=timeout`, $\sim 151.8\text{ KB/s}$ received).
- **Real-Time Feasibility (`speed=1.0`, 2.00 s audio):**
  - **COM @ 115,200:** 16 kHz `f32` = **NO** ($11.13\text{ s}$), 16 kHz `i16` = **NO** ($5.62\text{ s}$), 16 kHz `i8` = **NO** ($2.86\text{ s}$), 8 kHz `i16` = **NO** ($2.81\text{ s}$), **8 kHz `i8` = YES** ($1.98\text{ s}$, 0 errors).
  - **COM @ 921,600, COM @ 2,000,000, and Native USB:** **ALL 5 formats = YES** ($1.96\text{–}1.99\text{ s}$, 0 gaps, 0 CRC, 0 UART errors).
- **Packet-Size Sweep (`int16`, 0 gaps, 0 CRC on both ports):**
  - **COM @ 921,600:** `8` → $51{,}209\text{ B/s}$ ($55.2\%$) | `64` → $84{,}340\text{ B/s}$ ($90.8\%$) | `320` → $90{,}556\text{ B/s}$ ($98.0\%$) | `1,024` → $91{,}464\text{ B/s}$ ($99.4\%$). Wire rate stayed flat at $92.1\text{–}92.9\text{ KB/s}$.
  - **Native USB (0.5 s):** `8` → $117{,}508\text{ B/s}$ | `64` → $200{,}981\text{ B/s}$ | `320` → $218{,}326\text{ B/s}$ | `1,024` → $222{,}851\text{ B/s}$.

### 6. Analysis & What Broke / How We Fixed It
- **Skeptic Finding (Why an earlier USB run showed `223 → 723 → 1,440 KB/s`):** Our first version of `mission1_pipe.py` varied payload duration with baud (`1 s`, `5 s`, `10 s`) and divided total `bytes_sent` by `board["ms"]`. On the 5 s and 10 s USB runs, RX buffer overflows caused `148–341` CRC errors; because `st.tLast` in firmware only updates on *valid* frames, `board["ms"]` froze partway through, artificially inflating throughput to $1.44\text{ MB/s}$ (over $2\times$ faster than the laptop sent it!). Fixing `mission1_pipe.py` to compute throughput from actually received bytes (`board["samples"] * 2`) and re-running with fixed `--seconds 1` proved USB is strictly baud-independent at **$218.2\text{ KB/s}$**.
- **Arduino IDE Setup Fix:** Initially `USB CDC On Boot` was missing because Arduino IDE defaulted to `ESP32 Dev Module` instead of `ESP32S3 Dev Module`. Switching boards enabled both ports.

### 7. What We Learnt
USB CDC ignores software baud rates, but blasting unregulated data (`speed=0`) faster than the MCU drains overflows its 32 KB RX buffer. On COM UART, wire speed tracks `baud / 10` closely and naturally paces transfers without drops. `samples_per_packet=320` ($20\text{ ms}$) hits $98.0\%$ framing efficiency with low latency.

### 8. LLM Log
- *Pre-Mission 1 Prompt:* "How many bytes per second can you send to an ESP32-S3 over USB?"
- *LLM Response (as recorded before measuring):* Native USB Full Speed has a theoretical ceiling of about $1.5\text{ MB/s}$ (12 Mbps), with practical USB CDC throughput of $800\text{ KB/s}$ to $1.2\text{ MB/s}$ depending on the host driver and buffer sizes. The COM port is limited to `baud / 10`. The LLM also helped draft `mission1_pipe.py`, `mission1_realtime.py` and `mission1_packets.py`, and diagnosed the `st.tLast` CRC-freeze bug.
- *Board Verdict:* COM matched `baud / 10`. **Native USB contradicted the 800 KB/s–1.2 MB/s prediction**: the laptop pushed $\sim 660\text{ KB/s}$, but the board sustained only **$218.2\text{ KB/s}$** cleanly before overflowing its 32 KB RX buffer. Our first write-up said a $1.41\text{ MB/s}$ reading "confirmed" the LLM. That reading was the `board["ms"]` freeze artifact described in section 6.
- *Correction note:* an intermediate revision of this record (commit `b50b26f`) replaced the LLM's recorded answer with a different range ($300\text{–}800\text{ KB/s}$). We have restored the answer as originally recorded (commit `b0737f7`).

---

# MISSION 2: What to Send, and Where to Keep It (Sampling, Quantisation & Storage)

### 1. Aim
To implement a quantisation codec, diagnose aliasing via spectral analysis, measure SQNR across formats and scales, unlock 8 MB OPI PSRAM and 16 MB Flash on the ESP32-S3 N16R8, implement LittleFS persistence (`cmdSave()`), and verify survival across a physical power cut.

### 2. Background
Downsampling without a prior low-pass anti-aliasing filter folds out-of-band frequencies above $f_s / 2$ into the baseband at $|f - \text{round}(f/f_s)f_s|$. On hardware, internal SRAM is small and volatile; PSRAM is large ($8\text{ MB}$) but also volatile; only NOR Flash (via LittleFS) persists across power loss.

### 3. Prediction
1. Team 16's switching-regulator whine ($>4\text{ kHz}$) will fold into $0\text{–}4\text{ kHz}$ when downsampled to 8 kHz without filtering, and vanish with `antialias=True`.
2. `int16` will exceed `int8` by $\sim 48\text{ dB}$ ($8 \text{ bits} \times 6.02\text{ dB/bit}$); shrinking scale $S$ for `int8` will raise SQNR on quiet clips until loud speech peaks clip.
3. All 144 clips at 16 kHz `int16` need $4{,}608{,}000\text{ B}$ ($4.39\text{ MiB}$): too large for SRAM ($<205\text{ KB}$) and default 4 MB Flash (`fs_total = 1.44 MB`), requiring OPI PSRAM and a 16 MB Flash partition.

### 4. Method
- Built `audio_codec.py` (`quantise`, `pack`, `unpack`, `sqnr_db`) and ran `mission2_signal.py` on Team 16 silence clip #120 and word clip `'on'` #0.
- Used `mission2_storage.py` (`sram-test`, `save-all`, `verify-powercut`) on COM, implemented chunked LittleFS `cmdSave()` in `doorbell_board_starter.ino`, configured Arduino Tools for N16R8, and physically unplugged/replugged the board.

### 5. Observations
- **Spectral Aliasing (Silence Clip #120):**
  - 48 kHz: mains hum at **$50.0\text{ Hz}$ ($-40.0\text{ dB}$)** and switching-regulator whine at **$6{,}186.0\text{ Hz}$ ($-24.8\text{ dB}$)**.
  - 8 kHz (`antialias=False`): whine folded to exactly **$1{,}814.0\text{ Hz}$ ($-24.8\text{ dB}$)** ($|6186 - 8000| = 1{,}814\text{ Hz}$).
  - 8 kHz (`antialias=True`): $1{,}814\text{ Hz}$ peak dropped to **$-88.0\text{ dB}$** (**$63.1\text{ dB}$ attenuation**).
- **SQNR @ 16 kHz (`antialias=True`):**
  - Word `'on'` (#0, peak $0.4153$): `i16` ($S=1.0$) = **$76.87\text{ dB}$** ($0\%$ clip) | `i8` ($S=1.0$) = $28.63\text{ dB}$ | `i8` ($S=0.5$) = $34.60\text{ dB}$ | `i8` ($S=0.25$) = $22.50\text{ dB}$ ($0.55\%$ clip) | `i8` ($S=0.10$) = $9.09\text{ dB}$ ($6.63\%$ clip).
  - Silence (#120, peak $0.0805$): `i16` ($S=1.0$) = **$73.53\text{ dB}$** | `i8` ($S=1.0$) = $25.26\text{ dB}$ | `i8` ($S=0.5$) = $31.31\text{ dB}$ | `i8` ($S=0.25$) = $37.30\text{ dB}$ | `i8` ($S=0.10$) = $45.25\text{ dB}$ ($0\%$ clip).
- **Memory & Storage Limits:**
  - **SRAM:** Idle `heap_largest = 204,788 B` ($6.40\text{ s}$), but max usable recording during `STREAM` was **$\sim 158{,}966\text{ B}$ ($4.97\text{ s}$)** because `feat.begin()` allocates $\sim 45\text{ KB}$ of internal SRAM before `storeBuf`.
  - **PSRAM & Flash after exact Arduino Tools settings** (`Board: ESP32S3 Dev Module`, `USB CDC On Boot: Enabled`, `Flash Size: 16MB (128Mb)`, `Partition Scheme: 16M Flash (3MB APP/9.9MB FATFS)`, `PSRAM: OPI PSRAM`): `psram_size = 8,388,608 B` (`psram_largest = 8,257,524 B`), `fs_total = 10,354,688 B` ($5.75\text{ MB}$ free after saving $4.61\text{ MB}$).
  - **Power-Cut Test (144 clips = $4{,}608{,}000\text{ B}$, Sent CRC32 = `586c50c6`):**
    - Before power cut: PSRAM CRC32 = **`586c50c6`** (`n=4,608,000 B`, streamed in $23.8\text{ s}$ @ 2M baud, 0 errors).
    - **After physical unplug & replug:**
      - **Did the PSRAM copy survive? No.** PSRAM is volatile DRAM; `CRC psram` returned `n = 0 B`, `crc = 00000000`.
      - **Flash survived 100%:** `CRC flash` returned `n = 4,608,000 B`, `crc = 586c50c6` (exact match to sent CRC `586c50c6`), and `dump("flash")` ($24.0\text{ s}$) matched byte-for-byte.

### 6. Analysis & What Broke / How We Fixed It
- **Why `fs_total` initially read `0`:** After selecting `16M Flash (3MB APP/9.9MB FATFS)`, `LittleFS.begin(true)` failed because it searches for partition label `"spiffs"`, whereas that scheme labels its 9.9 MB data partition `"ffat"`. Adding a 1-line fallback `if (!fsOk) fsOk = LittleFS.begin(true, "/littlefs", 10, "ffat");` in `setup()` mounted all `10,354,688 B`.
- **Why `SAVE` timed out at 60 s:** Writing $4.61\text{ MB}$ to NOR flash via LittleFS takes $\sim 70\text{–}90\text{ s}$, exceeding `board_link.py`'s default 60 s timeout. Raising `save()` timeout to `180 s` resolved it; checking `CRC flash` confirmed the board had finished writing cleanly.

### 7. What We Learnt
Anti-aliasing must precede sampling because aliased tones become indistinguishable from real speech. `16 kHz, antialias=True, i16, S=1.0` gives $>73\text{ dB}$ SQNR with zero clipping and fits comfortably in both 8 MB OPI PSRAM and 16 MB Flash.

### 8. LLM Log
- *Prompts:* Asked what N16R8/OPI mean, why Arduino lists 32 MB flash for a 16 MB board, and used the LLM to help draft `audio_codec.py`, `mission2_signal.py`, `mission2_storage.py`, and `cmdSave()` as well as debug `fs_total = 0` and the 60 s `SAVE` timeout.
- *Board Verdict:* All hardware diagnoses (OPI PSRAM, `"ffat"` partition fallback, 180 s `save()` timeout, and PSRAM volatility vs. Flash CRC `586c50c6`) were verified directly on the board.

---

# MISSION 3: Features on the Board (Windowing, Log-Mel/MFCC, Speed of Compute)

### 1. Aim
To build a NumPy reference feature pipeline, benchmark the slow starter `features.h` on both COM and USB, optimize `features.h` to stay within $0.05\text{ dB}$ of NumPy, identify the pipe-vs-compute bottleneck, and evaluate $25\text{ ms}/10\text{ ms}$ framing and 13 MFCCs.

### 2. Background
At `fs = 16,000 Hz` and `hop = 320` ($20\text{ ms}$), the board has a hard real-time compute budget of **$20{,}000\text{ µs}$ per frame** ($10{,}000\text{ µs}$ at `hop = 160`).

### 3. Prediction
- The starter $O(N^2)$ `dft()` executes $257 \times 480 = 123{,}360$ inner iterations ($246{,}720$ `cosf`/`sinf` calls/frame), far exceeding $20\text{ ms}$.
- Replacing `dft()` with an in-place Radix-2 Cooley-Tukey FFT + precomputed twiddle and bit-reversal tables will cut compute to $<2\text{ ms}$ while staying within $0.05\text{ dB}$ of NumPy.

### 4. Method
- Built `features_numpy.py`, plotted all 6 Team 16 classes (`mission3_plots.py` → `mission3_classes_mel.png`), and verified with `mission3_verify.py`.
- Benchmarked starter `features.h` (`10 s @ speed=1.0`) on **both COM and USB**.
- Replaced `dft()` in `doorbell_board_starter/features.h` with in-place Radix-2 DIT FFT + precomputed twiddles/bit-reversal, then ran `mission3_bench.py` on **both COM and USB** for: (a) 30/20 ms 40 log-mel + NumPy `<= 0.05 dB` check, (b) 25/10 ms 13 MFCCs + return bandwidth, and (c) `feat=OFF` vs. `feat=ON` speed sweeps.

### 5. Observations
- **Starter Code (`10 s @ speed=1.0`, `499` expected frames) — COM vs. USB:**
  - **COM starter:** `avg_us = 1,863,415 µs` (`max = 1,911,771 µs`), `max lag_s = 29.561 s`, only **16 of 499 frames** processed.
  - **USB starter:** `avg_us = 1,863,390 µs` (`max = 1,911,421 µs`), `max lag_s = 29.559 s`, ~**16 of 499 frames** before `th.join()` timed out at `30.05 s`.
  - **Verdict:** Both ports choke identically (**$93\times$ over budget**) because the bottleneck is 100% CPU-bound in `dft()`.
- **Optimized `features.h` (`30 ms / 20 ms`, 40 log-mel, `10 s @ speed=1.0`):**
  - **COM @ 921,600:** `avg_us = 1,718 µs` (`max = 1,874 µs`; `1,866 µs` max on 144-clip run) — **$8.6\%$ of budget ($91.4\%$ headroom)**, **$1{,}084\times$ speedup**, `lag_s = 0.022 s` avg (`0.024 s` max), `499/499` frames, `0` errors.
  - **Native USB:** `avg_us = 1,711 µs` (`max = 1,875 µs`), `lag_s = 0.015 s` avg (`0.017 s` max — $7\text{ ms}$ lower latency than COM), `499/499` frames, `0` errors.
  - **Accuracy vs. NumPy (same quantised samples):** `mean = 0.00000 dB`, **`max = 0.00006 dB`** — PASS ($>800\times$ tighter than $0.05\text{ dB}$).
  - **Return Bandwidth:** $8{,}400\text{ B/s}$ payload | $9{,}050\text{ B/s}$ wire.
- **Alternative Config (`win = 25 ms / 400`, `hop = 10 ms / 160`, `13 MFCCs`, `5 s @ speed=1.0`):**
  - **COM:** `avg_us = 1,738 µs` (`max = 1,893 µs`, $17.4\%$ of $10{,}000\text{ µs}$ budget), `lag_s = 0.021 s`, `498/498` frames, `max = 0.00009 dB` vs. NumPy.
  - **USB:** `avg_us = 1,738.5 µs` (`max = 1,891 µs`), `lag_s = 0.016 s`, `498/498` frames.
  - **Return Bandwidth:** $100\text{ fps} \times (8 + 52) = \mathbf{6{,}000\text{ B/s}}$ payload (**$7{,}300\text{ B/s}$** wire) — lower than 40 log-mel despite $2\times$ the frame rate.
- **Fastest Zero-Loss `speed` (`feat=OFF` vs. `feat=ON`):**
  - **COM @ 921,600:** `feat=OFF` = **$2.83\times$** | `feat=ON` = **$2.82\times$** (0 errors at all speeds up to `speed=0`). **Bottleneck: the UART pipe.**
  - **Native USB:** `feat=OFF` = **$6.0\times$ clean** ($6.85\times$ ceiling) | `feat=ON` = **$4.0\times$ clean** (at $6.0\times$, 60 features lost, 52 gaps, 30 CRC errors). **Bottleneck: compute + bidirectional USB RX contention in the single loop.**

### 6. Analysis & What Broke / How We Fixed It
- **Bug Fixed in `mission3_bench.py`:** Checking `if compute_us:` on a NumPy array threw `ValueError: The truth value of an array with more than one element is ambiguous`; fixed to `if len(compute_us):`.
- Eliminating runtime `cosf`/`sinf` calls via Radix-2 FFT + twiddle tables shifted the system from severely compute-bound ($1.86\text{ s}$) to pipe-bound on COM ($1.72\text{ ms}$, $91.4\%$ CPU headroom).

### 7. What We Learnt
Precomputing twiddle and bit-reversal tables turns a $93\times$ real-time failure into $91.4\%$ idle headroom with $<0.0001\text{ dB}$ error. Switching to 13 MFCCs at 10 ms hop doubles temporal resolution and still lowers return bandwidth. Per frame, 13 MFCCs reduce the feature payload by $67.5\%$ ($52\text{ B}$ vs. $160\text{ B}$ of floats), and at twice the frame rate the total payload drops by $28.6\%$ ($6{,}000$ vs. $8{,}400\text{ B/s}$). With framing included, that is a $19.3\%$ reduction on the wire ($7{,}300$ vs. $9{,}050\text{ B/s}$).

### 8. LLM Log
- *Pre-Mission 3 Prompt:* "How long does a 512-point FFT take on an ESP32-S3?"
- *LLM Response (as recorded before measuring):* A naive DFT takes about $1.5\text{–}2.0\text{ s}$ per frame, a C++ Radix-2 FFT about $1\text{–}2\text{ ms}$, and assembly-optimised ESP-DSP about $80\text{–}120\text{ µs}$. The LLM also helped fix the NumPy array bug and add the accuracy and speed-sweep checks to `mission3_bench.py`.
- *Board Verdict:* The naive DFT prediction was **confirmed**: we measured **$1.86\text{ s}$** per frame. The Radix-2 prediction was **confirmed** for our whole `compute()`, which ran in **$1{,}711\text{–}1{,}718\text{ µs}$**. That time includes windowing, the power spectrum, 40 mel dot products and `log10f`, not only the FFT. We did not test ESP-DSP, so the $80\text{–}120\text{ µs}$ claim is unverified.
- *Correction note:* an intermediate revision of this record (commit `b50b26f`) replaced the LLM's recorded answer with different figures ($30\text{–}80\text{ ms}$ naive, $150\text{–}400\text{ µs}$ Radix-2). We have restored the answer as originally recorded (commit `b0737f7`, and Query 3.1 in `llm_log.md`).

---

# MISSION 4: Nothing Lost (Loss Accounting, Labelled Dataset, Data Card)

### 1. Aim
To verify zero-loss accounting across all 144 clips, prove resilience to dropped packets (`skip=(10, 11, 200)`), prevent downstream label shifting in firmware, find the fastest zero-loss speed per port, and produce `team_16_dataset.npz` and `data_card.md`.

### 2. Background
If a packet drops and the board counts `first_sample` only from *received* samples, every subsequent timestamp shifts earlier, silently mislabelling downstream clips.

### 3. Prediction
For 144 one-second clips (`16 kHz`, `i16`, `win=480`, `hop=320`, `samples_per_packet=320`):
- **Samples:** $144 \times 16{,}000 = \mathbf{2{,}304{,}000}$ ($4{,}608{,}000\text{ B}$)
- **Packets:** $2{,}304{,}000 / 320 = \mathbf{7{,}200}$ data packets ($+1$ END = **$7{,}201$ `frames_ok`**)
- **Feature frames:** $1 + (2{,}304{,}000 - 480) // 320 = \mathbf{7{,}199}$ total; dropping 143 clip-boundary straddling frames yields **$7{,}056$ pure frames** ($1{,}176$ per class).

### 4. Method
- Ran `mission4_accounting.py skip-test` (`10 s = 500 packets`, `skip=(10, 11, 200)`) before and after fixing `doorbell_board_starter.ino`.
- Ran `mission4_accounting.py com-limit` on COM at `921,600` and `2,000,000` baud (`feat=ON`).
- Ran `mission4_accounting.py build-dataset` streaming all 144 clips at `speed=1.0` on COM @ `921,600`, saving `team_16_dataset.npz` and `data_card.md`.

### 5. Observations
- **Skip Test (`skip=(10, 11, 200)`, `500` packets, `499` expected no-loss frames):**
  - *Before firmware fix:* `seq_gaps = 3`, `samples = 159,040` (960 missing), `received = 496/499`, **zero jumps in `first_sample`**, ending at `158,400` instead of `159,360`—shifting all downstream frames by 960 samples and falsely flagging `[497, 498, 499]` as missing.
  - *After firmware fix:* `seq_gaps = 3`, `samples = 159,040`, **`received = 494 / 499` expected**, exact jumps at **`frame 8 → 9: 2,560 → 3,840 (+1,280 samples)`** and **`frame 195 → 196: 63,360 → 64,320 (+960 samples)`**, ending at exact **`159,360`** (zero drift!). Coverage accounting pinpointed exact missing packets **`[10, 11, 200]`**.
- **Fastest Zero-Loss Speed per Port (`feat=ON`, 16 kHz `i16`):**
  - **COM @ 921,600:** **$2.82\times$** real time (0 gaps, 0 CRC, 0 lost features even at `speed=0`).
  - **COM @ 2,000,000:** **$6.04\times$** real time (0 gaps, 0 CRC, 0 lost features even at `speed=0`).
  - **Native USB:** **$4.0\times$** real time (drops start at $6.0\times$).
- **Full 144-Clip Zero-Loss Run (`speed=1.0`, `wall = 144.07 s`):**
  - `packets_sent = 7,200`, `board frames_ok = 7,201`, `seq_gaps = 0`, `bad_crc = 0`, `uart_errors = 0`, `samples = 2,304,000`, `stored = 4,608,000 B` (`store_full = 0`).
  - `received_features = 7,199 / 7,199` (`lost_features = 0`, `bad_crc_back = 0`), `avg_us = 1,718 µs`, `max_us = 1,866 µs`, `lag_s = 0.0215 s` avg (`0.0239 s` max).
  - Dropped **143** boundary-straddling frames → saved **`team_16_dataset.npz`** with **`7,056` pure frames** (`(7056, 40)`, exactly **1,176 frames per class**).

### 6. Analysis & What Broke / How We Fixed It
- **Firmware Label-Shift Fix:** Separated `st.samples` (received count) from `st.streamPos` (true timeline) in `doorbell_board_starter.ino`. On any sequence gap, `fcount = 0` discards the partial window across the gap and `st.streamPos = seq * st.pktSamples` snaps timestamps back to true stream alignment.
- **Known Edge Case:** If packet 0 itself is lost, `st.lastSeq == -1` does not trigger a gap (documented in the Commitment Memo as a vulnerability).

### 7. What We Learnt
Sequence numbers catch missing packets while CRC catches corrupted ones—both are needed. Dropping clip-straddling frames prevents mixed-class label noise.

### 8. LLM Log
- *Prompt:* Used LLM to help write `mission4_accounting.py`, design the `st.streamPos` + `fcount = 0` gap-safe fix in `doorbell_board_starter.ino`, and draft `data_card.md`.
- *Board Verdict:* Verified live with `skip=(10, 11, 200)` (exact `[10, 11, 200]` recovery, zero drift) and full 144-clip zero-loss audit (`7,199/7,199` frames).

---

# MISSION 5: Laptop vs Board (Domain Shift & Classifier Analysis)

### 1. Aim
To quantify domain shift between ideal float32 laptop features and ESP32-S3 board features, isolate board math vs. quantisation error, compare degraded settings (`int8` and 8 kHz unfiltered), and evaluate downstream nearest-centroid classification accuracy.

### 2. Background
Embedded deployment introduces quantisation noise, clipping, and aliasing. Measuring both feature-level dB drift and classifier accuracy reveals whether hardware constraints hurt downstream inference.

### 3. Prediction
1. 16 kHz `int16` ($S=1.0$) board features will match ideal float32 laptop features within $<0.05\text{ dB}$ and preserve classifier accuracy.
2. `int8` ($S=1.0$) will raise the noise floor in quiet bands; `int8` ($S=0.25$) will clip loud speech peaks.
3. 8 kHz unfiltered will suffer massive mid-band distortion from the aliased $1{,}814\text{ Hz}$ whine, collapsing accuracy.

### 4. Method
- Compared all 7,056 **board-computed frames** (`team_16_dataset.npz`, 16 kHz `i16`, $S=1.0$) against ideal float32 laptop features (`mission5_comparison.py` → `mission5_laptop_vs_board.png`) and separated board math vs. quantisation noise by running NumPy on the same quantised samples the board received (`mission5_cause.py`).
- Evaluated the three degraded settings (`int8 S=1.0`, `int8 S=0.25`, `8 kHz antialias=False`) in `mission5_task3_settings.py` (`mission5_settings_heatmaps.png`). **Note:** these three degraded settings were computed in **NumPy on the quantised/downsampled audio** rather than streamed through the board; this is justified by our Task 2 proof that board math matches NumPy to **$0.00000312\text{ dB}$ ($3.12\text{ µdB}$ mean, $0.000156\text{ dB}$ worst)**, so on-board execution adds negligible error beyond quantisation/aliasing.
- Trained a nearest-centroid classifier (`mission5_classifier.py` → `mission5_classifier_accuracies.png`) on 80-D clip vectors (per-clip mean and std of 40 bands, standardised on the training set) using 2/3 train (96 clips) and 1/3 test (48 clips). For the 8 kHz setting we also trained a second set of centroids on 8 kHz filtered laptop features, so the aliasing test compares features at the same sampling rate.

### 5. Observations
- **16 kHz `i16` Board vs. Laptop Float32 (7,056 frames):**
  - Mean difference: **$0.0057\text{ dB}$** | Worst-case: **$0.1174\text{ dB}$** | RMS: **$0.0090\text{ dB}$** (`_silence` mean $0.0074\text{ dB}$; word classes $0.0051\text{–}0.0058\text{ dB}$).
- **Cause Separation:**
  - Board vs. NumPy on *same quantised* samples: **$0.00000312\text{ dB}$ ($3.12\text{ µdB}$ mean, $0.000156\text{ dB}$ worst)**.
  - 16-bit quantisation noise: **$0.005705\text{ dB}$** (essentially $100\%$ of the total difference).
- **Degraded Settings (NumPy on quantised/downsampled audio, justified by $3.12\text{ µdB}$ board-vs-NumPy identity):**
  - `int8` ($S=1.0$): mean = **$1.800\text{ dB}$**, max = $18.43\text{ dB}$ (quantisation floor in quiet bands).
  - `int8` ($S=0.25$): mean = **$1.255\text{ dB}$**, max = $37.90\text{ dB}$ (speech clipping).
  - `8 kHz` unfiltered (vs. 8 kHz filtered laptop): mean = **$8.076\text{ dB}$**, max = $51.30\text{ dB}$ (aliasing spike around $1{,}814\text{ Hz}$).
- **Nearest-Centroid Classifier Accuracy (48 held-out test clips):**
  - Laptop float32 baseline: **$77.08\%$ (37/48)**
  - **Board 16 kHz `int16` ($S=1.0$):** **$77.08\%$ (37/48)** — **$0.00\%$ domain shift drop**
  - `int8` ($S=1.0$): **$62.50\%$ (30/48)** ($-14.58\%$ drop)
  - `int8` ($S=0.25$): **$50.00\%$ (24/48)** ($-27.08\%$ drop)
  - `8 kHz` unfiltered, **cross-rate (unfair)**: **$16.67\%$ (8/48)**, with all 48 test clips predicted as `go`. The centroids here were trained on 16 kHz features, whose 40 mel bands span $20\text{–}8{,}000\text{ Hz}$, but tested on 8 kHz features, whose 40 bands span $20\text{–}4{,}000\text{ Hz}$. Band $n$ means a different frequency in each, so this number measures the **sampling-rate mismatch, not aliasing**.
  - **Fair matched-rate 8 kHz evaluation** (centroids trained on 8 kHz *filtered* laptop features, same 96/48 split):
    - 8 kHz filtered → 8 kHz filtered (fair baseline): **$60.42\%$ (29/48)**, with predictions spread across all six classes.
    - 8 kHz filtered → 8 kHz **unfiltered** (fair aliasing shift): **$20.83\%$ (10/48)**, with 46 of 48 clips predicted as `_unknown`.
    - **Aliasing alone costs $-39.58$ percentage points** ($60.42\% \to 20.83\%$), not $-60.4$ points from $77\%$.
- **Skeptic finding (what broke):** our first 8 kHz result ($16.67\%$, exactly $1/6$) looked like random chance, so we checked the predictions: all 48 clips were `go`. The cause was training on 16 kHz features and testing on 8 kHz ones. We added the matched-rate test (cases 6 and 7 in `mission5_classifier.py`) to separate the rate mismatch from true aliasing damage.

### 6. Analysis
Our shipping configuration (`16 kHz, antialias=True, i16, S=1.0`, COM @ `921,600 baud`, 40 log-mel) introduces $0.00\%$ classifier degradation, uses only $8.6\%$ of the compute budget ($91.4\%$ headroom), has $183\%$ transport headroom, and retains $55.5\%$ free Flash space.

### 7. What We Learnt & Final Shipping Decision
We ship **16 kHz, anti-alias filter on, `int16`, $S = 1.0$, COM @ 921,600 baud, 40 log-mel (30/20 ms)**. Quantisation noise in `int8` and aliasing at 8 kHz both severely damage downstream accuracy, whereas `int16` preserves full model accuracy at negligible resource cost.

### 8. LLM Log
- *Prompt:* Asked for nearest-centroid standardisation details and script structure for `mission5_comparison.py`, `mission5_task3_settings.py`, and `mission5_classifier.py`.
- *Verification:* Confirmed $3.12\text{ µdB}$ board-vs-NumPy agreement and $77.08\%$ vs. $77.08\%$ zero-drop accuracy on `team_16_dataset.npz`.

---

## Team Reflection
Rotating the Builder, Measurer, Skeptic, and Scribe roles across all five missions forced every team member to touch both Python tooling and ESP32-S3 hardware. The Skeptic role paid off repeatedly—most notably in Mission 1 when questioning an "impossible" $1.44\text{ MB/s}$ USB reading uncovered the `st.tLast` CRC-freeze artifact and 32 KB RX buffer overflow, and in Mission 2 when `fs_total = 0` led us to discover the `"ffat"` partition label mismatch under `16M Flash (3MB APP/9.9MB FATFS)`. Combining hardware measurements from the board holder with parallel DSP/analysis work from teammates kept our workflow fast, though integrating everyone's numbers at the end taught us the importance of keeping a single source of truth for measured parameters (such as `1,718 µs` compute time and COM @ `921,600 baud`) across scripts, data cards, and memos.
