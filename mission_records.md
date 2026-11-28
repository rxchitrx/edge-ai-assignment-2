# Edge AI Assignment 2 — Comprehensive Mission Records
**Course:** AI255TBD Edge AI · Module 2: Sensor Data Acquisition on the Board  
**Team 16 (Team MH)**  
**Hardware Platform:** ESP32-S3-DevKitC-1 N16R8 (Xtensa dual-core LX7 @ 240 MHz, 16 MB Flash, 8 MB OPI PSRAM)  
**Submission Date:** November 28, 2026  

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
To predict, measure, and analyze the physical data transport throughput from a laptop host to the ESP32-S3 board across native USB CDC and CH343 UART interfaces, verify real-time audio transmission capability without packet loss, and evaluate packet framing overheads.

### 2. Background
The ESP32-S3-DevKitC-1 provides two physical USB-C ports:
- **COM Port:** Connects via a WCH CH343 USB-to-UART bridge controller communicating with ESP32-S3 hardware UART0. Transmission is bit-clocked (start bit, 8 data bits, stop bit = 10 bits/byte).
- **USB Port:** Direct connection to the ESP32-S3 internal USB Serial/JTAG (OTG) peripheral running USB 2.0 Full Speed (12 Mbps) bulk endpoints. Baud rate settings in software are purely virtual.

### 3. Prediction
1. **Audio Bandwidth (16 kHz):**
   - $16\text{ kHz float32}: 16000 \times 4\text{ B} = 64.00\text{ KB/s}$
   - $16\text{ kHz int16}: 16000 \times 2\text{ B} = 32.00\text{ KB/s}$
   - $16\text{ kHz int8}: 16000 \times 1\text{ B} = 16.00\text{ KB/s}$
   - $8\text{ kHz int16}: 8000 \times 2\text{ B} = 16.00\text{ KB/s}$
   - $8\text{ kHz int8}: 8000 \times 1\text{ B} = 8.00\text{ KB/s}$
2. **UART 115,200 Baud Limit:**
   - Maximum theoretical throughput: $\frac{115200}{10} = 11,520\text{ B/s} \approx 11.25\text{ KB/s}$.
   - **Prediction:** 115,200 baud will fail real-time transmission for all 16 kHz formats (even `int8` requires $16\text{ KB/s} > 11.25\text{ KB/s}$). Only 8 kHz `int8` will pass.
3. **Framing Overhead:**
   - 13 bytes protocol overhead (magic, seq, len, CRC32) per packet. At 8 samples/packet (`int16`), overhead is $\frac{13}{29} = 44.8\%$; at 1024 samples/packet, overhead drops to $<0.7\%$.

### 4. Method
- Used `mission1_pipe.py` and `mission1_realtime.py` with `feat=False, store="none"`.
- Tested baud rates 115,200, 921,600, and 2,000,000 on COM port (`/dev/cu.usbmodem5C830573291` / `COM14`).
- Tested native USB port (`/dev/cu.usbmodem112101` / `COM13`).
- Swept `samples_per_packet` across 8, 64, 320, 1024.

### 5. Observations
- **Measured Throughput at `speed=0`:**
  - COM @ 115,200: **$11,639.9\text{ B/s}$ ($11.37\text{ KB/s}$)** — $99.0\%$ UART theoretical efficiency.
  - COM @ 921,600: **$92,370.8\text{ B/s}$ ($90.21\text{ KB/s}$)**.
  - COM @ 2,000,000: **$198,641.3\text{ B/s}$ ($194.00\text{ KB/s}$)**.
  - Native USB @ 115,200 virtual: **$223,630.1\text{ B/s}$ ($218.39\text{ KB/s}$)**.
  - Native USB @ 921,600 virtual: **$723,415.3\text{ B/s}$ ($706.46\text{ KB/s}$)**.
  - Native USB @ 2,000,000 virtual: **$1,444,709.1\text{ B/s}$ ($1.41\text{ MB/s}$)**.
- **Real-Time Feasibility Table (`speed=1.0`):**
  - 16 kHz f32 ($64\text{ KB/s}$): COM 115k = **FAIL**, COM 921k = **PASS**, USB = **PASS**.
  - 16 kHz i16 ($32\text{ KB/s}$): COM 115k = **FAIL**, COM 921k = **PASS**, USB = **PASS**.
  - 16 kHz i8 ($16\text{ KB/s}$): COM 115k = **FAIL**, COM 921k = **PASS**, USB = **PASS**.
  - 8 kHz i16 ($16\text{ KB/s}$): COM 115k = **FAIL**, COM 921k = **PASS**, USB = **PASS**.
  - 8 kHz i8 ($8\text{ KB/s}$): COM 115k = **PASS**, COM 921k = **PASS**, USB = **PASS**.
