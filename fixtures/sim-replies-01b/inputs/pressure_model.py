"""Peak pressure on the critical face for one wind direction. North takes a few seconds longer than east."""

import argparse
import time

parser = argparse.ArgumentParser()
parser.add_argument("--wind", choices=["north", "east"], required=True)
wind = parser.parse_args().wind
speed, factor, seconds = {"north": (190.0, 1.8888, 5), "east": (180.0, 1.8227, 1)}[wind]
time.sleep(seconds)
print(f"peak {0.613e-3 * factor * speed ** 2:.1f} kPa")
