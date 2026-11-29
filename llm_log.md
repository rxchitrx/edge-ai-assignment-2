# LLM Interaction Log — Module 2: The Doorbell's Ears
**Team 16 (Team MH)** · ESP32-S3-DevKitC-1 N16R8  
**Members:** Rachit Mittal, Sambhav Badaya, Rishi Agarwal, Samith D  

---

### Overview & Academic Policy Adherence
The course guidelines say: *"Use it to explain, to check your reasoning, to explain error messages, and for hints. Do not use it for finished code. The board is the judge."* We used an LLM to explain concepts, to debug, and to understand hardware constraints.

We also used it to help draft code: the Mission 1–5 Python scripts, `cmdSave()`, and the `streamPos` gap fix in the sketch. This is recorded in the LLM log section of each mission record in `mission_records.md`. Every team member has read and can explain the code we submit.

Below is a curated log of our main technical questions and how we checked each answer on the board.

---

### Mission 1: Hardware Transport & Bus Architecture

#### Query 1.1: Physical UART vs. Native USB Throughput Limits
* **Our Inquiry:** *"We are streaming 16 kHz audio to an ESP32-S3 over USB. What is the theoretical and practical maximum bytes per second we can transfer across the board's two USB-C ports (UART bridge vs. native USB CDC), and how does baud rate affect each?"*
* **LLM Conceptual Guidance:** 
  The LLM explained that the UART port goes through a dedicated bridge IC (WCH CH343) where byte framing requires 10 bits per byte (1 start, 8 data, 1 stop). Thus, throughput is hard-capped by $\text{Baud} / 10$ ($11.52\text{ KB/s}$ at 115,200 baud; $92.16\text{ KB/s}$ at 921,600 baud). Conversely, the native USB port bypasses serial line clocks completely and runs on the internal USB 2.0 Full-Speed controller (12 Mbps packetized bulk transfer). In pyserial, the baud rate parameter for USB CDC is purely an emulated descriptor that the ESP32-S3 hardware ignores.
* **Our Verification & Takeaway:** 
  We verified this by benchmarking both ports at `speed=0`. The COM port reached $11.64\text{ KB/s}$ of wire throughput at 115,200 baud and $92.37\text{ KB/s}$ at 921,600, confirming the 10-bit-per-byte limit. With a fixed 1 s payload, the native USB port delivered **$218.2\text{ KB/s}$** at every baud setting, confirming that USB ignores baud.
  Our first run appeared to show USB rising from $706\text{ KB/s}$ to $1.41\text{ MB/s}$. That was an artifact: payload length changed with baud, and `board["ms"]` froze after RX-buffer overflows. See Mission 1, section 6, in `mission_records.md`.

#### Query 1.2: Packet Framing Overhead and Buffer Underruns
* **Our Inquiry:** *"Why does `samples_per_packet = 8` produce much lower effective throughput than `samples_per_packet = 320`, even though the raw audio byte count sent is identical?"*
* **LLM Conceptual Guidance:** 
  The LLM pointed out two compounding bottlenecks: (1) Protocol overhead—each packet carries 13 bytes of framing header/CRC, meaning an 8-sample packet ($16\text{ bytes}$ data) has $44.8\%$ protocol overhead, whereas a 320-sample packet ($640\text{ bytes}$) has $<2\%$ overhead; (2) OS kernel write syscall latency and USB micro-frame scheduling. Small packets flood the OS USB scheduler with high packet overhead.
* **Our Verification & Takeaway:** 
  Measured payload throughput for 8 vs. 320 samples per packet was:
  - **COM @ 921,600:** $51{,}209\text{ B/s}$ vs. $90{,}556\text{ B/s}$. The wire rate stayed flat at about $92\text{ KB/s}$, so on COM the loss is purely protocol overhead.
  - **Native USB:** $117{,}508\text{ B/s}$ vs. $218{,}326\text{ B/s}$. Here per-packet scheduling cost also matters.

  We adopted $N=320$ ($20\text{ ms}$) as our production standard.

---

### Mission 2: Spectral Aliasing & Memory Hierarchy

#### Query 2.1: Origin of Spectral Folding in Downsampled Silence
* **Our Inquiry:** *"In our 48 kHz silence clip, we see a high-frequency spike around 6.18 kHz. When we downsample to 8 kHz without an anti-aliasing filter, an extra peak appears around 1.81 kHz. What is the mathematical relationship causing this ghost frequency?"*
* **LLM Conceptual Guidance:** 
  The LLM explained the Nyquist-Shannon sampling theorem and spectral folding. When downsampling to $f_s = 8{,}000\text{ Hz}$, the Nyquist limit is $f_N = 4{,}000\text{ Hz}$. Any continuous frequency $f > f_N$ folds back into the first Nyquist zone according to $|f - k \cdot f_s|$ for the integer $k$ nearest to $f / f_s$. Here $k = 1$, giving $|6186 - 8000| = 1814\text{ Hz}$.
