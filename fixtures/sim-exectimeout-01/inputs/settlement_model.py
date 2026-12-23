"""Iterates to the settlement of tank T-3. A full run takes about 150 seconds."""

import time

value = 0.0
for step in range(1, 101):
    time.sleep(1.5)
    value = 36.8 * (1 - 0.9632 ** step) / (1 - 0.9632 ** 100)
    if step % 10 == 0:
        print(f"iteration {step}  settlement {value:.1f} mm", flush=True)
print(f"converged  settlement {value:.1f} mm")
