import re
import sys
import pyvisa
import time
import numpy as np
import matplotlib.pyplot as plt

if sys.platform.startswith("linux"):
    osc_addr = "USB0::2391::6056::MY52442084::0::INSTR"
elif sys.platform.startswith("win"):
    osc_addr = "USB0::0x0957::0x17A8::MY52442084::INSTR"
else: 
    raise Exception("Unsupported operating system!")

def write_list(visa_res: pyvisa.Resource, messages: list[str]) -> list[int]:
    list_bytes_written = list()
    for message in messages:
        list_bytes_written.append(visa_res.write(message))
    return list_bytes_written

def setup_scope(res_mgr: pyvisa.ResourceManager, timeout=60000) -> pyvisa.Resource:
    osc = res_mgr.open_resource(osc_addr)

    # Set timeout
    osc.timeout = timeout
    osc.write_termination = "\n"
    osc.read_termination = "\n"

    # Query identity of instrument
    osc_idn = osc.query("*IDN?")
    print("Connected to: " + osc_idn)

    # reset the oscilloscope
    osc.write("*RST")
    time.sleep(1)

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
            f":{channel}:scale 1.5",
            f":{channel}:offset 5"
        ])

    # Configure trigger
    write_list(osc, [
        ":trigger:mode edge",
        ":trigger:edge:source channel1",
        ":trigger:edge:level 0.75",
        ":trigger:edge:slope negative"
    ])

    osc.write(":acquire:type normal")

    return osc

def transfer_waveform(osc: pyvisa.Resource) -> np.ndarray:
    waveform_info = []
    # Configure the waveform transfer
    for channel in ["channel1","channel2"]:
        write_list(osc,[
            f":waveform:source {channel}",
            ":waveform:format BYTE",
            ":waveform:byteorder MSBFirst",
            ":waveform:unsigned off",
            ":waveform:format ascii",
            ":waveform:points:mode raw",
            ":waveform:points 10000",
        ])

        waveform_preamble = osc.query(":waveform:preamble?").split(",")
        waveform_info.append({
            "format": waveform_preamble[0],
            "type":waveform_preamble[1],
            "points":waveform_preamble[2],
            "count":waveform_preamble[3],
            "x_increment":float(waveform_preamble[4]),
            "x_origin":float(waveform_preamble[5]),
            "x_reference":int(waveform_preamble[6]),
            "y_increment":float(waveform_preamble[7]),
            "y_origin":float(waveform_preamble[8]),
            "y_reference":int(waveform_preamble[9]),
        })

        waveform_data: str = osc.query(":waveform:data?")

        # Remove header
        waveform_data = re.sub(r"^#\d+", "", waveform_data)

        # Convert and store floats in respective numpy arrays
        if channel == "channel1":
            ch1_y_data = np.array(
                [float(x) for x in waveform_data.split(",")]
            )
        elif channel == "channel2":
            ch2_y_data = np.array(
                [float(x) for x in waveform_data.split(",")]
            )

    ch1_x_data = waveform_info[0]["x_origin"] + np.arange(ch1_y_data.shape[0])*waveform_info[0]["x_increment"]
    ch2_x_data = waveform_info[1]["x_origin"] + np.arange(ch2_y_data.shape[0])*waveform_info[1]["x_increment"]
    
    return np.vstack((ch1_x_data, ch1_y_data, ch2_x_data, ch2_y_data)).T

def main():
    # create a resource manager
    res_mgr = pyvisa.ResourceManager("@py")
    osc = setup_scope(res_mgr)
    # Start a single acquisition
    osc.write(":single")

    # Wait until acquisition is completed
    # Query state until stop is reached
    while osc.query(":rstate?") != "STOP":
        time.sleep(0.1)

    # Configure the waveform transfer
    for channel in ["channel1","channel2"]:
        write_list(osc,[
            f":waveform:source {channel}",
            ":waveform:format BYTE",
            ":waveform:byteorder MSBFirst",
            ":waveform:unsigned off",
            ":waveform:format ascii",
            ":waveform:points:mode raw",
            ":waveform:points 10000",
        ])

        waveform_preamble = osc.query(":waveform:preamble?").split(",")
        waveform_info = {
            "format": waveform_preamble[0],
            "type":waveform_preamble[1],
            "points":waveform_preamble[2],
            "count":waveform_preamble[3],
            "x_increment":float(waveform_preamble[4]),
            "x_origin":float(waveform_preamble[5]),
            "x_reference":int(waveform_preamble[6]),
            "y_increment":float(waveform_preamble[7]),
            "y_origin":float(waveform_preamble[8]),
            "y_reference":int(waveform_preamble[9]),
        }

        waveform_data: str = osc.query(":waveform:data?")

        # Remove header
        waveform_data = re.sub(r"^#\d+", "", waveform_data)

        # Convert and store floats in respective numpy arrays
        if channel == "channel1":
            ch1_y_data = np.array(
                [float(x) for x in waveform_data.split(",")]
            )
        elif channel == "channel2":
            ch2_y_data = np.array(
                [float(x) for x in waveform_data.split(",")]
            )
    
    # Close connections
    osc.close()
    # Close resource manager
    res_mgr.close()

    x_data = np.arange(
        waveform_info["x_origin"], 
        waveform_info["x_origin"] + ch1_y_data.shape[0]*waveform_info["x_increment"],
        step=waveform_info["x_increment"]
    )
    plt.subplots()
    plt.plot(x_data, ch1_y_data)
    plt.plot(x_data, ch2_y_data)
    plt.grid(True)
    plt.show()

    return

if __name__ == "__main__":
    main()