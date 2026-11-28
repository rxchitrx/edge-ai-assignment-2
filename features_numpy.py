"""
features_numpy.py -- Python reference implementation of FeaturePipeline
Follows Section 5 of README exactly:
  1. Windowing: Hanning window (np.hanning(win))
  2. Zero-padding to nfft, real FFT
  3. Power spectrum: |X[k]|^2 / nfft
  4. HTK Mel filterbank: 20 Hz to fs/2 with 40 triangular filters
  5. Log-Mel: 10 * log10(max(val, 1e-10))
  6. Optional MFCC: Orthonormal DCT-II
"""
import numpy as np


def hz_to_mel(f):
    return 2595.0 * np.log10(1.0 + f / 700.0)


def mel_to_hz(m):
    return 700.0 * (10.0 ** (m / 2595.0) - 1.0)


def build_mel_filterbank(fs: int, nfft: int, mels: int):
    nb = nfft // 2 + 1
    m0 = hz_to_mel(20.0)
    m1 = hz_to_mel(fs / 2.0)
    m_pts = np.linspace(m0, m1, mels + 2)
    edge = mel_to_hz(m_pts)

    f_bins = np.arange(nb) * fs / nfft
    W = np.zeros((mels, nb), dtype=np.float32)

    for m in range(mels):
        lo, ce, hi = edge[m], edge[m + 1], edge[m + 2]
        # rising edge
        mask1 = (f_bins > lo) & (f_bins <= ce)
        W[m, mask1] = (f_bins[mask1] - lo) / (ce - lo)
        # falling edge
        mask2 = (f_bins > ce) & (f_bins < hi)
        W[m, mask2] = (hi - f_bins[mask2]) / (hi - ce)

    return W


def build_dct_matrix(mfcc: int, mels: int):
    D = np.zeros((mfcc, mels), dtype=np.float32)
    for q in range(mfcc):
        scale = np.sqrt(1.0 / mels) if q == 0 else np.sqrt(2.0 / mels)
        for m in range(mels):
            D[q, m] = scale * np.cos(np.pi * q * (2 * m + 1) / (2.0 * mels))
    return D


def extract_features_frame(frame: np.ndarray, fs=16000, win=480, hop=320, nfft=512, mels=40, mfcc=0,
                           W_mel=None, D_dct=None):
    """Compute features for a single frame of `win` audio samples."""
    if W_mel is None:
        W_mel = build_mel_filterbank(fs, nfft, mels)
    if mfcc > 0 and D_dct is None:
        D_dct = build_dct_matrix(mfcc, mels)

    # 1. Hanning window
    w = 0.5 - 0.5 * np.cos(2.0 * np.pi * np.arange(win) / (win - 1))
    x_win = frame * w

    # 2. Zero-pad to nfft
    x_pad = np.zeros(nfft, dtype=np.float32)
    x_pad[:win] = x_win

    # 3. FFT & Power spectrum
    X = np.fft.rfft(x_pad)
    pw = (np.real(X) ** 2 + np.imag(X) ** 2) / nfft

    # 4. Mel bands
    mel_energies = np.dot(W_mel, pw)

    # 5. Log
    log_mel = 10.0 * np.log10(np.maximum(mel_energies, 1e-10))

    # 6. MFCC (optional)
    if mfcc > 0:
        return np.dot(D_dct, log_mel)
    return log_mel


def extract_features(x: np.ndarray, fs=16000, win=480, hop=320, nfft=512, mels=40, mfcc=0):
    """Compute features for full 1D audio array x."""
    n_samples = len(x)
    n_frames = (n_samples - win) // hop + 1
    if n_frames <= 0:
        return np.empty((0, mfcc if mfcc else mels), dtype=np.float32)

    W_mel = build_mel_filterbank(fs, nfft, mels)
    D_dct = build_dct_matrix(mfcc, mels) if mfcc > 0 else None

    out = np.zeros((n_frames, mfcc if mfcc else mels), dtype=np.float32)
    for k in range(n_frames):
        start = k * hop
        frame = x[start:start + win]
        out[k] = extract_features_frame(frame, fs=fs, win=win, hop=hop, nfft=nfft,
                                       mels=mels, mfcc=mfcc, W_mel=W_mel, D_dct=D_dct)
    return out
