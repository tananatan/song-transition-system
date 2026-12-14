"""Render beat-aligned song transitions as WAV and MP3 clips."""

import subprocess
import wave

import numpy as np
from scipy import signal
from scipy.ndimage import uniform_filter1d

SR_OUT = 44100
HOP_ALIGN = 441  # 10 ms at the output sample rate
PRE = POST = 16.0  # Seconds of audio on either side of the fade


def decode_stereo(path, filt=None):
    cmd = ['ffmpeg', '-loglevel', 'error', '-i', str(path)]
    if filt:
        cmd.extend(['-af', filt])
    cmd.extend(['-ac', '2', '-ar', str(SR_OUT), '-f', 'f32le', '-'])

    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()


def song_b_filter(stretch, shift):
    """Pitch-shift by resampling, then adjust tempo to reach the planned speed."""
    if not shift:
        return f'atempo={stretch:.6f}'

    pitch_ratio = 2 ** (shift / 12)
    return (
        f'asetrate={int(SR_OUT * pitch_ratio)},'
        f'aresample={SR_OUT},atempo={stretch / pitch_ratio:.6f}'
    )


def onset_44k(y):
    """Compute a centered spectral-flux onset envelope at 10 ms resolution."""
    _, _, spectrum = signal.stft(
        y.mean(1), SR_OUT, nperseg=2048, noverlap=2048 - HOP_ALIGN, boundary=None
    )
    log_magnitude = np.log1p(np.abs(spectrum) * 100)
    envelope = np.r_[0, np.maximum(0, np.diff(log_magnitude, axis=1)).sum(0)]
    return envelope - envelope.mean()


def align_beats(yA, yB, a0, b0_nominal, n, beat_sec):
    """Find B's best start within half a beat using onset cross-correlation."""
    eA = onset_44k(yA[a0:a0 + n])
    half = int(beat_sec / 2 * SR_OUT / HOP_ALIGN)
    lags, vals = [], []

    for lag in range(-half, half + 1):
        b0 = b0_nominal + lag * HOP_ALIGN
        eB = onset_44k(yB[b0:b0 + n])
        m = min(len(eA), len(eB))
        lags.append(lag)
        vals.append(float((eA[:m] * eB[:m]).sum()))

    best = lags[int(np.argmax(vals))]
    curve = np.array(vals) / (np.abs(vals).max() + 1e-12)
    lags_ms = np.array(lags) * HOP_ALIGN / SR_OUT * 1000
    return b0_nominal + best * HOP_ALIGN, lags_ms, curve


def crossfade(segA, segB, bass_swap=True, split_hz=400):
    """Apply an equal-power crossfade with an optional midpoint bass swap."""
    n = len(segA)
    t = np.linspace(0, 1, n)[:, None]
    gA = np.cos(np.pi / 2 * t)
    gB = np.sin(np.pi / 2 * t)
    if not bass_swap:
        return gA * segA + gB * segB

    sos = signal.butter(4, split_hz, 'low', fs=SR_OUT, output='sos')
    lowA = signal.sosfiltfilt(sos, segA, axis=0)
    lowB = signal.sosfiltfilt(sos, segB, axis=0)

    # Smooth the midpoint switch with a 250 ms moving average.
    bassA = uniform_filter1d(
        (t[:, 0] < 0.5).astype(float), int(0.25 * SR_OUT), mode='nearest'
    )[:, None]
    return (
        gA * (segA - lowA + lowA * bassA)
        + gB * (segB - lowB + lowB * (1 - bassA))
    )


def save_clip(path_stem, y, write_wav=True):
    """Normalize and fade the clip edges before writing MP3 and optionally WAV."""
    y = y / np.max(np.abs(y)) * 0.95
    n = len(y)
    samples = np.arange(n)
    fade_in = np.minimum(1, samples / (0.3 * SR_OUT))
    fade_out = np.minimum(1, (n - samples) / (1.5 * SR_OUT))
    env = (fade_in * fade_out)[:, None]
    pcm = (y * env * 32767).astype(np.int16)

    if write_wav:
        wav_path = f'{path_stem}.wav'
        with wave.open(wav_path, 'wb') as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(SR_OUT)
            w.writeframes(pcm.tobytes())
        cmd = ['ffmpeg', '-loglevel', 'error', '-y', '-i', wav_path]
        subprocess.run(cmd + ['-b:a', '192k', f'{path_stem}.mp3'], check=True)
    else:
        cmd = [
            'ffmpeg', '-loglevel', 'error', '-y', '-f', 's16le',
            '-ar', str(SR_OUT), '-ac', '2', '-i', 'pipe:0',
            '-b:a', '192k', f'{path_stem}.mp3',
        ]
        subprocess.run(cmd, input=pcm.tobytes(), check=True)


def mix_spectrogram(mix):
    """Return a normalized 48-by-120 spectrogram of the fade up to 5 kHz."""
    f, _, Z = signal.stft(
        mix.mean(1), SR_OUT, nperseg=4096, noverlap=4096 - 1024, boundary=None
    )
    S = 20 * np.log10(np.abs(Z[f <= 5000]) + 1e-5)
    rows = np.array_split(np.arange(S.shape[0]), 48)
    cols = np.array_split(np.arange(S.shape[1]), 120)
    M = np.array([[S[np.ix_(r, c)].mean() for c in cols] for r in rows])
    lo = np.percentile(M, 5)
    return np.clip((M - lo) / (M.max() - lo), 0, 1)


def render_all(pathA, pathB, plan, out_dir, n_handoffs=3):
    """Render the recommended transition and highest-scoring handoff clips."""
    yA = decode_stereo(pathA)
    yB = decode_stereo(pathB, song_b_filter(plan['stretch'], plan['shift']))
    n = int(plan['xf'] * SR_OUT)
    beat = 60 / plan['bpmA']
    result = dict(handoffs=[])

    def fmt(t):
        minutes, seconds = divmod(round(t), 60)
        return f'{minutes}m{seconds:02d}s'

    for rank, candidate in enumerate(plan['candidates'][:n_handoffs], 1):
        a0 = int(candidate['tA'] * SR_OUT)
        if a0 < PRE * SR_OUT:
            raise RuntimeError(
                'Exit point is too close to the start of song A for the 16 s lead-in'
            )

        b0_nominal = int(candidate['tB'] / plan['stretch'] * SR_OUT)
        b0, lags_ms, curve = align_beats(yA, yB, a0, b0_nominal, n, beat)
        segA = yA[a0:a0 + n]
        segB = yB[b0:b0 + n]
        pre = yA[a0 - int(PRE * SR_OUT):a0]
        post = yB[b0 + n:b0 + n + int(POST * SR_OUT)]

        eq = crossfade(segA, segB, bass_swap=True)
        clip = np.concatenate([pre, eq, post])
        stem = f"handoff_{rank}_exit_{fmt(candidate['tA'])}_enter_{fmt(candidate['tB'])}"
        save_clip(f'{out_dir}/{stem}', clip, write_wav=False)

        lag_ms = float(lags_ms[int(np.argmax(curve))])
        result['handoffs'].append(dict(file=stem + '.mp3', lag_ms=lag_ms, **candidate))

        if rank == 1:
            save_clip(f'{out_dir}/transition_recommended', clip)
            result.update(
                lag_ms=lag_ms,
                xc_lag_ms=lags_ms,
                xc=curve,
                mix_spec=mix_spectrogram(eq),
                clip_len=(len(pre) + n + len(post)) / SR_OUT,
            )

    return result
