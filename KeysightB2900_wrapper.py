from gpib_ctypes import make_default_gpib
make_default_gpib()

import pyvisa
import numpy as np
from enum import Enum
import csv # <-- Import csv module
from datetime import datetime # <-- Import datetime module


# --- Enums for SCPI Keywords (improves readability and reduces typos) ---
# (Enum definitions remain the same as before)
class SourceMode(Enum):
    VOLTAGE = "VOLT"
    CURRENT = "CURR"

class SourceShape(Enum):
    DC = "DC"
    PULSE = "PULS"

class SweepMode(Enum):
    LINEAR = "LIN"
    LOGARITHMIC = "LOG"
    LIST = "LIST"
    FIXED = "FIX" # For source mode, not sweep spacing
    SWEEP = "SWE" # For source mode

class TriggerSource(Enum):
    IMMEDIATE = "IMM"
    TIMER = "TIM"
    AINT = "AINT" # Auto
    BUS = "BUS"
    EXTERNAL = "EXT"
    MANUAL = "MAN"
    # Add others as needed (LAN, INTernal)

class SenseFunction(Enum):
    VOLTAGE = '"VOLT:DC"' # SCPI requires quotes for these strings
    CURRENT = '"CURR:DC"'
    RESISTANCE = '"RES"'
    ALL = "ALL" # Special case for :SENS:FUNC:ALL


# --- Helper Classes for SCPI Subsystems ---
# (_OutputChannel, _SourceChannel and its nested classes,
#  _SenseChannel and its nested classes, _TriggerChannel,
#  _FetchChannel, _System remain the same as before)
# ... (Keep all the helper class definitions from the previous version) ...
class _OutputChannel:
    """Handles :OUTP commands for a specific channel."""
    def __init__(self, instrument, channel):
        self._inst = instrument
        self._channel = channel
        self._base = f":OUTP{self._channel}"

    @property
    def state(self):
        # Use query_int for robustness
        return self._inst.query_int(f"{self._base}:STAT?") == 1

    @state.setter
    def state(self, value: bool):
        self._inst.write(f"{self._base}:STAT {'ON' if value else 'OFF'}")

    def on(self):
        self.state = True

    def off(self):
        self.state = False

class _SourceChannel:
    """Handles :SOURce commands for a specific channel."""
    def __init__(self, instrument, channel):
        self._inst = instrument
        self._channel = channel
        self._base = f":SOUR{self._channel}"
        # Nested classes for voltage/current specific settings
        self.voltage = self._VoltageSource(instrument, channel)
        self.current = self._CurrentSource(instrument, channel)
        self.pulse = self._PulseSource(instrument, channel)
        self.sweep = self._SweepSource(instrument, channel)
        self.list = self._ListSource(instrument, channel)

    @property
    def function_mode(self):
        mode_str = self._inst.query(f"{self._base}:FUNC:MODE?")
        return SourceMode(mode_str)

    @function_mode.setter
    def function_mode(self, mode: SourceMode):
        self._inst.write(f"{self._base}:FUNC:MODE {mode.value}")

    @property
    def function_shape(self):
        shape_str = self._inst.query(f"{self._base}:FUNC:SHAP?")
        return SourceShape(shape_str)

    @function_shape.setter
    def function_shape(self, shape: SourceShape):
        self._inst.write(f"{self._base}:FUNC:SHAP {shape.value}")

    # --- Nested classes for specific source types ---
    class _VoltageSource:
        def __init__(self, instrument, channel):
            self._inst = instrument
            self._base = f":SOUR{channel}:VOLT"

        @property
        def mode(self):
            mode_str = self._inst.query(f"{self._base}:MODE?")
            return SweepMode(mode_str)

        @mode.setter
        def mode(self, mode: SweepMode):
            self._inst.write(f"{self._base}:MODE {mode.value}")

        @property
        def level(self):
            return self._inst.query_float(f"{self._base}:LEV?")

        @level.setter
        def level(self, value: float):
            # Use scientific notation for consistency and range
            self._inst.write(f"{self._base}:LEV {value:.6e}")

        @property
        def trigger_level(self):
             return self._inst.query_float(f"{self._base}:LEV:TRIG?")

        @trigger_level.setter
        def trigger_level(self, value: float):
             self._inst.write(f"{self._base}:LEV:TRIG {value:.6e}")

        @property
        def start(self):
            return self._inst.query_float(f"{self._base}:STAR?")

        @start.setter
        def start(self, value: float):
            self._inst.write(f"{self._base}:STAR {value:.6e}")

        @property
        def stop(self):
            return self._inst.query_float(f"{self._base}:STOP?")

        @stop.setter
        def stop(self, value: float):
            self._inst.write(f"{self._base}:STOP {value:.6e}")

        @property
        def points(self):
            return self._inst.query_int(f"{self._base}:POIN?")

        @points.setter
        def points(self, value: int):
            self._inst.write(f"{self._base}:POIN {value}")

        # Add range, autorange etc. as needed

    class _CurrentSource:
         # Similar structure to _VoltageSource, implement as needed
        def __init__(self, instrument, channel):
            self._inst = instrument
            self._base = f":SOUR{channel}:CURR"
        # Add properties/methods for current level, mode, start, stop, points etc.

    class _PulseSource:
        def __init__(self, instrument, channel):
            self._inst = instrument
            self._base = f":SOUR{channel}:PULS"

        @property
        def delay(self):
            return self._inst.query_float(f"{self._base}:DEL?")

        @delay.setter
        def delay(self, value: float):
            self._inst.write(f"{self._base}:DEL {value:.6e}")

        @property
        def width(self):
            return self._inst.query_float(f"{self._base}:WIDT?")

        @width.setter
        def width(self, value: float):
            self._inst.write(f"{self._base}:WIDT {value:.6e}")

    class _SweepSource:
        # Add properties for :SWEep commands (DIR, RANG, SPAC, STA)
        def __init__(self, instrument, channel):
            self._inst = instrument
            self._base = f":SOUR{channel}:SWE"
        # ...

    class _ListSource:
         # Add properties/methods for :LIST commands (VOLT, CURR, APP, POIN, STAR)
        def __init__(self, instrument, channel):
            self._inst = instrument
            self._base = f":SOUR{channel}:LIST"
        # ...

