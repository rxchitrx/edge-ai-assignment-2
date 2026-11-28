# Mission 5: Laptop vs Board (Domain Shift & Classifier Analysis)
**Team 16 (Team MH)** · ESP32-S3-DevKitC-1 N16R8

---

## 1. Aim
To quantify the domain shift between ideal laptop floating-point features and embedded ESP32-S3 board features, isolate the physical mechanisms driving errors (quantisation vs. firmware implementation vs. aliasing), and evaluate downstream impact on spoken command classification.

---

## 2. Frame-by-Frame Comparison (Task 1)
- **Dataset:** 7,056 valid frames across all 144 audio clips (16 kHz, antialias=True, $win=480$, $hop=320$, $nfft=512$, $mels=40$).
- **Overall Difference (|Board - Laptop| in dB):**
  - **Mean Difference:** `0.0057 dB`
  - **RMS Difference:** `0.0090 dB`
  - **Worst-Case Difference:** `0.1174 dB`

### Per-Class Difference Table
| Class | Frames | Mean Diff (dB) | Worst Diff (dB) | RMS Diff (dB) |
|---|---|---|---|---|
| **`on`** | 1,176 | 0.0053 dB | 0.0884 dB | 0.0086 dB |
| **`off`** | 1,176 | 0.0058 dB | 0.1038 dB | 0.0091 dB |
| **`stop`** | 1,176 | 0.0053 dB | 0.1132 dB | 0.0086 dB |
| **`go`** | 1,176 | 0.0054 dB | 0.1045 dB | 0.0086 dB |
| **`_unknown`** | 1,176 | 0.0051 dB | 0.0819 dB | 0.0083 dB |
| **`_silence`** | 1,176 | 0.0074 dB | 0.1174 dB | 0.0106 dB |

---

## 3. Separating the Causes (Task 2)
By running NumPy on the exact reconstructed `int16` quantised samples (`x_hat` with $S=1.0$):
- **Cause A (Firmware Maths: Board vs. NumPy on same quantised samples):**
  - Mean difference: **`0.00000342 dB` (3.42 micro-dB)**, Worst: `0.000157 dB`.
  - Proves the C++ Radix-2 FFT and log-mel pipeline on the ESP32-S3 is bit-exact with Python within IEEE-754 single-precision float rounding limits.
- **Cause B (Input Quantisation: int16 vs. float32):**
  - Mean difference: **`0.005705 dB`**, Worst: `0.117453 dB`.
  - Explains 100% of the observed difference between laptop and board.

---

## 4. Alternative Acquisition Settings (Task 3)
| Setting | Mean Diff (dB) | Worst Diff (dB) | Key Failure Mechanism |
|---|---|---|---|
| **int8 ($S = 1.0$)** | 1.800 dB | 18.434 dB | Coarse quantization noise floor (+1.8 dB across all bands). |
| **int8 ($S = 0.25$)** | 1.255 dB | 37.903 dB | Severe non-linear peak clipping on loud phonemes. |
| **8 kHz Unfiltered** | 8.076 dB | 51.301 dB | 6.18 kHz regulator whine aliases down to 1.81 kHz ghost tone. |

---

## 5. Nearest-Centroid Classifier & Domain Shift (Task 4)
- **Features:** 80-dimensional vector per clip (per-band mean and standard deviation across frames).
- **Split:** Stratified 66.7% Train (96 clips) / 33.3% Test (48 clips). Standardized with training set $\mu, \sigma$.

### Test Accuracy Results
| Evaluation Condition | Test Accuracy | Correct / Total | Impact |
|---|---|---|---|
| **1. Laptop Features (Original float32)** | **77.08%** | 37 / 48 | Baseline benchmark |
| **2. Board Features (16 kHz, i16, S=1.0)** | **77.08%** | **37 / 48** | **0.00% Domain Shift Drop! Perfect hardware transfer!** |
| **3. int8 Quantised ($S = 1.0$)** | 62.50% | 30 / 48 | -14.58% accuracy drop due to noise floor |
| **4. int8 Quantised ($S = 0.25$)** | 50.00% | 24 / 48 | -27.08% accuracy drop due to harmonic distortion |
| **5. 8 kHz Unfiltered (Aliased)** | 16.67% | 8 / 48 | -60.41% drop (Equivalent to random guessing!) |

---

## 6. The Shipping Decision (Task 5)
**We choose to ship: 16 kHz, antialias=True, int16 format, scale $S = 1.0$.**

### Justification:
1. **Zero Model Performance Drop:**
   Board features achieve **77.08% accuracy**, exactly identical to 32-bit floating-point laptop training (0.00% degradation). In contrast, int8 drops accuracy by 15–27%, and 8 kHz unfiltered collapses to near random chance (16.7%).
2. **Bandwidth Feasibility:**
   At 16 kHz int16, the data rate is $32.0\text{ KB/s}$. As proven in Mission 1, both COM @ 921,600 baud ($92.4\text{ KB/s}$) and Native USB ($723\text{ KB/s}$) carry this with $>180\%$ headroom.
3. **Storage Fit:**
   All 144 clips require $4.61\text{ MB}$. With 16MB Flash and LittleFS ($9.9\text{ MB}$ partition), the entire recording fits into non-volatile storage with $>53\%$ storage margin left over.
4. **Compute Headroom:**
   The optimized Radix-2 feature pipeline takes **$1.25\text{ ms}$** per 20 ms hop on the ESP32-S3, leaving **$93.8\%$ CPU idle headroom**.
