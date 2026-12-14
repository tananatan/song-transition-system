import subprocess
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

import numpy as np

import render


class RenderOutputTests(unittest.TestCase):
    def test_three_handoffs_and_recommended_formats(self):
        samples = np.arange(2 * render.SR_OUT)
        tone = 0.2 * np.sin(2 * np.pi * 440 * samples / render.SR_OUT)
        stereo = np.column_stack((tone, tone))
        candidates = [
            dict(tA=t, tB=t, score=1 - t, key=0.5, energy=0.5)
            for t in (0.3, 0.5, 0.7)
        ]
        plan = dict(
            stretch=1.0, shift=0, xf=0.2, bpmA=120, candidates=candidates
        )

        def align(_a, _b, _a0, b0, _n, _beat):
            return b0, np.array([0.0]), np.array([1.0])

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            with (
                patch.object(render, 'PRE', 0.1),
                patch.object(render, 'POST', 0.1),
                patch.object(render, 'decode_stereo', return_value=stereo),
                patch.object(render, 'align_beats', side_effect=align),
                patch.object(render, 'mix_spectrogram', return_value=np.zeros((1, 1))),
            ):
                result = render.render_all('a.mp3', 'b.mp3', plan, output)

            handoffs = [handoff['file'] for handoff in result['handoffs']]
            self.assertEqual(len(handoffs), 3)
            self.assertEqual(
                {p.name for p in output.iterdir()},
                set(handoffs) | {'transition_recommended.mp3', 'transition_recommended.wav'},
            )
            with wave.open(str(output / 'transition_recommended.wav'), 'rb') as wav:
                self.assertEqual(wav.getnchannels(), 2)
                self.assertEqual(wav.getframerate(), render.SR_OUT)
                self.assertGreater(wav.getnframes(), 0)

            def decode(name):
                return subprocess.run(
                    ['ffmpeg', '-v', 'error', '-i', str(output / name),
                     '-f', 's16le', '-'],
                    capture_output=True,
                    check=True,
                ).stdout

            self.assertEqual(decode(handoffs[0]), decode('transition_recommended.mp3'))


if __name__ == '__main__':
    unittest.main()
