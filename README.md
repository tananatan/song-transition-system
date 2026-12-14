# Song Transition System

This project analyzes two songs, chooses compatible sections, and renders a crossfade between them.

## Architecture

```text
Songs -> analysis.py -> scoring.py -> render.py -> transition audio
                              |
                              └-> export_matlab.py -> data for MATLAB plots
```

- `analysis.py` extracts tempo, key, frequency-band energy, and loudness.
- `scoring.py` scores the songs and selects transition points.
- `render.py` aligns and mixes the selected sections.
- `export_matlab.py` exports analysis data for `transition_dsp_plots.m`.

## Run

Requirements: Python 3.9+ and `ffmpeg` on your PATH. Open a terminal in the project folder.

1. Create and activate a virtual environment and install dependencies:

   **macOS (Terminal):**

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   python -m pip install -r requirements.txt
   ```

   **Windows (Command Prompt):**

   ```cmd
   py -3 -m venv .venv
   .venv\Scripts\activate.bat
   python -m pip install -r requirements.txt
   ```

2. With the virtual environment active, run the included example (song A plays first):

   ```bash
   python run_pipeline.py "The Weeknd - São Paulo (Official Audio).mp3" "Rihanna - We Found Love (Audio) ft. Calvin Harris.mp3" --out results/sao_paulo --name-a "Sao Paulo" --name-b "We Found Love"
   ```

3. Listen to `results/sao_paulo/transition_recommended.mp3`. The scores and transition timing are in `results/sao_paulo/summary.json`.

The included MP3s total about 10.2 MB and were converted from YouTube: [“São Paulo”](https://www.youtube.com/watch?v=2kjolTLZ_Mg&list=RD2kjolTLZ_Mg&start_radio=1) and [“We Found Love”](https://www.youtube.com/watch?v=tg00YEETFzg&list=RDtg00YEETFzg&start_radio=1).