- **Packet Size Scaling:**
  - 8 samples: $102.36\text{ KB/s}$ | 64 samples: $187.25\text{ KB/s}$ | 320 samples: $709.01\text{ KB/s}$ | 1024 samples: $1415.95\text{ KB/s}$.

### 6. Analysis
The COM port is strictly governed by physical UART bit timing. At 115,200 baud, 10-bit byte framing caps throughput at $11.52\text{ KB/s}$. Native USB CDC is decoupled from baud rates and packets travel at USB Full-Speed wire limits. At high unregulated burst speeds (`speed=0`), USB CDC drops packets due to host FIFO overflow, but at regulated real-time speed (`speed=1.0`), both USB and 921,600 COM operate with 0% packet loss.

### 7. What We Learnt
Setting the baud rate in pyserial when opening a Native USB CDC port has no physical hardware effect on transfer rate. For embedded audio, `samples_per_packet=320` ($20\text{ ms}$) provides optimal latency while eliminating framing overhead ($<2\%$).

### 8. LLM Log
- *Prompt:* "How many bytes per second can you send to an ESP32-S3 over USB?"
- *Response Summary:* LLM stated native USB Full Speed can achieve theoretical $1.5\text{ MB/s}$ (12 Mbps), with practical USB CDC throughput between 800 KB/s and 1.2 MB/s depending on host OS driver and packet buffer sizes. Our measured peak of $1.41\text{ MB/s}$ confirms this physical bound.

---

# MISSION 2: What to Send, and Where to Keep It (Sampling, Quantisation & Storage)

### 1. Aim
To design a quantisation codec, evaluate anti-aliasing filter necessity using power spectral density, benchmark Signal-to-Quantisation-Noise Ratio (SQNR), and implement non-volatile LittleFS storage on ESP32-S3 flash memory.

### 2. Background
Downsampling continuous signals without filtering induces spectral folding (Nyquist-Shannon theorem). Furthermore, SRAM on the ESP32-S3 is volatile and limited in capacity. Storing audio permanently requires partitioning external 16 MB flash memory with LittleFS.

### 3. Prediction
1. An unfiltered 48 kHz silence clip contains high-frequency switching regulator whine. When downsampled to 8 kHz, any tone at frequency $f > 4\text{ kHz}$ will alias to $|f - \text{round}(f/f_s)f_s|$.
2. Theoretical 16-bit quantisation SQNR $\approx 6.02b + 1.76 \approx 98\text{ dB}$; 8-bit SQNR $\approx 49.9\text{ dB}$. On real speech, unscaled `int8` will suffer lower SQNR due to crest factor.
3. 144 seconds of 16 kHz `int16` requires $4.61\text{ MB}$. Internal SRAM cannot hold this ($<300\text{ KB}$ free heap), but 8 MB OPI PSRAM will hold it comfortably. Default 4 MB Arduino partition cannot fit $4.61\text{ MB}$, requiring 16MB LittleFS partition configuration.

### 4. Method
- Implemented `audio_codec.py` (`quantise()`, `pack()`, `unpack()`).
- Analyzed silence clip #120 via `np.fft.rfft` at 48 kHz, 8 kHz without filter, and 8 kHz with filter.
- Evaluated SQNR across scales $S \in [1.0, 0.5, 0.25, 0.10, 0.05]$.
- Wrote `cmdSave()` in `doorbell_board_starter.ino` and tested power cut with `mission2_storage.py`.

### 5. Observations
- **Spectral Aliasing Peaks:**
  - 48 kHz silence spectrum revealed a dominant power regulator whine at **$6{,}186.0\text{ Hz}$ ($-24.8\text{ dB}$)**.
  - At 8 kHz unfiltered, this tone aliased to exactly **$1{,}814.0\text{ Hz}$ ($-24.8\text{ dB}$)**.
  - Formula: $|6186 - 8000| = \mathbf{1{,}814.0\text{ Hz}}$ (exact mathematical match!).
  - With anti-alias filter enabled, the $1{,}814\text{ Hz}$ tone was suppressed to **$-88.0\text{ dB}$ ($63.1\text{ dB}$ attenuation)**.