class _SenseChannel:
    """Handles :SENSe commands for a specific channel."""
    def __init__(self, instrument, channel):
        self._inst = instrument
        self._channel = channel
        self._base = f":SENS{self._channel}"
        self.current = self._CurrentSense(instrument, channel)
        self.voltage = self._VoltageSense(instrument, channel)
        # Add resistance if needed

    def function(self, funcs):
        """Sets the sense function(s). funcs can be a SenseFunction or list."""
        if isinstance(funcs, SenseFunction):
            funcs = [funcs]
        # Handle the special case of ALL separately if needed, or ensure it's not mixed
        func_str = ",".join([f.value for f in funcs])
        self._inst.write(f"{self._base}:FUNC {func_str}")

    def get_function(self):
        """Gets the currently enabled sense functions."""
        # Note: Querying the function directly isn't standard SCPI
        # You might need to track this in the class or query individual states
        raise NotImplementedError("Querying active sense functions not directly supported by standard SCPI.")

    # --- Nested classes for specific sense types ---
    class _CurrentSense:
        def __init__(self, instrument, channel):
            self._inst = instrument
            self._base = f":SENS{channel}:CURR"

        @property
        def protection(self): # Compliance Limit
            return self._inst.query_float(f"{self._base}:PROT?")

        @protection.setter
        def protection(self, value: float):
            self._inst.write(f"{self._base}:PROT {value:.6e}")

        @property
        def range(self):
            return self._inst.query_float(f"{self._base}:RANG?")

        @range.setter
        def range(self, value: float):
            self._inst.write(f"{self._base}:RANG {value:.6e}")

        @property
        def range_auto(self):
            return self._inst.query_int(f"{self._base}:RANG:AUTO?") == 1

        @range_auto.setter
        def range_auto(self, value: bool):
            self._inst.write(f"{self._base}:RANG:AUTO {'ON' if value else 'OFF'}")

        @property
        def aperture(self): # Integration time
            return self._inst.query_float(f"{self._base}:APER?")

        @aperture.setter
        def aperture(self, value: float):
            self._inst.write(f"{self._base}:APER {value:.6e}")

        # Add NPLC etc. as needed

    class _VoltageSense:
        # Similar structure to _CurrentSense, implement as needed
        def __init__(self, instrument, channel):
            self._inst = instrument
            self._base = f":SENS{channel}:VOLT"
        # Add properties/methods for protection, range, autorange, aperture etc.

