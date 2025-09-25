from KeysightB2900_wrapper import *

import numpy as np
import matplotlib as mpl
import matplotlib.pyplot as plt

# --- Configuration ---
INSTRUMENT_ADDRESS = 'USB0::0x0957::0x8C18::MY51144155::INSTR' # CHANGE THIS


# --- Example Usage for Constant Voltage Output ---
if __name__ == "__main__":
    
    OUTPUT_VOLTAGE = 9.5 # Volts
    CURRENT_LIMIT = 1.0  # Amps

    # Use a 'with' block for automatic connection closing and output off
    try:
        with KeysightB2900(INSTRUMENT_ADDRESS, timeout=10000) as smu:
            print("\nResetting instrument...")
            smu.reset()
            smu.check_errors()

            print(f"Configuring Channel 1 for {OUTPUT_VOLTAGE}V output, {CURRENT_LIMIT}A limit...")

            # --- Channel 1 Configuration ---
            # 1. Set source function to VOLTAGE
            smu.ch1.source.function_mode = SourceMode.VOLTAGE
            # (Source shape defaults to DC if not PULSE, but can be explicit)
            # smu.ch1.source.function_shape = SourceShape.DC # Optional

            # 2. Set the desired DC voltage level
            smu.ch1.source.voltage.level = OUTPUT_VOLTAGE

            # 3. Set the current protection (compliance limit)
            #    Note: Even though it's under 'sense', :SENS:CURR:PROT is the
            #    command for current compliance when sourcing voltage.
            smu.ch1.sense.current.protection = CURRENT_LIMIT

            # Optional: Ensure the measurement range for current (if it were being measured)
            # is high enough to not cause issues if compliance is hit, though not strictly
            # necessary if no measurement is active.
            # For a 2A limit, a 3A or higher range would be safe if measuring.
            # smu.ch1.sense.current.range_auto = False
            # smu.ch1.sense.current.range = 3.0 # e.g., 3A range

            smu.check_errors() # Check for errors after configuration

            # 4. Turn the output ON
            print("Turning output ON...")
            smu.ch1.output.on()
            smu.check_errors()

            print(f"Channel 1 is now outputting {OUTPUT_VOLTAGE}V with a {CURRENT_LIMIT}A current limit.")
            print("The output will remain ON until you press Enter.")

            # Keep the script running so the output stays on
            try:
                input("Press Enter to turn off output and exit...")
            except KeyboardInterrupt:
                print("\nKeyboard interrupt received. Turning off output...")

            # 5. Turn the output OFF (this will also happen when 'with' block exits)
            #    It's good practice to do it explicitly before the 'with' block handles it.
            print("Turning output OFF...")
            smu.ch1.output.off()
            smu.check_errors()

    except pyvisa.errors.VisaIOError as e:
        print(f"VISA Communication Error: {e}")
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
    finally:
        print("Script finished.")
