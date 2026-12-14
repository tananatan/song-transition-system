#!/usr/bin/env python3
"""Analyze two songs, render transitions, and export data for MATLAB.

Usage: python run_pipeline.py SONG_A SONG_B [--out DIR] [--plots]

The output folder contains summary.json, the recommended transition,
the top three handoff clips, and the MATLAB data and plot script.
Use --plots to generate figures with MATLAB or Octave.
"""

import argparse
import json
import shutil
import subprocess
from pathlib import Path

from analysis import analyze_song
from export_matlab import export_mat
from render import PRE, render_all
from scoring import plan_transition

HERE = Path(__file__).resolve().parent


def mmss(t):
    return f'{int(t // 60)}:{int(round(t % 60)):02d}'


def mmss1(t):
    return f'{int(t // 60)}:{t % 60:04.1f}'


def fade_timeline(tA, tB, xf, stretch):
    """Report fade times in the output clip and in both original songs."""
    # Each second of the fade covers stretch seconds in the original song B.
    return dict(
        clip=dict(
            fade_start=mmss1(PRE),
            bass_swap=mmss1(PRE + xf / 2),
            fade_end=mmss1(PRE + xf),
            clip_length=mmss1(2 * PRE + xf),
        ),
        song_a=dict(
            fade_start=mmss1(tA),
            bass_swap=mmss1(tA + xf / 2),
            gone=mmss1(tA + xf),
        ),
        song_b=dict(
            starts=mmss1(tB),
            bass_swap=mmss1(tB + xf / 2 * stretch),
            full_volume=mmss1(tB + xf * stretch),
        ),
    )