class _TriggerChannel:
    """Handles :TRIGger commands for a specific channel."""
    def __init__(self, instrument, channel):
        self._inst = instrument
        self._channel = channel
        self._base = f":TRIG{self._channel}"

    @property
    def source(self):
        src_str = self._inst.query(f"{self._base}:SOUR?")
        return TriggerSource(src_str)

    @source.setter
    def source(self, source: TriggerSource):
        self._inst.write(f"{self._base}:SOUR {source.value}")

    @property
    def count(self):
        return self._inst.query_int(f"{self._base}:COUN?")

    @count.setter
    def count(self, value: int):
        # Add check for INFinity if needed
        self._inst.write(f"{self._base}:COUN {value}")

    @property
    def timer(self): # Interval for TIM source
        return self._inst.query_float(f"{self._base}:TIM?")

    @timer.setter
    def timer(self, value: float):
        self._inst.write(f"{self._base}:TIM {value:.6e}")

    @property
    def transient_delay(self): # Source delay
        return self._inst.query_float(f"{self._base}:TRAN:DEL?")

    @transient_delay.setter
    def transient_delay(self, value: float):
        self._inst.write(f"{self._base}:TRAN:DEL {value:.6e}")

    @property
    def acquire_delay(self): # Measurement delay
        return self._inst.query_float(f"{self._base}:ACQ:DEL?")

    @acquire_delay.setter
    def acquire_delay(self, value: float):
        self._inst.write(f"{self._base}:ACQ:DEL {value:.6e}")

class _FetchChannel:
    """Handles :FETCh commands for a specific channel."""
    def __init__(self, instrument, channel):
        self._inst = instrument
        self._channel = channel
        self._base = f":FETC{self._channel}"

    def array_voltage(self):
        """Fetches voltage array data, returns numpy array."""
        return self._inst.query_floats(f"{self._base}:ARR:VOLT?")

    def array_current(self):
        """Fetches current array data, returns numpy array."""
        return self._inst.query_floats(f"{self._base}:ARR:CURR?")

    # Add array_resistance, array_time, array_status, array_source as needed
    # Add scalar fetches (:SCAL) if needed

class _System:
    """Handles :SYSTem commands (non-channel specific)."""
    def __init__(self, instrument):
        self._inst = instrument # Reference to the main KeysightB2900 instance

    def check_errors(self):
        """Queries the instrument for errors and prints them. Returns list of errors."""
        errors = []
        while True:
            # Use the instrument's query method
            err_string = self._inst.query(':SYST:ERR?')
            err_parts = err_string.split(',')
            try:
                err_code = int(err_parts[0])
            except (ValueError, IndexError):
                print(f"Error parsing error string: {err_string}")
                break # Stop if parsing fails

            if err_code == 0: # No error
                break
            err_msg = ','.join(err_parts[1:]).strip().replace('"', '')
            errors.append(f"Code {err_code}: \"{err_msg}\"")
            if len(errors) > 20: # Safety break
                print("Warning: More than 20 errors reported, stopping check.")
                break
        if errors:
            print("\n--- Instrument Errors Reported ---")
            for error in errors:
                print(error)
            print("---------------------------------\n")
            return errors # Return list of errors found
        else:
            # print("No instrument errors reported.") # Optional: less verbose
            return [] # Return empty list

