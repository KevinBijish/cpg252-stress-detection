"""Signal preprocessing shared by every loader, so all datasets are treated identically."""
from scipy.signal import butter, sosfiltfilt

HIGHPASS_HZ    = 0.5
HIGHPASS_ORDER = 4

# Window geometry for every dataset (CLAUDE.md interface contract). 25 s fits SAM 40's
# 25 s trials exactly and divides our own 75 s rating interval into three windows.
WIN_S  = 25.0             # window length, seconds -> 5000 samples at 200 Hz
STEP_S = 12.5             # 50% overlap


def win_samples(fs):
    """(window, step) in samples at rate fs; both must be whole numbers."""
    w, s = WIN_S * fs, STEP_S * fs
    assert w == int(w) and s == int(s), f"window/step not whole samples at {fs} Hz"
    return int(w), int(s)


def highpass(x, fs, axis=-1):
    """Zero-phase Butterworth high-pass at HIGHPASS_HZ, applied at the native rate.

    The signal must be continuous: never pass data that spans a sample gap, or the
    discontinuity is smeared into neighbouring samples."""
    sos = butter(HIGHPASS_ORDER, HIGHPASS_HZ, btype="highpass", fs=fs, output="sos")
    return sosfiltfilt(sos, x, axis=axis)
