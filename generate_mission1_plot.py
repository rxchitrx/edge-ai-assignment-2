import matplotlib.pyplot as plt
import numpy as np

# Data from Rachit's Mac runs
baud_rates = [115200, 921600, 2000000]

# COM port (UART bridge CH343)
com_payload_bs = [11408.2, 90531.9, 194686.7]
com_wire_bs = [11639.9, 92370.8, 198641.3]

# USB port (Native ESP32-S3 USB CDC)
usb_payload_bs = [219178.1, 709013.4, 1415947.7]
usb_wire_bs = [223630.1, 723415.3, 1444709.1]

# Theoretical UART max (10 bits per byte)
uart_theory_bs = [b / 10.0 for b in baud_rates]

fig, ax = plt.subplots(figsize=(9, 5.5))

baud_labels = ["115.2k", "921.6k", "2.0M"]
x = np.arange(len(baud_rates))

# Plot lines
ax.plot(x, [v / 1024.0 for v in com_wire_bs], 'o-', color='#1f77b4', linewidth=2.5, markersize=8, label="COM Port (CH343 UART Bridge)")
ax.plot(x, [v / 1024.0 for v in uart_theory_bs], '--', color='#ff7f0e', linewidth=1.5, label="UART Theoretical Max (Baud / 10)")
ax.plot(x, [v / 1024.0 for v in usb_wire_bs], 's-', color='#2ca02c', linewidth=2.5, markersize=8, label="USB Port (Native USB CDC)")

ax.set_xticks(x)
ax.set_xticklabels(baud_labels, fontsize=11)
ax.set_xlabel("Baud Rate", fontsize=12, fontweight='bold')
ax.set_ylabel("Measured Wire Throughput (KB/s)", fontsize=12, fontweight='bold')
ax.set_title("Mission 1: Throughput vs. Baud Rate (COM vs. USB)", fontsize=14, fontweight='bold', pad=12)
ax.grid(True, linestyle='--', alpha=0.6)
ax.legend(fontsize=11, loc='upper left')

# Annotate values
for i, txt in enumerate(com_wire_bs):
    ax.annotate(f"{txt/1024.0:.1f} KB/s", (x[i], txt/1024.0), textcoords="offset points", xytext=(0,-18), ha='center', fontsize=9, color='#1f77b4', fontweight='bold')

for i, txt in enumerate(usb_wire_bs):
    ax.annotate(f"{txt/1024.0:.1f} KB/s", (x[i], txt/1024.0), textcoords="offset points", xytext=(0,10), ha='center', fontsize=9, color='#2ca02c', fontweight='bold')

plt.tight_layout()
plt.savefig("mission1_speed_vs_baud.png", dpi=300)
print("Saved mission1_speed_vs_baud.png successfully!")
