% Plot the song transition diagnostics exported to transition_data.mat.
% Run this script from the folder containing that file. PNGs go to figures/.

clear;
close all;
load('transition_data.mat');
sr = double(sr);
hop = double(hop);
nfft = double(nfft);
shift = double(shift);
if ~exist('figures', 'dir')
    mkdir('figures');
end

mmss = @(t) sprintf('%d:%02d', floor(t/60), round(mod(t, 60)));
save_png = @(name) print(gcf, fullfile('figures', name), '-dpng', '-r150');
vline = @(x, y, style) line([x x], y, 'LineStyle', style);
notes = cellstr(notes);

%% Metric 1: Tempo
% m1a - Sampling
figure('Visible', 'off');
t = (0:numel(wave)-1)/sr + wave_t0;
subplot(2, 1, 1);
plot(t, wave);
hold on;
vline(0, [-1 1], '-');
xlim([t(1) t(end)]);
ylim([-1 1]);
xlabel(sprintf('Time relative to exit point %s (s)', mmss(tA)));
ylabel('Amplitude');
title(sprintf('Sampling: %s decoded at fs = %d Hz (4 s shown)', songA, sr));
subplot(2, 1, 2);
z = find(t >= 0, 1);
idx = z:z+109;
ts = (idx - z)/sr*1000;
stem(ts, wave(idx));
hold on;
plot(ts, wave(idx), ':');
xlim([0 ts(end)]);
xlabel('Time (ms)');
ylabel('Amplitude');
title(sprintf('110 samples. Frame hop: %d samples (%.1f ms)', hop, 1000*hop/sr));
save_png('m1a_sampling.png');

% m1b - STFT
figure('Visible', 'off');
imagesc(spec_t, spec_f, spec);
axis xy;
hold on;
mx = max(spec(:));
caxis([mx-70 mx]);
cb = colorbar;
ylabel(cb, 'dB');
vline(0, [0 5000], '--');
xlabel(sprintf('Time relative to exit %s (s)', mmss(tA)));
ylabel('Frequency (Hz)');
title(sprintf('Frequency domain: STFT, %d-point Hann window, hop %d (%s, 0-5 kHz)', nfft, hop, ...
    songA));
save_png('m1b_stft.png');

% m1c - Spectral flux + comb-filter beat grid
figure('Visible', 'off');
E = {envA, envA_t, beatsA, downA, songA; envB, envB_t, beatsB, downB, songB};
for k = 1:2
    subplot(2, 1, k);
    area(E{k, 2}, max(E{k, 1}, 0) / max(E{k, 1}));
    hold on;
    beats = E{k, 3};
    for b = beats(:).'
        vline(b, [0 1.05], ':');
    end
    downbeats = E{k, 4};
    for b = downbeats(:).'
        vline(b, [0 1.05], '-');
    end
    xlim([-4 4]);
    ylim([0 1.05]);
    title(E{k, 5});
    ylabel('Onset strength');
    xlabel('Time from cut (s). Dotted = beat, solid = downbeat.');
end
save_png('m1c_flux_beats.png');

% m1d - Fourier tempogram
figure('Visible', 'off');
hold on;
zb = [bpmA*0.92 min(200, bpmA*1.08)];
hA = plot(tempo_bpm, tempo_A);
hB = plot(tempo_bpm, tempo_B);
[~, iA] = max(tempo_A);
[~, iB] = max(tempo_B);
plot(tempo_bpm(iA), tempo_A(iA), 'o');
plot(tempo_bpm(iB), tempo_B(iB), 'o');
vline(zb(1), [0 1.08], ':');
vline(zb(2), [0 1.08], ':');
xlim([60 200]);
ylim([0 1.08]);
xlabel('Tempo (BPM). Dotted lines show the stretch range.');
ylabel('|DFT| (normalized)');
legend([hA hB], {sprintf('%s  %.1f BPM', songA, bpmA), sprintf('%s  %.1f BPM', songB, bpmB)});
title(sprintf( ...
    'Fourier tempogram. Tempo contributes %.2f of %.2f', weights(1)*scores(1), weights(1)));
save_png('m1d_tempogram.png');

%% Metric 2: Key
% m2a - one frame's spectrum with tonal peaks, coloured by pitch class
figure('Visible', 'off');
semilogx(frame_f, frame_mag);
hold on;
scatter(frame_f(frame_pk), frame_mag(frame_pk), [], frame_pc(frame_pk));
cb = colorbar;
ylabel(cb, 'Pitch class index');
caxis([-0.5 11.5]);
[~, ord] = sort(frame_mag(frame_pk), 'descend');
for j = reshape(ord(1:min(8, numel(ord))), 1, [])
    i = frame_pk(j);
    text(frame_f(i), frame_mag(i)+3, notes{frame_pc(i)+1});