* **Our Verification & Takeaway:** 
  We calculated the exact peak index via `np.fft.rfft` on the board's silence clip and confirmed the alias appeared at precisely $1{,}814.0\text{ Hz}$. Enabling the filter suppressed this interference by $63.1\text{ dB}$, proving why digital low-pass filtering must precede sample decimation.

#### Query 2.2: ESP32-S3 Memory Architecture (N16R8) and Flash Partitioning
* **Our Inquiry:** *"Our module is labeled N16R8. Why does `b.info()` show `psram_size = 0` by default, and why is `fs_total` only 1.44 MB when we need to store 4.6 MB of 16 kHz audio?"*
* **LLM Conceptual Guidance:** 
  The LLM clarified that "N16R8" stands for 16 MB NOR Flash and 8 MB Octal-SPI (OPI) PSRAM. Arduino IDE defaults to 4 MB flash and quad-SPI mode without PSRAM initialized. To access the extra silicon, the project build configuration must set: (1) `PSRAM: "OPI PSRAM"`, (2) `Flash Size: "16MB"`, and (3) a custom partition scheme allocating $>5\text{ MB}$ to LittleFS.
* **Our Verification & Takeaway:** 
  We selected `Flash Size: 16MB (128Mb)`, `Partition Scheme: 16M Flash (3MB APP/9.9MB FATFS)` and `PSRAM: OPI PSRAM`. `fs_total` still read `0`, because `LittleFS.begin()` looks for a partition labelled `"spiffs"` and this scheme labels it `"ffat"`. We added a fallback mount on `"ffat"` in `setup()`. After that, `b.info()` reported `psram_size = 8,388,608` and `fs_total = 10,354,688`. This allowed all 144 audio clips ($4.61\text{ MB}$) to be buffered in PSRAM and permanently saved to `/rec.bin` on LittleFS.

---

### Mission 3: Digital Signal Processing & Real-Time Constraints

#### Query 3.1: 512-Point FFT Execution Time on Xtensa LX7 Core
* **Our Inquiry:** *"How long does a 512-point FFT take on an ESP32-S3 running at 240 MHz? What are the key bottlenecks in embedded FFT calculations?"*
* **LLM Conceptual Guidance:** 
  The LLM noted that a naive $O(N^2)$ Discrete Fourier Transform (DFT) with 512 bins and 480 window samples performs roughly 246,000 runtime calls to `sinf()` and `cosf()`, taking upwards of $1.5\text{ to }2.0\text{ seconds}$ on a 240 MHz Xtensa core. Conversely, an in-place Cooley-Tukey Radix-2 FFT ($O(N \log_2 N)$) with precomputed twiddle factors takes roughly $1.0\text{ to }1.5\text{ ms}$, while assembly-optimized vector DSP instructions (ESP-DSP) can achieve $\sim 100\text{ µs}$.
* **Our Verification & Takeaway:** 
  Benchmarking the starter code on hardware revealed an average frame time of **$1{,}863{,}415\text{ µs}$ ($1.86\text{ s}$)**, causing a catastrophic $29.56\text{ s}$ lag. After implementing a Cooley-Tukey Radix-2 FFT with precomputed twiddle and bit-reversal lookup tables in `features.h`, execution time dropped to **$1{,}718\text{ µs}$ on average ($1{,}866\text{ µs}$ max)** across the full 144-clip run. That is $8.6\%$ of the 20 ms hop budget, leaving $91.4\%$ headroom. Both LLM estimates were confirmed: $1.5\text{–}2.0\text{ s}$ for the naive DFT and $1\text{–}2\text{ ms}$ for Radix-2. We did not test the ESP-DSP figure.

#### Query 3.2: Floating-Point Consistency Across Hardware Architectures
* **Our Inquiry:** *"How do we guarantee that our C++ FFT on the ESP32-S3 matches Python's `np.fft.rfft` within the required 0.05 dB margin? What causes numerical divergence?"*
* **LLM Conceptual Guidance:** 
  The LLM explained that the primary sources of numerical drift are window function indexing (symmetric `N-1` vs. periodic `N`), HTK triangular filter normalization differences, and precision degradation from dynamic trigonometric re-computation. By precomputing double-precision twiddle tables during `begin()` and applying identical symmetric Hanning formulations, single-precision IEEE-754 rounding differences remain under $0.02\text{ dB}$.
