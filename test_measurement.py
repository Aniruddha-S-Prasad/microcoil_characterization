import logging
import sys
import time
from datetime import datetime

time_str = datetime.now().strftime(r"%Y-%m-%d_%H%M%S")

logging.basicConfig(
    filename=f"logs/{time_str}.log",
    format='%(asctime)s %(message)s',
    filemode='w'
)
print(f"Logs present in logs/{time_str}.log")

log = logging.getLogger()
# Also output logs to stdout (console)
log.addHandler(logging.StreamHandler(sys.stdout))

log.setLevel(logging.CRITICAL)

# ----------------------------------------------------------------------------------------------------------- #
# Top level configureations

visa_timeout = 5*60000

# ----------------------------------------------------------------------------------------------------------- #
# Setup the esp serial communication

import serial
if sys.platform.startswith("linux"):
    from serial.tools import list_ports_linux as ls_ports
    is_windows = False
elif sys.platform.startswith("win"):
    from serial.tools import list_ports_windows as ls_ports
    is_windows = True
else: 
    raise Exception("Unsupported operating system!")

if is_windows:
    # If running on windows, please check this value before running!!
    esp_port = "COM4"
else:
    ser_ports = ls_ports.comports()

    for port in ser_ports:
        if port.description == "NanoESP32 - TinyUSB CDC":
            esp_port = port.device

esp = serial.Serial(esp_port, baudrate=115200)

command = b"n\n"
esp.write(command)
received_message = str(esp.read_until(b"Should I send a pulse? [f|r <num_pulses> <gap_us> <width_ns> / n] "), "ascii")
if "No op" in received_message:
    log.debug("Serial communication with ESP32 established.")
    
else:
    log.critical("Serial communication with ESP32 failed!")
    raise(Exception("ESP32 communication failed!!"))

# ----------------------------------------------------------------------------------------------------------- #
# Setup the smu

from KeysightB2900_wrapper import *

INSTRUMENT_ADDRESS = 'USB0::0x0957::0x8C18::MY51144155::INSTR'
smu = KeysightB2900(INSTRUMENT_ADDRESS, timeout=visa_timeout)

smu.reset()
smu.check_errors()
smu.ch1.source.function_mode = SourceMode.VOLTAGE

# ----------------------------------------------------------------------------------------------------------- #
# Setup the scope

import pyvisa
from oscilloscope import setup_scope, write_list, transfer_waveform
res_mgr = pyvisa.ResourceManager()

osc = setup_scope(res_mgr, timeout=visa_timeout)

#  ----------------------------------------------------------------------------------------------------------- #
# Measurement
import numpy as np
import matplotlib.pyplot as plt
from pulse_analysis import find_pulse_amplitude

measurement_folder = "measurements/test_measurements"

# Configure timebase
write_list(osc,[
    ":timebase:scale 50e-9",
    ":timebase:delay 100e-9"
])

for channel in ["channel1", "channel2"]:
    # Configure channels
    write_list(osc, [
        f":{channel}:disp on",
        f":{channel}:probe 10",
        f":{channel}:scale 1.0",
        f":{channel}:offset 7"
    ])

osc.write(":acquire:type normal")

try:
    applied_voltages = []
    measured_current_amplitudes = []
    for voltage in np.arange(8, 9.8, 0.1):
        smu.ch1.source.voltage.level = voltage
        smu.ch1.sense.current.protection = 1.25
        smu.ch1.output.on()

        write_list(osc, [
            ":trigger:mode edge",
            ":trigger:edge:source channel1",
            f":trigger:edge:level {0.9*voltage: .2f}",
            ":trigger:edge:slope negative"
        ])

        osc.write(":single")
        while osc.query(":rstate?") != "SING":
            time.sleep(0.1)
        time.sleep(0.5)
        # direction of pulse "f"orward or "r"everse
        direction = "f"
        # number of pulses to send
        num_pulses = 1
        # gap between pulses in microseconds
        gap = 2
        # pulse width in nanoseconds
        width = 37

        command = f"{direction} {num_pulses} {gap} {width}\n"
        command = bytearray(command, encoding="ascii")

        esp.write(command)

        received_message = str(esp.read_until(b"Should I send a pulse? [f|r <num_pulses> <gap_us> <width_ns> / n] "), "ascii")

        print(received_message)

        wait_time = 0
        while osc.query(":rstate?") != "STOP":
            time.sleep(0.1)
            wait_time += 0.1
            if wait_time > 2:
                esp.write(command)

                received_message = str(esp.read_until(b"Should I send a pulse? [f|r <num_pulses> <gap_us> <width_ns> / n] "), "ascii")

                print(received_message)
                break
        
        if wait_time > 2 and osc.query(":rstate?") != "STOP":
            continue
        
        write_list(osc, [
            ":measure:nwidth channel1",
            ":measure:falltime channel1"
        ])
        
        data = transfer_waveform(osc)
        pulse = data[:, 3] - data[:, 1]
        current_pulse = pulse/3.0
        estimated_amp = find_pulse_amplitude(current_pulse)

        # np.savetxt(f"{measurement_folder}/{voltage: .2f}.csv", np.c_[data, current_pulse], "%.4e", delimiter=",", header="t(s), Ch1(V), t(s), Ch2(V), I(A)")

        plt.subplots(nrows=1, ncols=2, figsize=(8, 4), layout="constrained")
        plt.suptitle(f"SMU voltage: {voltage: .2f}")
        plt.subplot(121)
        plt.ylim((-1.5, 10.0))
        plt.plot(data[:, 0], data[:, 1], label="Channel 1")
        plt.plot(data[:, 0], data[:, 3], label="Channel 2")
        plt.ylabel("Voltage (V)")
        plt.xlabel("Time (s)")
        plt.grid(True)
        plt.legend()
        plt.subplot(122)
        plt.plot(data[:, 0], current_pulse, label="Diff")
        plt.axhline(estimated_amp, color='r', linestyle='--', label=f'Estimated Amplitude: {estimated_amp:.2f} A')
        plt.ylabel(r"Current (A)")
        plt.xlabel("Time (s)")
        plt.xlim((-100e-9, 200e-9))
        plt.grid(True)
        plt.legend()
        # plt.savefig(f"{measurement_folder}/{voltage: .2f}.png")
        plt.close()

        applied_voltages.append(voltage)
        measured_current_amplitudes.append(estimated_amp)
        if input() == "\n":
            continue
        # plt.show()
except Exception as e:
    print(e)
finally:
    # if len(applied_voltages) > 0:
        # np.savetxt(
        #     f"{measurement_folder}/distilled_data.csv",
        #     np.c_[np.array(applied_voltages), np.array(measured_current_amplitudes)],
        #     "%.4e", delimiter=",", header="SMU voltage (V), Measured pulse current (A)"
        # )
    
# ----------------------------------------------------------------------------------------------------------- #
    # VISA and serial cleanup
    smu.ch1.output.off()
    osc.close()
    smu.close()
    res_mgr.close()
    esp.close()
# ----------------------------------------------------------------------------------------------------------- #
