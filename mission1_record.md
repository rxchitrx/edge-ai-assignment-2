# Mission 1: The Pipe (Data Rate and Data Type)
**Team 16 (Team MH)** · ESP32-S3-DevKitC-1 N16R8

---

## 1. Predictions

### Required Audio Data Rates (Laptop → Board)
- **16 kHz float32:** $16{,}000 \times 4\text{ bytes} = 64{,}000\text{ B/s} = 64.00\text{ KB/s}$
- **16 kHz int16:** $16{,}000 \times 2\text{ bytes} = 32{,}000\text{ B/s} = 32.00\text{ KB/s}$
- **16 kHz int8:** $16{,}000 \times 1\text{ byte} = 16{,}000\text{ B/s} = 16.00\text{ KB/s}$
- **8 kHz int16:** $8{,}000 \times 2\text{ bytes} = 16{,}000\text{ B/s} = 16.00\text{ KB/s}$
- **8 kHz int8:** $8{,}000 \times 1\text{ byte} = 8{,}000\text{ B/s} = 8.00\text{ KB/s}$

### UART 115,200 Baud Theoretical Capacity
- Standard UART format (8N1): 1 start bit + 8 data bits + 0 parity + 1 stop bit = **10 bits per byte**.
- Theoretical maximum bandwidth:
  $$\frac{115{,}200\text{ baud}}{10\text{ bits/byte}} = 11{,}520\text{ B/s} \approx 11.25\text{ KB/s}$$
- **Prediction:** A 115,200 baud UART **cannot** support real-time audio for any 16 kHz format (even int8 requires $16.0\text{ KB/s} > 11.25\text{ KB/s}$). It cannot even support 8 kHz int16 ($16.0\text{ KB/s}$). Only 8 kHz int8 ($8.0\text{ KB/s} < 11.25\text{ KB/s}$) could theoretically fit.

### Feature Data Rate (Board → Laptop)
- Frame rate: 16 kHz audio with $win=480$, $hop=320$ samples $\implies \frac{16{,}000}{320} = 50\text{ frames/second}$ (one frame every $20\text{ ms}$).
- Payload per feature frame:
  - 40 log-mel values $\times 4\text{ bytes (float32)} = 160\text{ bytes}$
  - Header per feature: `first_sample` (4 bytes) + `compute_us` (4 bytes) = 8 bytes
  - Total frame payload = 168 bytes
  - Transport frame overhead: 9 bytes header + 4 bytes CRC = 13 bytes
  - Total bytes per frame = $168 + 13 = 181\text{ bytes}$
- **Total Feature Return Bandwidth:**
  $$50\text{ frames/s} \times 181\text{ bytes/frame} = 9{,}050\text{ B/s} \approx 8.84\text{ KB/s}$$

---

## 2. Speed Measurements (`speed=0`)

### COM Port (CH343 USB-UART Bridge)
| Baud Rate | Measured Wire Speed (B/s) | Measured Wire Speed (KB/s) | Theoretical UART Max | Efficiency |
|---|---|---|---|---|
| **115,200** | 11,639.9 B/s | 11.37 KB/s | 11,520 B/s | ~99.0% |
| **921,600** | 92,370.8 B/s | 90.21 KB/s | 92,160 B/s | ~98.2% |
| **2,000,000** | 198,641.3 B/s | 194.00 KB/s | 200,000 B/s | ~97.3% |

### USB Port (Native ESP32-S3 USB CDC)
| Set Baud Rate | Measured Wire Speed (B/s) | Measured Wire Speed (KB/s) | CRC Errors |
|---|---|---|---|
| **115,200** | 223,630.1 B/s | 218.39 KB/s | 0 |
| **921,600** | 723,415.3 B/s | 706.46 KB/s | 148 |
| **2,000,000** | 1,444,709.1 B/s | 1,410.85 KB/s | 341 |

---

## 3. Difference Between COM and USB Ports

1. **Hardware Path & Protocol:**
   - **COM Port:** Goes through an external USB-to-UART bridge IC (CH343). The computer talks USB to the chip, but the chip talks physical serial UART to the ESP32-S3 RX/TX pins. Physical bit timing (10 bits per byte) strictly limits the throughput to $\text{Baud} / 10$.
   - **USB Port:** Connects directly to the ESP32-S3's internal USB OTG / USB Serial JTAG peripheral running USB 2.0 Full-Speed (12 Mbps). Data is transferred in USB packets (bulk endpoints, 64-byte packets), not physical start/stop bits.
2. **Role of "Baud Rate":**
   - On the COM port, baud rate is real and controls the physical UART clock.
   - On the Native USB port, "baud rate" is purely an emulated line-coding field in the USB CDC descriptor; the physical hardware ignores it and transmits packets at native USB speed (up to ~1.4 MB/s). High speeds can cause host buffer overruns resulting in dropped USB packets (seen as CRC errors when pushed beyond 700 KB/s with `speed=0`).

---

## 4. Real-Time Feasibility Table (`speed=1.0`)

| Audio Format | Required Rate | COM @ 115,200 | COM @ 921,600 | USB (Native CDC) |
|---|---|---|---|---|
| **16 kHz float32** | 64.0 KB/s | **NO** (Buffer overflow) | **YES** (Zero loss) | **YES** (Zero loss) |
| **16 kHz int16** | 32.0 KB/s | **NO** (Buffer overflow) | **YES** (Zero loss) | **YES** (Zero loss) |
| **16 kHz int8** | 16.0 KB/s | **NO** (Buffer overflow) | **YES** (Zero loss) | **YES** (Zero loss) |
| **8 kHz int16** | 16.0 KB/s | **NO** (Buffer overflow) | **YES** (Zero loss) | **YES** (Zero loss) |
| **8 kHz int8** | 8.0 KB/s | **YES** (Zero loss) | **YES** (Zero loss) | **YES** (Zero loss) |

---

## 5. Packet Size Effect (`samples_per_packet`)

Each packet incurs 13 bytes of overhead (2 bytes sync `A5 5A` + 1 byte type + 4 bytes seq + 2 bytes len + 4 bytes CRC32).

| Samples per Packet | Raw Audio Data (int16) | Overhead Fraction | Measured Throughput (USB) |
|---|---|---|---|
| **8** | 16 bytes | $\frac{13}{29} = 44.8\%$ | 102.36 KB/s |
| **64** | 128 bytes | $\frac{13}{141} = 9.2\%$ | 187.25 KB/s |
| **320** | 640 bytes | $\frac{13}{653} = 2.0\%$ | ~700+ KB/s (Wire limited) |
| **1024** | 2048 bytes | $\frac{13}{2061} = 0.6\%$ | ~1400+ KB/s (Max payload) |

**Conclusion:** At 8 samples per packet, nearly half the bandwidth is consumed by framing headers, and per-packet OS syscall latency severely degrades throughput. A packet size of 320 samples ($20\text{ ms}$ at 16 kHz) balances low latency with negligible framing overhead ($<2\%$).
