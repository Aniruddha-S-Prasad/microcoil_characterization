# Setup the esp communications

import serial
from serial.tools import list_ports_linux

ser_ports = list_ports_linux.comports()

for port in ser_ports:
    if port.description == "NanoESP32 - TinyUSB CDC":
        esp_port = port.device

esp = serial.Serial(esp_port, baudrate=115200)

command = b"n\n"
esp.write(command)
received_message = str(esp.read_until(b"\nShould I send a pulse? [f <num> / r <num> / n] "), "ascii")

# direction of pulse "f"orward or "r"everse
direction = "f"
# number of pulses to send
num_pulses = 32
# gap between pulses in microseconds
gap = 2

command = f"{direction} {num_pulses} {gap}\n"
command = bytearray(command, encoding="ascii")

esp.write(command)

received_message = str(esp.read_until(b"\nShould I send a pulse? [f <num> / r <num> / n] "), "ascii")

print(received_message)
esp.close()