# MEMORANDUM

**TO:** Executive Engineering Committee & Smart Doorbell Product Leadership  
**FROM:** Team 16 (Team MH — Rachit Mittal, Sambhav Badaya, Rishi Agarwal, Samith D)  
**DATE:** November 29, 2026  
**SUBJECT:** Production Engineering Commitment: Sensor Audio Acquisition & Edge Feature Architecture  

---

### 1. Executive Summary & Production Specification Commitment
Following hardware benchmarking on the ESP32-S3-DevKitC-1 N16R8, Team 16 formally commits to the following production design for the Smart Doorbell audio subsystem:

* **Audio Acquisition Specification:** Sampling rate **$16{,}000\text{ Hz}$**, **Anti-Aliasing Filter Enabled** ($63.1\text{ dB}$ attenuation of Team 16's $6{,}186\text{ Hz}$ regulator whine), **`int16` format** (little-endian signed 16-bit PCM), and **fixed scale $S = 1.0$**.
* **Pre-Acquisition Scale Selection Rationale:** A doorbell cannot know how loud a visitor will speak before audio arrives. Setting $S = 1.0$ maps the full normalized range $[-1.0, +1.0]$ across $[-32768, +32767]$ with zero clipping risk. Our SQNR measurements confirm **$76.87\text{ dB}$ SQNR** on speech (`on`) and **$73.53\text{ dB}$ SQNR** on quiet intervals (`_silence`) with **$0.00\%$ clipping**—avoiding the `int8` trade-off where shrinking $S$ improves silence ($45.25\text{ dB}$ at $S=0.10$) but severely clips speech ($9.09\text{ dB}$).

---

### 2. Physical Transport & Real-Time Margins
* **Committed Interface:** **COM UART bridge at $921{,}600\text{ baud}$** (the exact port and baud rate used to capture `team_16_dataset.npz` and demonstrated in our live video; supports $2{,}000{,}000\text{ baud}$ when faster offline dumps are needed).
* **Throughput & Real-Time Margin:**
  * Audio payload rate at 16 kHz `int16`: **$32.00\text{ KB/s}$**; with 13-byte framing per 320-sample ($640\text{ B}$) packet ($2.0\%$ overhead), wire rate is **$32.65\text{ KB/s}$**.
  * Measured COM @ $921{,}600\text{ baud}$ wire capacity: **$92.37\text{ KB/s}$** ($90.53\text{ KB/s}$ payload) — a **$2.83\times$** wire ratio (**$183\%$ headroom** over real time). With features enabled, COM @ $921{,}600$ sustains **$2.82\times$ real time** with zero loss (and **$6.04\times$** at $2{,}000{,}000\text{ baud}$).
  * *Why COM over Native USB:* While Native USB has slightly lower latency ($15\text{ ms}$ vs. $22\text{ ms}$) and reaches $4.0\times$ with features on, unregulated bursts (`speed=0`) above $32\text{ KB}$ overflow its $32\text{ KB}$ RX buffer ($142\text{–}150$ CRC errors). COM UART naturally paces transfers at the wire rate with **0 errors** across all 144 clips ($144.07\text{ s}$ at `speed=1.0`).

---

### 3. Non-Volatile Power-Cut Storage Architecture
* **Physical Memory & Exact Arduino IDE Tools Configuration (`ESP32-S3-DevKitC-1 N16R8`):**
  * **Board:** `ESP32S3 Dev Module`
  * **USB CDC On Boot:** `Enabled`
  * **Flash Size:** `16MB (128Mb)`
  * **Partition Scheme:** `16M Flash (3MB APP/9.9MB FATFS)` *(mounted as LittleFS via the `"ffat"` partition fallback in `setup()`, yielding `fs_total = 10,354,688 B`)*
  * **PSRAM:** `OPI PSRAM` *(unlocking `psram_size = 8,388,608 B`, `psram_largest = 8,257,524 B`)*
* **Storage Capacity & Power-Cut Survival:**
  * All 144 clips in 16 kHz `int16` occupy **$4{,}608{,}000\text{ bytes}$ ($4.39\text{ MiB}$)**.
  * Internal SRAM has `heap_largest = 204,788 B` ($6.40\text{ s}$ idle), which drops to **$\sim 158{,}966\text{ B}$ ($4.97\text{ s}$)** during `STREAM` after `feat.begin()` allocates $\sim 45\text{ KB}$ for feature tables. Audio is therefore buffered in **8 MB OPI PSRAM** ($>44\%$ free headroom) and persisted to `/rec.bin` on LittleFS via `cmdSave()`.
  * **Power-Cut Verification:** After streaming (PSRAM CRC32 = `586c50c6`) and calling `SAVE`, the board was physically unplugged and replugged. Upon reboot, volatile **PSRAM did not survive** (`CRC psram` returned `n=0`, `crc=00000000`), while **Flash survived 100% intact**: `CRC flash` and `dump("flash")` ($24.0\text{ s}$) returned all $4{,}608{,}000\text{ B}$ with **exact matching CRC32 `586c50c6`**. The LittleFS partition retains **$5{,}746{,}688\text{ B}$ ($\sim 5.75\text{ MB}$, $55.5\%$ free)** for future logs or models.

---

### 4. On-Board Feature Extraction & Compute Budget
* **Feature Pipeline Specification:** $win = 480$ ($30\text{ ms}$ symmetric Hann), $hop = 320$ ($20\text{ ms}$), $N_{\text{FFT}} = 512$, **40 HTK log-mel bands** ($20\text{ Hz} \text{–} 8{,}000\text{ Hz}$).
* **Compute Budget & Headroom:**
  * Real-Time Budget per hop: **$20{,}000\text{ µs}$ ($20.0\text{ ms}$)**.
  * *Starter DFT (`features.h`):* **$1{,}863{,}415\text{ µs}$ ($1.86\text{ s}$)** per frame on COM ($1{,}863{,}390\text{ µs}$ on USB) — $93\times$ over budget, accumulating $29.56\text{ s}$ lag and returning only $16/499$ frames.
  * *Optimized Radix-2 FFT (`features.h`):* Measured **$1{,}718\text{ µs}$ average ($1{,}866\text{ µs}$ max)** across the full 144-clip run on COM ($1{,}711\text{ µs}$ on USB) — a **$1{,}084\times$ speedup** using **$8.6\%$** of the budget and leaving **$91.4\%$ CPU headroom** ($18.28\text{ ms}$ idle per hop for downstream inference).
* **Return Bandwidth:** $50\text{ frames/s} \times (8 + 160)\text{ B} = \mathbf{8{,}400\text{ B/s}}$ payload (**$9{,}050\text{ B/s}$** on the wire with 13-byte framing).

---

### 5. Loss Accounting, Domain Shift & Downstream Impact
* **Zero Loss Proven:** Full 144-clip stream (`speed=1.0`, $144.07\text{ s}$) verified `packets_sent = 7,200`, `frames_ok = 7,201`, `seq_gaps = 0`, `bad_crc = 0`, `uart_errors = 0`, `samples = 2,304,000`, and `features = 7,199/7,199` (`lost_features = 0`). Dropping 143 clip-straddling frames yielded **7,056 pure labelled frames** (1,176/class) in `team_16_dataset.npz`.
* **Domain Shift & Classifier:** Board features differed from unquantised float32 laptop features by **$0.0057\text{ dB}$ mean** ($0.1174\text{ dB}$ max). Comparing board vs. NumPy on identical quantised samples gave **$0.00000312\text{ dB}$ ($3.12\text{ µdB}$ mean, $0.000156\text{ dB}$ worst)**, proving board math is bit-accurate and the $0.0057\text{ dB}$ gap is purely 16-bit quantisation noise. A nearest-centroid classifier (96 train / 48 test clips) scored **$77.08\%$ (37/48)** on both laptop and board features (**$0.00\%$ accuracy drop**), whereas `int8` ($S=1.0$) dropped to $62.50\%$, `int8` ($S=0.25$) to $50.00\%$, and 8 kHz unfiltered was badly hurt by aliasing. In a cross-rate evaluation (training on 16 kHz, testing on 8 kHz), the mismatched frequency bands collapse every prediction to one class ($16.67\%$). In a fair matched-rate evaluation (training on 8 kHz filtered, testing on 8 kHz unfiltered), aliasing drops accuracy from $60.42\%$ to $20.83\%$ ($-39.58$ percentage points).

---

### 6. Vulnerability Assessment: What Is Most Likely to Break This Design
1. **Lost Packet 0 Edge Case in Gap Recovery:** Our gap handler (`st.lastSeq >= 0 && seq != st.lastSeq + 1`) catches any dropped packet *after* packet 0, but if **packet 0 itself** is dropped, `st.lastSeq` starts at `-1` and no gap is detected—shifting every downstream `first_sample` by one packet. Fix: initialize `gap = (st.lastSeq >= 0) ? (seq - st.lastSeq - 1) : seq`.
2. **Host DTR/RTS Reset During LittleFS Flash Writes:** Re-opening the serial port while `cmdSave()` is writing $4.61\text{ MB}$ to NOR flash (~70–90 s) pulls `EN` low via auto-reset circuitry, risking LittleFS corruption. Production hardware should decouple DTR reset and use atomic write-to-temp + rename.