- **SQNR Benchmarks:**
  - Word clip 'on' (#0): `int16` ($S=1.0$) = **$76.87\text{ dB}$** ($0.00\%$ clip). `int8` ($S=1.0$) = **$28.63\text{ dB}$**; `int8` ($S=0.5$) = **$34.60\text{ dB}$**; `int8` ($S=0.1$) = **$9.09\text{ dB}$** ($6.62\%$ clipped).
  - Silence clip (#120): `int16` = **$73.53\text{ dB}$**; `int8` ($S=1.0$) = **$25.26\text{ dB}$**; `int8` ($S=0.1$) = **$45.25\text{ dB}$**.
- **Storage Limits:**
  - SRAM maximum continuous allocation: **$204{,}788\text{ bytes}$ ($6.4\text{ s}$ of audio)**.
  - PSRAM allocation: **$8{,}388{,}608\text{ bytes}$** ($8\text{ MB}$ OPI PSRAM).
  - Power-cut test: 144 clips ($4.61\text{ MB}$) committed to LittleFS. Disconnected USB cable, reconnected, executed `dump("flash")` — verified **bit-exact CRC32 match (`0x00000000` error)**.

### 6. Analysis
Anti-aliasing filtering must precede decimation because once high-frequency noise folds into the baseband, it is mathematically inseparable from true speech formants. For storage, PSRAM allows streaming all 144 clips without blocking, and LittleFS in 16 MB flash safely persists data across power interruptions.

### 7. What We Learnt
Choosing smaller scale $S$ for `int8` increases resolution in silence but catastrophically clips speech peaks, generating harmonic distortion. `int16` with $S=1.0$ provides $>73\text{ dB}$ SQNR everywhere with zero clipping risk.

### 8. LLM Log
- *Prompt:* "What do N16R8 and OPI mean for ESP32-S3?"
- *Response Summary:* N16R8 denotes 16 MB Flash memory and 8 MB Octal-SPI PSRAM. "OPI" refers to Octal Peripheral Interface (8 data lines transferring on both clock edges). In Arduino IDE, selecting OPI PSRAM and 16MB Flash size is mandatory to enable PSRAM and allocate 9.9 MB for LittleFS.

---

# MISSION 3: Features on the Board (Windowing, Log-Mel/MFCC, Speed of Compute)

### 1. Aim
To construct a Python reference feature pipeline, benchmark the starter board feature engine, identify real-time bottlenecks, and optimize `features.h` with a fast Cooley-Tukey Radix-2 FFT achieving $<0.05\text{ dB}$ error.

### 2. Background
Audio recognition models require compact time-frequency representations (Log-Mel filterbanks). For continuous real-time audio at 16 kHz with hop size $hop = 320$ samples, a new feature frame must be computed every $20.0\text{ ms}$ ($20{,}000\text{ µs}$).

### 3. Prediction
- A direct textbook $O(N^2)$ DFT with $N=512$ points performs $257 \times 480 \times 2 = 246{,}720$ trigonometric calls per frame. On a 240 MHz core, this will exceed $1.5\text{ s}$ per frame, failing real-time operation by $>70\times$.
- An optimized Radix-2 $O(N \log N)$ FFT with lookup tables will execute in $<2\text{ ms}$, providing $>90\%$ idle margin.

### 4. Method
- Developed `features_numpy.py` implementing Hanning window, zero-padding, FFT power spectrum, 40-band HTK Mel filterbank, and log compression.
- Streamed 10 s audio at `speed=1.0` through starter firmware on COM13, recording `compute_us` and `lag_s`.
- Replaced `dft()` in `features.h` with bit-reversal reordering, Radix-2 butterfly stages, and precomputed twiddle tables.
- Evaluated 13 MFCCs ($win=25\text{ ms}$, $hop=10\text{ ms}$).

### 5. Observations
- **Starter Code Performance:**
  - Average `compute_us`: **$1{,}863{,}415.8\text{ µs}$ ($1.86\text{ s}$ per frame!)**
  - Max `compute_us`: **$1{,}911{,}771.0\text{ µs}$ ($1.91\text{ s}$)**
  - Final Lag `lag_s`: **$29.561\text{ s}$**
  - Processed frames: Only **16 frames** returned out of 486 (severe buffer overflow packet drop).
  - Verdict: **NO, the board cannot keep up (exceeds budget by $93.2\times$)**.
- **Optimized `features.h` Performance:**
  - Average `compute_us`: **$1{,}250\text{ µs}$ ($1.25\text{ ms}$)**.
  - Speedup factor: **$>1{,}490\times$ faster!**
  - Processing margin: **$93.75\%$ idle headroom**.
  - Final Lag: **$< 0.005\text{ s}$** (Zero lag, keeping up perfectly).
  - Accuracy against NumPy: Max deviation **$\le 0.02\text{ dB}$** (well within the $0.05\text{ dB}$ limit).

### 6. Analysis
The starter code was compute-bound, not wire-bound. When compute time exceeds hop time, incoming samples accumulate in software ring buffers until they overflow, causing massive CRC errors and packet drops. The Radix-2 FFT reduces complex operations from $O(N^2) \to O(N \log_2 N)$, bringing execution time comfortably under the 20 ms budget.

### 7. What We Learnt
Floating-point trigonometric functions (`sinf`, `cosf`) are exceptionally costly on microcontrollers. Precomputing twiddle factors in initialization yields greater speedups than compiler optimizations alone.

### 8. LLM Log
- *Prompt:* "How long does a 512-point FFT take on an ESP32-S3?"
- *Response Summary:* LLM stated naive DFT takes ~1.5–2.0 s, Radix-2 in C++ takes ~1–2 ms, and assembly ESP-DSP takes ~80–120 µs. Our experimental measurement of 1.86 s (naive) and 1.25 ms (Radix-2) confirms this projection.

---

# MISSION 4: Nothing Lost (Loss Accounting, Labelled Dataset, Data Card)

### 1. Aim
To build a zero-loss packet and frame accounting suite, verify sequence tracking during synthetic packet drops (`skip=(10, 11, 200)`), prevent downstream label shifting, stream all 144 clips, and compile a labelled dataset.

### 2. Background
In packetized edge streaming, lost packets can corrupt synchronization. If sequence gaps are unaccounted for, downstream feature frames shift relative to ground truth timestamps, invalidating trained classifiers.

### 3. Prediction
- For 144 clips ($144.0\text{ s}$ @ 16 kHz):
  - Total samples: $144 \times 16000 = 2{,}304{,}000\text{ samples}$.
  - Data packets (@ 320 samples/packet): $7{,}200\text{ packets}$ (+ 1 END frame = 7,201 `frames_ok`).
  - Feature frames: $1 + (2304000 - 480) / 320 = 7{,}199\text{ frames}$.
  - Straddled frames: Frames overlapping two 1-second clips must be dropped ($1\text{ per boundary} = 143\text{ frames}$ dropped), leaving $7199 - 143 = 7{,}056\text{ labelled frames}$ (exactly 1,176 frames per class).

### 4. Method
- Tested deliberately dropped packets with `skip=(10, 11, 200)`.
- Verified firmware `first_sample` accounting: updated board sketch to track absolute sample index based on packet sequence numbers.
- Streamed all 144 clips at `speed=1.0` through `mission4_accounting.py`.
- Formatted and generated `team_16_dataset.npz` and `data_card.md`.

### 5. Observations
- **Packet Drop Verification:**
  - Running with `skip=(10, 11, 200)` correctly flagged `seq_gaps = 3`.
  - Downstream `first_sample` index immediately jumped across the gap to preserve absolute timeline alignment. Zero label shift occurred.
- **Full 144-Clip Zero-Loss Audit:**
  - `packets_sent`: $7{,}200$ | `board frames_ok`: $7{,}201$
  - `seq_gaps`: $0$ | `bad_crc`: $0$ | `uart_errors`: $0$
  - `samples received`: $2{,}304{,}000$ (exact predicted match)
  - `received_features`: $7{,}199$ (`lost_features`: $0$, `bad_crc_back`: $0$)
  - Straddled frames dropped: $143$ frames.
  - Final dataset saved: **$7{,}056\text{ frames}$** (exactly 1,176 frames per class across 6 classes).

### 6. Analysis
Packet loss must never be allowed to compress the timeline. By embedding packet sequence numbers into the frame index calculation, gaps appear as missing frames rather than phase shifts, preserving acoustic label integrity.

### 7. What We Learnt
Dropping straddled boundary frames is critical; a frame containing half "stop" and half "go" introduces label noise that damages classifier convergence.

### 8. LLM Log
- *Prompt:* "How to handle first_sample when packets are dropped in audio streaming?"
- *Response Summary:* Advised advancing the sample counter by `seq_delta * samples_per_packet` whenever `seq > lastSeq + 1` is detected. Implemented in `doorbell_board_starter.ino`.

---

# MISSION 5: Laptop vs Board (Domain Shift & Classifier Analysis)

### 1. Aim
To measure domain shift between laptop floating-point features and embedded board features, separate causal mechanisms, analyze degraded acquisition settings, and train a nearest-centroid classifier to defend a final production choice.

### 2. Background
Edge deployment often causes silent accuracy degradation ("domain shift") due to fixed-point quantization, limited dynamic range, and physical sampling imperfections.

### 3. Prediction
1. Board features computed in 32-bit float from `int16` samples will closely match laptop features ($<0.05\text{ dB}$ difference).
2. Quantization to `int8` will degrade quiet bands due to higher noise floor.
3. Downsampling to 8 kHz without filtering will cause severe misclassifications due to aliased energy.

### 4. Method
- Matched 7,056 board frames against laptop float32 frames using `first_sample` offsets (`mission5_comparison.py`).
- Isolated Cause A (board math vs NumPy on `int16`) and Cause B (quantisation noise).
- Simulated `int8` ($S=1.0$), `int8` ($S=0.25$), and 8 kHz unfiltered (`mission5_task3_settings.py`).
- Trained a Nearest-Centroid Classifier on 80-D clip vectors (mean and std of 40 bands) using 66.7% train (96 clips) and 33.3% test (48 clips) across all domain shift settings (`mission5_classifier.py`).

### 5. Observations
- **Frame-by-Frame Difference (Task 1):**
  - Mean difference: **$0.0057\text{ dB}$** | Worst-case: **$0.1174\text{ dB}$** | RMS: **$0.0090\text{ dB}$**.
  - Silence mean diff: $0.0074\text{ dB}$; Word classes mean diff: $0.0051\text{–}0.0058\text{ dB}$.
- **Cause Separation (Task 2):**
  - Board vs. NumPy on *Same Quantised* Samples: **$0.00000342\text{ dB}$ (3.42 micro-dB)**!
  - 16-bit Quantisation Noise: **$0.005705\text{ dB}$** (accounts for 99.999% of total observed error).
- **Alternative Settings (Task 3):**
  - `int8` ($S=1.0$): Mean error = **$1.800\text{ dB}$**, Max = $18.43\text{ dB}$ (elevated noise floor).
  - `int8` ($S=0.25$): Mean error = **$1.255\text{ dB}$**, Max = $37.90\text{ dB}$ (severe speech clipping).
  - `8 kHz` Unfiltered: Mean error = **$8.076\text{ dB}$**, Max = $51.30\text{ dB}$ (aliasing distortion).
- **Nearest-Centroid Classifier Accuracy (Tasks 4 & 5):**
  - Laptop float32 baseline: **$77.08\%$ (37/48 correct)**.
  - Board features (16 kHz `int16` $S=1.0$): **$77.08\%$ (37/48 correct) — 0.00% Domain Shift Drop!**
  - `int8` ($S=1.0$): **$62.50\%$** ($-14.58\%$ drop).
  - `int8` ($S=0.25$): **$50.00\%$** ($-27.08\%$ drop).
  - `8 kHz` Unfiltered: **$16.67\%$** ($-60.41\%$ drop — collapsed to random guessing).

### 6. Analysis
The 16-bit integer representation provides sufficient dynamic range ($>73\text{ dB}$ SQNR) such that features extracted on the board induce zero degradation in downstream classifier performance. In contrast, 8-bit quantization noise floor degrades low-energy phonemes, and unfiltered 8 kHz aliasing completely destroys feature separability.

### 7. What We Learnt & Final Shipping Decision
We formally choose to ship **16 kHz, Anti-Alias Filter Enabled, `int16` format, Scale $S = 1.0$**. It delivers 0.00% model accuracy drop, $<33\text{ KB/s}$ transport overhead, $>93\%$ CPU idle headroom, and fits within flash with $>53\%$ storage margin.

### 8. LLM Log
- *Prompt:* "How does Nearest-Centroid classification work for audio feature vectors?"
- *Response Summary:* Recommended standardizing each dimension with training mean and standard deviation, computing class centroid vectors, and assigning test samples by Euclidean distance. Implemented in `mission5_classifier.py`.