# --- Main Instrument Class ---
class KeysightB2900:
    """OO wrapper for Keysight B2900 series SMUs."""

    def __init__(self, address: str, timeout: int = 20000):
        """Initialize connection and subsystems."""
        self.address = address
        self._rm = pyvisa.ResourceManager()
        try:
            self.inst = self._rm.open_resource(address)
        except pyvisa.errors.VisaIOError as e:
            print(f"Fatal Error: Could not open instrument at {address}")
            print(f"VISA Error: {e}")
            print("Check connection and address. Exiting.")
            exit() # Exit if connection fails

        self.inst.timeout = timeout
        self.inst.read_termination = '\n'
        self.inst.write_termination = '\n'

        # Identify instrument
        try:
            self._idn = self.inst.query('*IDN?')
            print(f"Connected to: {self._idn.strip()}")
        except pyvisa.errors.VisaIOError as e:
            print(f"Fatal Error: Communication failed after opening {address}.")
            print(f"VISA Error: {e}")
            self.inst.close()
            exit()

        # Create subsystem instances
        self.system = _System(self) # Pass self (main class instance)
        # Create channel-specific handlers
        self.ch1 = self._Channel(self, 1)
        # Add ch2 if your model supports it (e.g., B2902A, B2912A)
        if "B2902" in self._idn or "B2912" in self._idn:
             self.ch2 = self._Channel(self, 2)
        else:
             self.ch2 = None # Or raise an error if trying to access ch2

    def write(self, command: str):
        """Send SCPI command."""
        # print(f"WRT: {command}") # Optional: for debugging
        self.inst.write(command)

    def query(self, command: str) -> str:
        """Send SCPI query and return string response."""
        # print(f"QRY: {command}") # Optional: for debugging
        response = self.inst.query(command)
        # print(f"RES: {response.strip()}") # Optional: for debugging
        return response

    def query_float(self, command: str) -> float:
        """Send SCPI query and return float response."""
        try:
            return float(self.query(command))
        except ValueError:
            print(f"Warning: Could not convert query result to float for command: {command}")
            return float('nan') # Return Not a Number

    def query_int(self, command: str) -> int:
        """Send SCPI query and return integer response."""
        try:
            # Query might return float string e.g. "1.0E+0"
            return int(float(self.query(command)))
        except ValueError:
            print(f"Warning: Could not convert query result to int for command: {command}")
            return -999 # Or some other indicator of failure

    def query_floats(self, command: str) -> np.ndarray:
        """Send SCPI query for array data, return numpy array of floats."""
        data_str = self.query(command)
        try:
            # Handle potential empty string response
            if not data_str.strip():
                print(f"Warning: Received empty data string for command: {command}")
                return np.array([])
            return np.array([float(x) for x in data_str.split(',')])
        except ValueError:
            print(f"Warning: Could not convert query result to float array for command: {command}")
            print(f"Received: {data_str}")
            return np.array([]) # Return empty array

    def reset(self):
        """Send *RST command."""
        self.write('*RST')

    def identify(self):
        """Query *IDN?."""
        return self.query('*IDN?')

    def wait_for_opc(self, opc_timeout_ms: int = None):
        """
        Send *OPC? query and wait for completion.
        Uses instrument timeout by default. Returns True on success, False on timeout/error.
        """
        original_timeout = self.inst.timeout
        if opc_timeout_ms is not None:
            self.inst.timeout = opc_timeout_ms
        try:
            # OPC? returns '1' when complete
            completion = self.query('*OPC?')
            return completion.strip() == '1'
        except pyvisa.errors.VisaIOError as e:
            # Specifically catch timeout errors
            if isinstance(e, pyvisa.errors.VisaIOTimeout):
                print(f"Timeout Error: Operation did not complete within {self.inst.timeout} ms.")
            else:
                print(f"VISA IO Error waiting for OPC: {e}")
            return False # Indicate failure
        finally:
            self.inst.timeout = original_timeout # Restore original timeout

    def check_errors(self):
        """Check and print instrument errors. Returns list of errors."""
        return self.system.check_errors()

    def save_data_csv(self, voltage_data: np.ndarray, current_data: np.ndarray, filename_prefix: str = "b2900_data"):
        """
        Saves voltage and current data arrays to a timestamped CSV file.

        Args:
            voltage_data: NumPy array of voltage measurements.
            current_data: NumPy array of current measurements.
            filename_prefix: Optional prefix for the CSV filename.
        """
        if voltage_data.size == 0 or current_data.size == 0:
            print("Warning: No data provided to save_data_csv. Skipping file save.")
            return
        if voltage_data.size != current_data.size:
            print(f"Warning: Voltage ({voltage_data.size}) and Current ({current_data.size}) data arrays have different lengths. Cannot save CSV.")
            return

        # Generate timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{filename_prefix}_{timestamp}.csv"

        print(f"Saving data to {filename}...")
        try:
            with open(filename, 'w', newline='') as csvfile:
                csvwriter = csv.writer(csvfile)
                # Write Header
                csvwriter.writerow(['Voltage (V)', 'Current (A)'])
                # Write Data Rows
                for v, i in zip(voltage_data, current_data):
                    csvwriter.writerow([f"{v:.6e}", f"{i:.6e}"]) # Save in scientific notation
            print("Data saved successfully.")
        except IOError as e:
            print(f"Error: Could not write to file {filename}. {e}")
        except Exception as e:
            print(f"An unexpected error occurred during CSV writing: {e}")


    def close(self):
        """Close VISA connection."""
        if hasattr(self, 'inst') and self.inst:
            try:
                # Turn off outputs before closing if they exist
                if hasattr(self, 'ch1') and self.ch1:
                    self.ch1.output.off()
                if hasattr(self, 'ch2') and self.ch2:
                    self.ch2.output.off()
            except Exception as e:
                # Log warning but don't prevent closing
                print(f"Warning: Could not turn off output during close: {e}")
            finally:
                self.inst.close()
                self._rm.close()
                print("Instrument connection closed.")

    # --- Context Manager ---
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    # --- Channel Class (Internal) ---
    class _Channel:
        """Represents a single SMU channel."""
        def __init__(self, instrument, channel_num):
            self._instrument = instrument # Reference to the main KeysightB2900 instance
            self.channel = channel_num
            # Instantiate subsystems for this channel
            self.source = _SourceChannel(instrument, channel_num)
            self.sense = _SenseChannel(instrument, channel_num)
            self.trigger = _TriggerChannel(instrument, channel_num)
            self.output = _OutputChannel(instrument, channel_num)
            self.fetch = _FetchChannel(instrument, channel_num)
            # Add others like :CALCulate if needed

        def initiate(self):
            """Send :INIT command for this channel."""
            self._instrument.write(f":INIT (@{self.channel})")

        # Add other channel-specific aggregate methods if desired

