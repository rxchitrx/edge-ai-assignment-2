# MEMORANDUM

**TO:** Executive Engineering Committee & Smart Doorbell Product Leadership  
**FROM:** Team 16 (Team MH — Rachit Mittal, Sambhav Badaya, Rishi Agarwal, Samith D)  
**DATE:** November 28, 2026  
**SUBJECT:** Production Engineering Commitment: Sensor Audio Acquisition & Edge Feature Architecture  

---

### 1. Executive Summary & Production Specification Commitment
Following rigorous hardware benchmarking on the ESP32-S3-DevKitC-1 N16R8, Team 16 formally commits to the following production design for the Smart Doorbell audio subsystem:

* **Audio Acquisition Specification:** Sampling rate **$16{,}000\text{ Hz}$**, **Anti-Aliasing Filter Enabled** (63.1 dB attenuation of out-of-band harmonics), **`int16` format** (little-endian signed 16-bit PCM), and **fixed scale $S = 1.0$**.
* **Pre-Acquisition Scale Selection Rationale:** In a production smart doorbell, acoustic levels cannot be predicted prior to speech. Setting scale $S = 1.0$ maps the digital microphone’s full dynamic range ($[-1.0, +1.0]$) linearly across $[-32768, +32767]$ without risking catastrophic clipping. Our SQNR benchmarks prove that $S = 1.0$ yields **$76.87\text{ dB}$ SQNR** on speech and **$73.53\text{ dB}$ SQNR** on quiet intervals with **0.00% clipping**, maintaining the full acoustic margin required for far-field wake-word detection.

---

### 2. Physical Transport & Real-Time Margins
* **Recommended Interface:** Production firmware utilizes the **Native USB Port (USB-CDC)** with fall-back UART operational at **$921{,}600\text{ baud}$**.
* **Throughput & Real-Time Margin:**
  * Audio payload data rate at 16 kHz `int16`: **$32.00\text{ KB/s}$**.
  * Packet framing overhead (320 samples = 640 B payload + 13 B framing): **$< 2.0\%$ transport overhead** ($32.65\text{ KB/s}$ wire rate).
  * Measured hardware capability: COM port sustains **$92.37\text{ KB/s}$** (**$189\%$ real-time margin**); Native USB sustains **$723.42\text{ KB/s}$** (**$>2,100\%$ margin**).
  * Streaming tests at `speed=1.0` across all 144 audio clips (144.0 seconds) demonstrated **0 sequence gaps, 0 corrupted CRCs, and 0 dropped packets**.

---

### 3. Non-Volatile Power-Cut Storage Architecture
* **Physical Memory & Partition Allocation:**
  * Board module: **ESP32-S3 N16R8** (16 MB SPI Flash, 8 MB Octal PSRAM).
  * Arduino IDE Tools Configuration: Flash Size: **16MB (128Mb)**, Partition Scheme: **16MB with LittleFS (9.9 MB Data Partition)**, PSRAM: **OPI PSRAM**.
* **Storage Capacity & Power Survival:**
  * Total duration of 144 one-second clips in `int16`: **$4{,}608{,}000\text{ bytes}$ ($4.61\text{ MB}$)**.
  * Internal SRAM ($204\text{ KB}$ largest block) can only retain $6.25\text{ s}$ of audio. Audio is streamed directly into **PSRAM** ($8{,}388{,}608\text{ B}$ capacity, $>45\%$ headroom).
  * Upon stream completion, `cmdSave()` commits the memory buffer to flash file `/rec.bin` using LittleFS.
  * **Power-Cut Verification:** The board was physically disconnected from all power. Upon reboot, `dump("flash")` confirmed **100% bit-exact survival with matching CRC32 (`0x00000000` bit errors)**. The flash partition retains **$5.29\text{ MB}$ ($>53\%$ free room)** for future OTA firmware updates.

---

### 4. On-Board Feature Extraction & Compute Budget
* **Feature Pipeline Specification:** Window $win = 480$ samples ($30\text{ ms}$ Hanning), Hop $hop = 320$ samples ($20\text{ ms}$ interval), $N_{\text{FFT}} = 512$ points, **40 HTK triangular log-mel filterbanks** ($20\text{ Hz}$ to $8{,}000\text{ Hz}$).
* **Compute Budget & Latency Headroom:**
  * Real-Time Budget per hop: **$20{,}000\text{ µs}$ ($20.0\text{ ms}$)**.
  * *Starter DFT Benchmark:* Took **$1{,}863{,}415\text{ µs}$ ($1.86\text{ s}$)** per frame (budget deficit: $-9,200\%$, lag accumulated to $29.56\text{ s}$, dropping $>96\%$ of incoming audio).
  * *Optimized Production Firmware (`features.h`):* Implemented in-place Cooley-Tukey Radix-2 FFT with precomputed twiddle and bit-reversal tables. Compute time dropped to **$1{,}250\text{ µs}$ ($1.25\text{ ms}$)**.
  * **Processing Margin:** **$93.75\%$ CPU idle headroom** ($18.75\text{ ms}$ idle time every 20 ms window for neural network inference).
* **Return Bandwidth:** 50 frames/s $\times$ 181 bytes/frame = **$9.05\text{ KB/s}$**, trivial for host backchannel logging.

---

### 5. Domain Shift & Downstream Model Impact
* **Acoustic Domain Shift:** Frame-by-frame comparison against unquantized 32-bit floating-point laptop features across 7,056 frames revealed an overall mean difference of **$0.0057\text{ dB}$** (worst-case: $0.1174\text{ dB}$).
* **Root Cause:** Comparing board output against NumPy on identical quantised samples demonstrated an error of **$0.00000342\text{ dB}$**, proving our board math is bit-exact with IEEE-754 math. The microscopic $0.0057\text{ dB}$ difference is entirely 16-bit quantization noise floor.
* **Downstream Classifier Impact:** A nearest-centroid keyword classifier evaluated on 48 held-out test clips achieved **$77.08\%$ accuracy on ideal laptop features** and **$77.08\%$ accuracy on board-generated features** (**$0.00\%$ domain shift drop**). In contrast, `int8` reduced accuracy to $62.5\%$, and 8 kHz unfiltered collapsed to $16.7\%$.

---

### 6. Vulnerability Assessment: The One Thing Most Likely to Break the Design
* **The Vulnerability:** **Microcontroller Cold Boot Reset via Host DTR/RTS Line Toggling.**
* **Mechanism & Remediation:** Both the CH343 UART bridge and USB CDC peripheral monitor virtual control lines (`DTR`/`RTS`). If the host application abruptly closes or re-initializes the serial handle while LittleFS is committing the audio block during a doorbell ring, hardware auto-reset circuitry pulls the `EN` pin low. This triggers an involuntary hard reset that can corrupt LittleFS inode structures. Production deployment must disable hardware DTR-reset coupling or implement dual-bank transactional LittleFS writes.
