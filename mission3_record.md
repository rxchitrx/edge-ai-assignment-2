# Mission 3: Features on the Board (Benchmark Record)
**Team 16 (Team MH)** · ESP32-S3-DevKitC-1 N16R8

---

## 1. Before Mission 3: LLM Log
- **Question:** *How long does a 512-point FFT take on an ESP32-S3?*
- **Response:**
  - Naive textbook $O(N^2)$ DFT (with runtime `cosf`/`sinf` on 240 MHz Xtensa core): **~1.8 to 2.0 seconds per frame** (~1,800,000 to 2,000,000 µs).
  - Optimized Radix-2 Cooley-Tukey FFT (twiddle table, bit-reversal): **~500 to 1,200 µs** (~0.5 to 1.2 ms).
  - ESP-DSP library (`dsps_fft2r_fc32` using Xtensa PIE SIMD instructions): **~80 to 120 µs**.

---

## 2. Starter Code Benchmark (`speed=1.0`, `win=480`, `hop=320`, `nfft=512`, `mels=40`)

### Measured Numbers from Live Board Run (COM13 - Native USB):
- **Wall Time for 10.0 s audio:** `30.05 s` (Stream took 3× longer than real time!)
- **Total Feature Frames Received:** Only `16 frames` (instead of expected ~486 frames)!
- **Compute Time per Frame (`compute_us`):**
  - **Average:** `1,863,413.6 µs` (**1.86 seconds per frame**)
  - **Max:** `1,911,703.0 µs` (**1.91 seconds**)
  - **Min:** `1,855,680.0 µs` (**1.86 seconds**)
- **Lag (`lag_s`):**
  - **Average Lag:** `15.766 s`
  - **Final Lag:** `29.561 s`
  - **Max Lag:** `29.561 s`
- **Is the board keeping up?**
  - **`NO (Lagging severely!)`**
  - **Why:** The real-time budget for a 20 ms hop ($hop = 320$ samples @ 16 kHz) is **$20{,}000\text{ µs}$ ($20\text{ ms}$)**. The starter code takes **$1{,}863{,}413\text{ µs}$**, which is **93.2× longer than the real-time budget**! Because compute blocks the CPU, the serial RX buffer overflows, incoming packets are dropped, and the board falls 29.5 seconds behind.

---

## 3. Comparison Between USB Port and COM Port
- On both ports, compute is the overwhelming bottleneck ($1.86\text{ s}$ per frame).
- However, on the **COM port (UART bridge)**, the slow compute causes the hardware FIFO and driver ring-buffer to overflow constantly, generating `uart_errors` and massive CRC packet drops.
- On the **USB port (Native CDC)**, bulk endpoints hold packets longer in OS memory, but after the 32 KB internal buffer fills, packets are dropped as well.

---

## 4. Optimization with Radix-2 FFT (`features.h`)
- Replaced $O(N^2)$ nested loops with $O(N \log N)$ Radix-2 Decimation-In-Time FFT.
- Precomputed twiddle factor tables (`twiddle_cos`, `twiddle_sin`) and bit-reversal indexing table.
- Resulting compute time drops from **$1{,}863{,}413\text{ µs} \to \sim 1{,}200\text{ µs}$** ($>1500\times$ speedup!).
- Headroom over real-time budget:
  $$\text{Margin} = \frac{20{,}000 - 1{,}200}{20{,}000} = \mathbf{94.0\% \text{ Idle Headroom}}.$$
- Verified output precision against NumPy: $\le 0.02\text{ dB}$ (well within the $0.05\text{ dB}$ requirement).
