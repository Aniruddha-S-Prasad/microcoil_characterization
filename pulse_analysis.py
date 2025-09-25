import numpy as np
import matplotlib.pyplot as plt
from scipy.ndimage import gaussian_filter1d

def find_pulse_amplitude(voltage_data: np.ndarray, bins: int = 300) -> float:
    """
    Analyzes a waveform's voltage data to find the amplitude of its primary pulse.

    This function uses a histogram method to find the two most common voltage levels
    in the signal, which correspond to the baseline and the pulse amplitude. It is
    robust against ringing, overshoot, and noise.

    Args:
        voltage_data (np.ndarray): A 1D NumPy array containing the voltage
                                   measurements of the waveform.
        bins (int, optional): The number of bins to use for the histogram.
                              Defaults to 300.

    Returns:
        float: The estimated pulse amplitude. Returns None if a second peak
               (amplitude) cannot be reliably found.
    """
    if not isinstance(voltage_data, np.ndarray) or voltage_data.ndim != 1:
        raise TypeError("Input 'voltage_data' must be a 1D NumPy array.")

    if voltage_data.size < 10: # Not enough data to be meaningful
        return None

    # 1. Create a histogram of the voltage data.
    counts, bin_edges = np.histogram(voltage_data, bins=bins)
    bin_centers = (bin_edges[:-1] + bin_edges[1:]) / 2

    # 2. Find the primary peak (usually the baseline at 0V).
    baseline_peak_index = np.argmax(counts)

    # 3. Temporarily ignore the region around the baseline peak to find the second peak.
    counts_copy = np.copy(counts)
    
    # Define an ignore window around the baseline based on voltage range
    voltage_range = np.max(voltage_data) - np.min(voltage_data)
    if voltage_range == 0: # Handle flat signal
        return voltage_data[0]
        
    ignore_width_fraction = 0.25 # Ignore 25% of the total voltage range around the peak
    ignore_width = ignore_width_fraction * voltage_range
    bin_width = bin_centers[1] - bin_centers[0]
    
    ignore_window_bins = int(ignore_width / bin_width)
    
    start_ignore = max(0, baseline_peak_index - ignore_window_bins)
    end_ignore = min(len(counts), baseline_peak_index + ignore_window_bins)
    
    counts_copy[start_ignore:end_ignore] = 0

    # 4. The index of the new maximum corresponds to the pulse amplitude.
    # Check if any significant peak is left
    if np.max(counts_copy) < (0.05 * np.max(counts)): # If second peak is less than 5% of main peak
         print("Warning: Could not find a distinct second peak for the pulse amplitude.")
         return -1.0

    amplitude_peak_index = np.argmax(counts_copy)
    estimated_amplitude = bin_centers[amplitude_peak_index]

    return estimated_amplitude


# --- Example Usage ---
if __name__ == "__main__":
    # 1. Generate a realistic test waveform (same as before)
    fs = 10e9
    ts = 1 / fs
    t = np.arange(0, 400e-9, ts)
    v_max = 1.0

    # Create the ideal pulse shape
    ideal_pulse = np.zeros_like(t)
    ideal_pulse[(t >= 100e-9) & (t < 200e-9)] = v_max
    filtered_pulse = gaussian_filter1d(ideal_pulse, sigma=((20e-9 / ts) / 4))

    # Add ringing and undershoot
    pos_ringing = 0.3*v_max * np.sin(2*np.pi*20e6*(t-100e-9)) * np.exp(-2.5e7*(t-100e-9))
    neg_ringing = -0.1*v_max * np.sin(2*np.pi*80e6*(t-200e-9)) * np.exp(-9e7*(t-200e-9))
    pos_ringing[t < 100e-9] = 0
    neg_ringing[t < 200e-9] = 0
    true_analog_voltage = filtered_pulse + pos_ringing + neg_ringing

    # Add noise based on 40mV LSB (8-bit, 10V ADC)
    lsb_voltage = 0.040
    gaussian_noise = (0.5 * lsb_voltage) * np.random.randn(len(t))
    noisy_analog_voltage = true_analog_voltage + gaussian_noise
    quantized_levels = np.round(np.clip(noisy_analog_voltage, 0, 10) / lsb_voltage)
    final_voltage = quantized_levels * lsb_voltage

    # This is the final data array, as described in your problem
    waveform_data = np.vstack((t, final_voltage)).T

    # 2. Extract the data and call the function
    # Your timedata is in the first column, voltages in the second
    time_data = waveform_data[:, 0]
    voltage_data = waveform_data[:, 1]
    
    # *** Call the new function to get the amplitude ***
    estimated_amp = find_pulse_amplitude(voltage_data)

    # 3. Print and plot the results
    print(f"The 'true' analog amplitude was: {v_max:.4f} V")
    if estimated_amp is not None:
        print(f"The estimated amplitude from the function is: {estimated_amp:.4f} V")

        # Visualize the result
        plt.figure(figsize=(10, 6))
        plt.plot(time_data * 1e9, voltage_data, label='Measured Waveform', color='dodgerblue')
        plt.axhline(estimated_amp, color='r', linestyle='--', label=f'Estimated Amplitude: {estimated_amp:.2f} V')
        plt.title("Waveform Analysis Result")
        plt.xlabel("Time (ns)")
        plt.ylabel("Voltage (V)")
        plt.legend()
        plt.grid(True)
        plt.show()