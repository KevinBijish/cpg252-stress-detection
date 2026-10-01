"""Signal preprocessing shared by every loader, so all datasets are treated identically."""
from scipy.signal import butter, sosfiltfilt

HIGHPASS_HZ    = 0.5
HIGHPASS_ORDER = 4


def highpass(x, fs, axis=-1):
    """Zero-phase Butterworth high-pass at HIGHPASS_HZ, applied at the native rate.

    The signal must be continuous: never pass data that spans a sample gap, or the
    discontinuity is smeared into neighbouring samples."""
    sos = butter(HIGHPASS_ORDER, HIGHPASS_HZ, btype="highpass", fs=fs, output="sos")
    return sosfiltfilt(sos, x, axis=axis)