end
xlim([65 2100]);
xlabel('Frequency (Hz)');
ylabel('Magnitude (dB)');
title(sprintf('Tonal peaks in %s at %s', songA, mmss(tA)));
save_png('m2a_peaks.png');

% m2b - chromagram (change of basis)
figure('Visible', 'off');
C = {chromA, songA, tA; chromB, songB, tB};
for k = 1:2
    subplot(2, 1, k);
    tc = (0:size(C{k, 1}, 2)-1) * blk_sec;
    imagesc(tc, 1:12, C{k, 1});
    axis xy;
    hold on;
    vline(C{k, 3}, [0.5 12.5], '-');
    set(gca, 'YTick', 1:12, 'YTickLabel', notes);
    ylabel(C{k, 2});
    if k == 1
        title('Chromagram (65-2100 Hz mapped to 12 pitch classes)');
    else
        xlabel('Time (s). Vertical line = cut point.');
    end
end
save_png('m2b_chromagram.png');

% m2c - Krumhansl-Schmuckler key profiles
figure('Visible', 'off');
K = {kcA, songA, keyA; kcB, songB, keyB};
lab = [notes, cellfun(@(s) [lower(s) 'm'], notes, 'UniformOutput', false)];
for k = 1:2
    subplot(2, 1, k);
    v = [K{k, 1}(1, :) K{k, 1}(2, :)];
    [vb, ib] = max(v);
    bar(1:24, v);
    hold on;
    plot(ib, vb, 'o');
    plot([12.5 12.5], [-1 1], ':');
    set(gca, 'XTick', 1:24, 'XTickLabel', lab);
    xlim([0.4 24.6]);
    ylim([-1 1]);
    ylabel('Correlation r');
    title(sprintf('%s: %s (r = %.2f)', K{k, 2}, K{k, 3}, vb));
    xlabel('Key (major on the left, minor on the right)');
end
save_png('m2c_key_profiles.png');

% m2d - circular-shift search
figure('Visible', 'off');
hold on;
sh = -6:5;
sv = sims(mod(sh, 12) + 1);
stem(sh, sv);
pen = sv - 0.03*abs(sh);
in = abs(sh) <= 2;
plot(sh(in), pen(in), 'd');
plot(shift, sims(mod(shift, 12)+1), 'o');
set(gca, 'XTick', sh);
xlim([-6.5 5.5]);
ylim([0 1.05]);
xlabel(sprintf('Semitones %s is shifted (circular rotation of its chroma vector)', songB));
ylabel('Correlation with A');
legend({'Raw correlation', 'Penalized score for shifts within \pm2 semitones', ...
    sprintf('chosen: %+d', shift)});
title(sprintf( ...
    'Chroma shift search. Key contributes %.2f of %.2f', weights(2)*scores(2), weights(2)));
save_png('m2d_shift_search.png');

%% Metric 3: Spectrum / Filters
% m3a - band energy
figure('Visible', 'off');
names = cell(1, numel(bandA));
for k = 1:numel(bandA)
    names{k} = sprintf('%g-%g Hz', band_edges(k), band_edges(k+1));
end
barh(1:numel(bandA), 100*[bandA(:) bandB(:)], 'grouped');
set(gca, 'YTick', 1:numel(bandA), 'YTickLabel', names, 'YDir', 'reverse');
xlabel('Share of total energy (%)');
legend({songA, songB});
title(sprintf( ...
    'Band energy. Bass overlap before filtering: %.0f%%', 100*raw_clash));
save_png('m3a_band_energy.png');

% m3b - magnitude and phase response
figure('Visible', 'off');
subplot(2, 1, 1);
hLP = semilogx(wf, 20*log10(Hl));
hold on;
hHP = semilogx(wf, 20*log10(Hh));
hLPTwice = semilogx(wf, 40*log10(Hl), '--');
hHPTwice = semilogx(wf, 40*log10(Hh), '--');
plot([400 400], [-80 5], ':');
plot([10 sr/2], [-3 -3], ':');
set(gca, 'XScale', 'log');
xlim([10 sr/2]);
ylim([-80 5]);
ylabel('|H(f)| (dB)');
legend([hLP hHP hLPTwice hHPTwice], {'LP, one pass', 'HP, one pass', ...
    'LP, filtfilt', 'HP, filtfilt'});
