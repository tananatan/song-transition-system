"""Extract tempo, key, spectral, and loudness features from one song."""

import subprocess

import numpy as np
from scipy import signal

SR = 22050
HOP = 512
NFFT = 4096
FPS = SR / HOP

NOTE = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']

# Krumhansl-Schmuckler key profiles, starting at the tonic.
KMAJ = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
KMIN = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
BAND_EDGES = [20, 60, 120, 250, 500, 1000, 2000, 4000, 8000]

CAMELOT = {
    ('B', 'major'): '1B',
    ('F#', 'major'): '2B',
    ('C#', 'major'): '3B',
    ('G#', 'major'): '4B',
    ('D#', 'major'): '5B',
    ('A#', 'major'): '6B',
    ('F', 'major'): '7B',
    ('C', 'major'): '8B',
    ('G', 'major'): '9B',
    ('D', 'major'): '10B',
    ('A', 'major'): '11B',
    ('E', 'major'): '12B',
    ('G#', 'minor'): '1A',
    ('D#', 'minor'): '2A',
    ('A#', 'minor'): '3A',
    ('F', 'minor'): '4A',
    ('C', 'minor'): '5A',
    ('G', 'minor'): '6A',
    ('D', 'minor'): '7A',
    ('A', 'minor'): '8A',
    ('E', 'minor'): '9A',
    ('B', 'minor'): '10A',
    ('F#', 'minor'): '11A',
    ('C#', 'minor'): '12A',
}


def load_mono(path):
    cmd = [
        'ffmpeg', '-loglevel', 'error', '-i', str(path),
        '-ac', '1', '-ar', str(SR), '-f', 's16le', '-',
    ]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768


def stft_mag(y):
    f, _, spectrum = signal.stft(
        y, SR, nperseg=NFFT, noverlap=NFFT - HOP, boundary=None
    )
    return f, np.abs(spectrum).astype(np.float32)


def onset_envelope(S):
    """Measure positive changes in the log spectrum and remove the local baseline."""
    log_magnitude = np.log1p(S * 100)
    flux = np.maximum(0, np.diff(log_magnitude, axis=1)).sum(0)
    flux = np.r_[0, flux]
    flux = np.maximum(flux - signal.medfilt(flux, 31), 0)
    return flux / (flux.max() + 1e-9)


def kick_envelope(f, S):
    """Measure low-frequency onsets for downbeat tracking."""
    log_bass = np.log1p(S[(f >= 30) & (f <= 150)] * 100)
    flux = np.maximum(0, np.diff(log_bass, axis=1)).sum(0)
    return np.r_[0, flux]


def tempogram(env, lo=60, hi=200):
    """Score each tempo using the onset spectrum and its second harmonic."""
    e = env - env.mean()
    n = np.arange(len(e)) / FPS
    w = np.hanning(len(e))
    bpms = np.arange(lo, hi + 0.01, 0.25)

    def magnitude(bpm):
        return np.abs((e * w * np.exp(-2j * np.pi * bpm / 60 * n)).sum())

    strength = np.array([magnitude(b) + 0.5 * magnitude(2 * b) for b in bpms])
    return bpms, strength / strength.max()


def beat_grid(env, kick_env, bpm, dur):
    """Fit the beat phase to the onset envelope and use kick onsets for downbeats."""
    p = 60 / bpm * FPS
    offs = np.arange(0, p, 0.25)
    k = np.arange(int((len(env) - p) / p))
    score = [
        np.interp(o + k * p, np.arange(len(env)), env).sum()
        for o in offs
    ]
    phase = offs[int(np.argmax(score))] / FPS
    beats = phase + np.arange(int((dur - phase) / (60 / bpm))) * 60 / bpm
    kick = [
        np.interp(beats[i::4] * FPS, np.arange(len(kick_env)), kick_env).sum()
        for i in range(4)
    ]
    return beats, beats[int(np.argmax(kick))::4]


def chroma(f, S):
    """Fold tonal peaks into twelve pitch classes."""
    m = (f >= 65) & (f <= 2100)
    pc = np.round(12 * np.log2(f[m] / 440) + 69).astype(int) % 12
    P = S[m] ** 2
    peaks = (
        (P > np.roll(P, 1, 0))
        & (P > np.roll(P, -1, 0))
        & (P > 4 * signal.medfilt2d(P, (15, 1)))
    )
    P = P * peaks
    C = np.zeros((12, S.shape[1]), np.float32)
    for i in range(12):
        C[i] = P[pc == i].sum(0)

    C = np.sqrt(C)
    return C / (C.max(0, keepdims=True) + 1e-9)


def key_profile_correlations(mean_chroma):
    """Return one row of correlations per mode, with C through B as columns."""
    return np.array([
        [np.corrcoef(mean_chroma, np.roll(profile, root))[0, 1] for root in range(12)]
        for profile in (KMAJ, KMIN)
    ])


def key_name(mean_chroma):
    """Return the best key's correlation, display name, root index, and mode."""
    best = (-2, '')
    for r in range(12):
        for prof, q in ((KMAJ, 'major'), (KMIN, 'minor')):
            c = np.corrcoef(mean_chroma, np.roll(prof, r))[0, 1]
            if c > best[0]:
                best = (c, f'{NOTE[r]} {q}', r, q)
    return best


def band_energy(f, S):
    """Average STFT power within each frequency band for every frame."""
    return np.array([
        (S[(f >= lo) & (f < hi)] ** 2).mean(0)
        for lo, hi in zip(BAND_EDGES[:-1], BAND_EDGES[1:])
    ])


def rms_loudness(y):
    frames = np.lib.stride_tricks.sliding_window_view(y, 2048)[::HOP]
    return np.sqrt((frames ** 2).mean(1))


def to_db(x):
    return 20 * np.log10(x + 1e-4)


def analyze_song(path):
    y = load_mono(path)
    dur = len(y) / SR
    f, S = stft_mag(y)

    env = onset_envelope(S)
    kick = kick_envelope(f, S)
    bpms, strength = tempogram(env)
    bpm = float(bpms[np.argmax(strength)])

    C = chroma(f, S)
    mc = C.mean(1)
    kconf, kname, kroot, kq = key_name(mc)

    B = band_energy(f, S)
    Blog = np.log1p(B * 1e3)
    Blog /= Blog.max(1, keepdims=True) + 1e-9

    return dict(
        path=str(path),
        y=y,
        dur=dur,
        f=f,
        S=S,
        env=env,
        kick=kick,
        tempo_bpms=bpms,
        tempo_strength=strength,
        bpm=bpm,
        C=C,
        mean_chroma_raw=mc,
        mean_chroma=mc / np.linalg.norm(mc),
        key=kname,
        keyroot=kroot,
        keyq=kq,
        keyconf=float(kconf),
        bands=B,
        features=np.vstack([C, Blog]),
        rms=rms_loudness(y),
    )