* **Our Verification & Takeaway:** 
  Our cross-validation (`mission3_bench.py`, board vs. NumPy on the same quantised samples) measured a maximum divergence of **$0.00006\text{ dB}$**, which is well inside the $0.05\text{ dB}$ specification. The LLM's estimate of under $0.02\text{ dB}$ was conservative.

---

### Mission 4: Packet Loss & Synchronization Accounting

#### Query 4.1: Preventing Temporal Label Drift Under Packet Loss
* **Our Inquiry:** *"If a sequence of packets is dropped during transmission (e.g. `skip=(10, 11, 200)`), how should the board and laptop track `first_sample` so that subsequent audio clips are not mislabelled?"*
* **LLM Conceptual Guidance:** 
  The LLM recommended against simple contiguous sample accumulation (`samples += n`). Instead, the firmware must calculate the sequence gap $\Delta = \text{seq} - \text{last\_seq} - 1$ and advance the absolute sample counter by $\Delta \times \text{samples\_per\_packet}$. This treats lost data as a temporal void rather than compressing the timeline, preventing downstream feature frames from shifting into adjacent clip ground-truth windows.
* **Our Verification & Takeaway:** 
  We verified our implementation by intentionally injecting the `skip=(10, 11, 200)` pattern. We received 494 of the 499 frames expected from a 10 s stream with no losses. `first_sample` jumped by exactly $+1{,}280$ samples after packets 10–11 and by $+960$ after packet 200. The last frame started at $159{,}360$, which means zero drift.

---

### Mission 5: Domain Shift & Classifier Evaluation

#### Query 5.1: Nearest-Centroid Classifier Feature Representation
* **Our Inquiry:** *"For a small keyword-spotting dataset (144 clips across 6 classes), what is a robust way to summarize variable frame-length Mel spectrograms into a fixed-dimensional vector for a nearest-centroid classifier?"*
* **LLM Conceptual Guidance:** 
  The LLM suggested computing the temporal mean ($\mu$) and standard deviation ($\sigma$) of each Mel frequency band across the duration of each 1-second clip. For 40 Mel bands, this yields an 80-dimensional feature vector capturing both average spectral timbre and dynamic acoustic energy modulation. It also emphasized standardizing each feature dimension using only the training set's statistics to prevent data leakage.
* **Our Verification & Takeaway:** 
  We trained the nearest-centroid classifier on $66.7\%$ of clips (96 clips) and tested on the remaining $33.3\%$ (48 clips). The classifier reached $77.08\%$ accuracy on ideal laptop features and retained the exact same $77.08\%$ accuracy on board features ($0.00\%$ domain shift loss).

#### Query 5.2: Dissecting Quantisation Noise Floor vs. Harmonic Clipping
* **Our Inquiry:** *"Why did `int8` with scale $S=1.0$ drop classifier accuracy to 62.5%, while `int8` with smaller scale $S=0.25$ dropped accuracy even further to 50.0%, despite having lower mean error in quiet bands?"*
* **LLM Conceptual Guidance:** 
  The LLM explained that $S=1.0$ introduces uniform additive white quantisation noise (+1.8 dB noise floor), which masks quiet phonemes but preserves spectral peaks. In contrast, $S=0.25$ clips any signal with amplitude $|x| > 0.25$. Hard clipping is a non-linear operation that generates spurious odd harmonic overtones across high-frequency Mel bands, corrupting vowel formants and severely degrading linear centroid boundaries.
* **Our Verification & Takeaway:** 
  Inspecting our heatmap plots confirmed high-energy speech frames experienced up to $37.9\text{ dB}$ distortion under $S=0.25$, validating our final decision to ship 16 kHz `int16` with $S=1.0$.

#### Note on Cross-Check Verification (8 kHz classifier result)
We asked an LLM (Claude, via Claude Code) to review our repository against the assignment README. It noticed that our first 8 kHz result ($16.67\%$, all 48 clips predicted as `go`) came from training centroids on 16 kHz features and testing on 8 kHz features. The 40 mel bands cover $20\text{–}8{,}000\text{ Hz}$ in one case and $20\text{–}4{,}000\text{ Hz}$ in the other, so the result measured the rate mismatch, not aliasing.

The LLM provided a check script (`fair8k.py`) that trains and tests at the same 8 kHz rate. It gave $60.42\%$ for 8 kHz filtered → filtered and $20.83\%$ for 8 kHz filtered → unfiltered. We added this matched-rate evaluation to `mission5_classifier.py` (cases 6 and 7), re-ran it, and reproduced the numbers: aliasing alone costs $-39.58$ percentage points. The same review flagged that the Mission 1 and Mission 3 LLM answers had been altered in one revision of `mission_records.md`, and we restored the originally recorded answers.