title('4th-order Butterworth magnitude response at 400 Hz');
subplot(2, 1, 2);
hLP = semilogx(wf, phl*180/pi);
hold on;
hHP = semilogx(wf, phh*180/pi);
hZero = semilogx(wf, 0*wf, '--');
plot([400 400], [-400 400], ':');
set(gca, 'XScale', 'log');
xlim([10 sr/2]);
xlabel('Frequency (Hz)');
ylabel('Phase (degrees)');
legend([hLP hHP hZero], {'LP, one pass', 'HP, one pass', 'Zero-phase filtfilt'});
title('Butterworth phase response');
save_png('m3b_freq_phase_response.png');

% m3c - pole-zero plot
figure('Visible', 'off');
th = linspace(0, 2*pi, 400);
for k = 1:2
    subplot(1, 2, k);
    hold on;
    plot(cos(th), sin(th));
    plot([-1.2 1.2], [0 0], ':');
    plot([0 0], [-1.2 1.2], ':');
    plot(p_lp(:, 1), p_lp(:, 2), 'x');
    plot(z_lp(:, 1), z_lp(:, 2), 'o');
    plot(p_hp(:, 1), p_hp(:, 2), 'x');
    plot(z_hp(:, 1), z_hp(:, 2), 'o');
    axis equal;
    xlabel('Re(z)');
    ylabel('Im(z)');
    if k == 1
        xlim([-1.2 1.2]);
        ylim([-1.2 1.2]);
        title('Butterworth pole-zero plot (x = pole, o = zero)');
        xlabel('Re(z). Low-pass zeros at -1, high-pass zeros at +1.');
    else
        xlim([0.75 1.05]);
        ylim([-0.15 0.15]);
        title(sprintf('Near z = 1. Max pole magnitude = %.4f', ...
            max(hypot(p_lp(:, 1), p_lp(:, 2)))));
    end
end
save_png('m3c_pole_zero.png');

% m3d - impulse and step response
figure('Visible', 'off');
tm = (0:numel(h_lp)-1)/sr*1000;
subplot(1, 2, 1);
plot(tm, h_lp);
xlabel('Time (ms)');
ylabel('h[n]');
title('Low-pass impulse response');
subplot(1, 2, 2);
plot(tm, s_lp);
hold on;
plot(tm, ones(size(tm)), ':');
xlabel('Time (ms)');
ylabel('Output');
title('Low-pass step response');
save_png('m3d_impulse_step.png');

% m3e - bass handoff ramp (convolution) and equal-power gains
figure('Visible', 'off');
subplot(2, 1, 1);
hold on;
plot(ramp_t, stepA, ':');
plot(ramp_t, 1-stepA, ':');
plot(ramp_t, rampA);
plot(ramp_t, 1-rampA);
xlim([0 xf]);
ylim([-0.05 1.05]);
ylabel('Bass gain');
legend({'A bass, hard step', 'B bass, hard step', 'A bass = step * 250 ms boxcar', 'B bass = 1 - A'});
title(sprintf( ...
    'Bass swap at %.1f s using a 250 ms boxcar', xf/2));
subplot(2, 1, 2);
hold on;
u = ramp_t/xf;
plot(ramp_t, cos(pi/2*u));
plot(ramp_t, sin(pi/2*u));
plot(ramp_t, cos(pi/2*u).^2 + sin(pi/2*u).^2, '--');
xlim([0 xf]);
ylim([0 1.1]);
xlabel('Time into crossfade (s)');
ylabel('Gain');
legend({'g_A = cos(\pi t/2)', 'g_B = sin(\pi t/2)', 'g_A^2 + g_B^2 = 1 (constant power)'});
title(sprintf('Equal-power crossfade. Spectrum %.2f/%.2f (overlap %.0f%% to %.1f%%)', ...
    weights(3)*scores(3), weights(3), 100*raw_clash, 100*post_clash));
save_png('m3e_handoff_ramp.png');

%% Metric 4: Energy / Structure
% m4a - framed RMS loudness
figure('Visible', 'off');
R = {rmsA, songA, tA; rmsB, songB, tB};
for k = 1:2
    subplot(2, 1, k);
    tr = (0:numel(R{k, 1})-1)*rms_step;
    area(tr, max(R{k, 1}, -50), -50);
    hold on;
    vline(R{k, 3}, [-50 0], '-');
    xlim([0 tr(end)]);
    ylim([-50 0]);
    ylabel([R{k, 2} ' (dB)']);
    if k == 1
        title(sprintf( ...
            'RMS loudness (2048-sample window, %d-sample hop)', hop));
    else
        xlabel('Time (s)');
    end
end
save_png('m4a_loudness.png');