def main():
    parser = argparse.ArgumentParser(
        description='Score two songs and build the transition between them.'
    )
    parser.add_argument('song_a', help='first song (plays first)')
    parser.add_argument('song_b', help='second song (comes in)')
    parser.add_argument('--out', default='results', help='output folder (default: results)')
    parser.add_argument('--name-a', help='display name for song A (default: file name)')
    parser.add_argument('--name-b', help='display name for song B (default: file name)')
    parser.add_argument(
        '--plots', action='store_true', help='also run the MATLAB/Octave plot script'
    )
    args = parser.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    name_a = args.name_a or Path(args.song_a).stem
    name_b = args.name_b or Path(args.song_b).stem

    print('1/4 Listening: analyzing both songs ...')
    A = analyze_song(args.song_a)
    B = analyze_song(args.song_b)

    print('2/4 Planning: scoring the four metrics and searching exit/entry pairs ...')
    plan = plan_transition(A, B)

    print('3/4 Mixing: rendering the transition clips ...')
    rend = render_all(args.song_a, args.song_b, plan, out)

    print('4/4 Exporting data for MATLAB ...')
    export_mat(A, B, plan, rend, name_a, name_b, out / 'transition_data.mat')
    shutil.copy(HERE / 'transition_dsp_plots.m', out / 'transition_dsp_plots.m')

    scores = plan['scores']
    weights = plan['weights']
    points = {metric: weight * scores[metric] for metric, weight in weights.items()}
    summary = dict(
        song_a=name_a,
        song_b=name_b,
        total=round(plan['total'], 3),
        mode=plan['mode'],
        scores={metric: round(score, 3) for metric, score in scores.items()},
        points={metric: round(value, 3) for metric, value in points.items()},
        tempo=dict(
            bpm_a=plan['bpmA'],
            bpm_b=plan['bpmB'],
            gap_pct=round(plan['gap'] * 100, 2),
            stretch_b_pct=round((plan['stretch'] - 1) * 100, 2),
        ),
        key=dict(
            key_a=plan['keyA'],
            key_b=plan['keyB'],
            camelot=[plan['camA'], plan['camB']],
            confidence=[round(c, 2) for c in plan['keyconf']],
            shared_notes=plan['shared'],
            pitch_shift_b_semitones=plan['shift'],
            correlation_by_shift=[round(x, 3) for x in plan['sims']],
        ),
        spectrum=dict(
            bass_overlap_pct=round(plan['raw_clash'] * 100, 1),
            after_swap_pct=round(plan['post_clash'] * 100, 2),
        ),
        cut=dict(
            exit_a=mmss(plan['tA']),
            enter_b=mmss(plan['tB']),
            crossfade_s=plan['xf'],
            bass_swap_at_s=round(plan['xf'] / 2, 2),
            beat_offset_ms=rend['lag_ms'],
        ),
        top_candidates=[
            dict(
                exit_a=mmss(candidate['tA']),
                enter_b=mmss(candidate['tB']),
                score=round(candidate['score'], 3),
                key=round(candidate['key'], 3),
                energy=round(candidate['energy'], 3),
            )
            for candidate in plan['candidates'][:6]
        ],
        fade_timeline=fade_timeline(plan['tA'], plan['tB'], plan['xf'], plan['stretch']),
        top3=[
            dict(
                rank=rank,
                file=handoff['file'],
                score=round(handoff['score'], 3),
                exit_a=mmss(handoff['tA']),
                enter_b=mmss(handoff['tB']),
                **fade_timeline(handoff['tA'], handoff['tB'], plan['xf'], plan['stretch']),
            )
            for rank, handoff in enumerate(rend['handoffs'], 1)
        ],
        sections_a=plan['sectionsA'],
        sections_b=plan['sectionsB'],
    )
    (out / 'summary.json').write_text(json.dumps(summary, indent=2, ensure_ascii=False))

    print(
        f"\n{name_a} -> {name_b}: score {plan['total']:.2f} / 1.00  ({plan['mode']} mode)"
    )
    print(
        f"  tempo  {plan['bpmA']:.1f} vs {plan['bpmB']:.1f} BPM, "
        f"B stretched {summary['tempo']['stretch_b_pct']:+.2f}%   +{points['tempo']:.2f}"
    )
    print(
        f"  key    {plan['keyA']} vs {plan['keyB']}, "
        f"B shifted {plan['shift']:+d} st   +{points['key']:.2f}"
    )
    print(
        f"  spec   bass overlap {plan['raw_clash'] * 100:.0f}% -> "
        f"{plan['post_clash'] * 100:.1f}% after swap   +{points['spec']:.2f}"
    )
    print(
        f"  energy exit {mmss(plan['tA'])} -> enter {mmss(plan['tB'])}"
        f"   +{points['energy']:.2f}"
    )
    print(
        f"  fade   {plan['xf']} s, bass swap at {plan['xf'] / 2:.1f} s, "
        f"beat offset {rend['lag_ms']:.0f} ms"
    )

    timeline = summary['fade_timeline']
    clip = timeline['clip']
    song_a = timeline['song_a']
    song_b = timeline['song_b']
    print('\nWhen the fade happens')
    print(
        f"  in each clip   fade starts {clip['fade_start']}, bass swap {clip['bass_swap']}, "
        f"fade ends {clip['fade_end']} (clip is {clip['clip_length']} long)"
    )
    print(
        f"  in {name_a:<12s} fades out from {song_a['fade_start']} to {song_a['gone']} "
        f"(bass leaves at {song_a['bass_swap']})"
    )
    print(
        f"  in {name_b:<12s} fades in  from {song_b['starts']} to {song_b['full_volume']} "
        f"(bass arrives at {song_b['bass_swap']})"
    )

    print(f"\nTop {len(summary['top3'])} pairs (handoff clips, same fade)")
    for handoff in summary['top3']:
        clip = handoff['clip']
        print(f"  #{handoff['rank']} score {handoff['score']:.3f}  {handoff['file']}")
        print(
            f"       clip:  fade {clip['fade_start']}-{clip['fade_end']}, "
            f"bass swap {clip['bass_swap']}"
        )
        print(
            f"       {name_a}: fades out {handoff['song_a']['fade_start']}-"
            f"{handoff['song_a']['gone']}   {name_b}: fades in "
            f"{handoff['song_b']['starts']}-{handoff['song_b']['full_volume']}"
        )
    print(f'\n  files  {out.resolve()}')

    if args.plots:
        run = None
        if shutil.which('matlab'):
            run = ['matlab', '-batch', 'transition_dsp_plots']
        elif shutil.which('octave'):
            run = ['octave', '--no-gui', '--eval', "run('transition_dsp_plots.m')"]

        if run:
            print('Running the plot script ...')
            subprocess.run(run, cwd=out, check=False)
        else:
            print(
                'MATLAB/Octave not found: open the output folder in MATLAB '
                'and run transition_dsp_plots'
            )


if __name__ == '__main__':
    main()