% m4b - self-similarity matrices
figure('Visible', 'off');
S = {ssmA, tA, songA; ssmB, tB, songB};
for k = 1:2
    subplot(1, 2, k);
    M = S{k, 1};
    n = size(M, 1);
    ts2 = (0:n-1)*blk_sec;
    imagesc(ts2, ts2, M, [-.2 1]);
    axis image;
    hold on;
    plot([S{k, 2} S{k, 2}], [0 ts2(end)], ':');
    plot([0 ts2(end)], [S{k, 2} S{k, 2}], ':');
    xlabel('Time (s)');
    title(sprintf('%s: cosine similarity of every 1 s block pair', S{k, 3}));
end
save_png('m4b_ssm.png');

% m4c - checkerboard kernel
figure('Visible', 'off');
subplot(1, 2, 1);
imagesc(kern, [-1 1]);
axis image;
colorbar;
title('Image processing: 16x16 checkerboard kernel');
subplot(1, 2, 2);
mesh(kern);
zlim([-1 1]);
title('Checkerboard kernel in 3D');
save_png('m4c_kernel.png');

% m4d - novelty curve
figure('Visible', 'off');
N = {nvA, pkA, tA, songA; nvB, pkB, tB, songB};
for k = 1:2
    subplot(2, 1, k);
    tn = (0:numel(N{k, 1})-1)*blk_sec;
    area(tn, N{k, 1});
    hold on;
    plot(tn(N{k, 2}), N{k, 1}(N{k, 2}), 'v');
    vline(N{k, 3}, [0 1.05], '-');
    xlim([0 tn(end)]);
    ylim([0 1.05]);
    ylabel([N{k, 4} ' novelty']);
    if k == 1
        title(sprintf( ...
            'Novelty peaks. Structure contributes %.2f of %.2f', weights(4)*scores(4), weights(4)));
    else
        xlabel('Time (s). Vertical line = cut point.');
    end
end
save_png('m4d_novelty.png');

%% Comparison And Output
% c1 - cross-correlation for beat alignment
figure('Visible', 'off');
plot(xc_lag, xc);
hold on;
[mxc, im] = max(xc);
plot(xc_lag(im), mxc, 'o');
plot([0 0], [min(xc) 1.05], ':');
ylim([min(0, min(xc)) 1.1]);
xlabel(sprintf('Lag applied to %s (ms)', songB));
ylabel('Normalized cross-correlation');
title(sprintf( ...
    'Onset cross-correlation. Best lag: %.0f ms', xc_lag(im)));
save_png('c1_xcorr.png');

% c2 - A x B cross-similarity
figure('Visible', 'off');
tAx = (0:size(X, 1)-1)*blk_sec;
tBx = (0:size(X, 2)-1)*blk_sec;
imagesc(tBx, tAx, X, [-.2 1]);
hold on;
colorbar;
plot(cands(2:end, 2), cands(2:end, 1), 'o');
plot(cands(1, 2), cands(1, 1), 'x');
xlabel([songB ' time (s)']);
ylabel([songA ' time (s)']);
title(sprintf('Cross-similarity. Best cut %s to %s (%.3f)', ...
    mmss(cands(1, 1)), mmss(cands(1, 2)), cands(1, 5)));
save_png('c2_crosssim.png');

% c3 - output spectrogram
figure('Visible', 'off');
nt = size(mix_spec, 2);
nfq = size(mix_spec, 1);
imagesc(linspace(0, xf, nt), linspace(0, 5000, nfq), mix_spec, [.3 1]);
axis xy;
hold on;
uu = linspace(0, 1, 200);
hA = plot(uu*xf, 4800*cos(pi/2*uu));
hB = plot(uu*xf, 4800*sin(pi/2*uu));
plot([0 xf], [400 400], '--');
plot([xf/2 xf/2], [0 5000], '--');
xlabel('Time into crossfade (s)');
ylabel('Frequency (Hz)');
legend([hA hB], {'g_A', 'g_B'});
title(sprintf( ...
    'Rendered %.1f s crossfade. Bass swap at %.1f s', xf, xf/2));
save_png('c3_output.png');

% c4 - weighted score
figure('Visible', 'off');
contrib = weights(:) .* scores(:);
barh([contrib; 1 - sum(contrib)]);
set(gca, 'YTick', 1:5, 'YTickLabel', {'Tempo', 'Key', 'Spectral', 'Energy / structure', 'Unscored'}, ...
    'YDir', 'reverse');
xlim([0 1]);
xlabel('Score contribution');
title(sprintf('Weighted score: %.2f out of 1', total));
save_png('c4_score.png');

disp('Saved 21 figures to ./figures');
