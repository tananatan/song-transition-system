# Song Transition System

**EECS 351 · Group 7**

- Aaron Chen
- Tashina Lake
- Kendall Brianne Marbury
- Jeffrey Zou

This project analyzes two songs, chooses compatible sections, and renders a crossfade between them. It uses DSP tools including short-time Fourier transforms, beat detection, chroma analysis, cross-correlation, and filtering to compare and align the songs.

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

## Quick demo

From the project folder, run:

```bash
python demo.py
```

The demo displays a previous run for **São Paulo → We Found Love**, including the transition score, tempo and key comparisons, fade timing, and the top three handoff choices. 

To explore the example further:

- Open [`results/sao_paulo/`](results/sao_paulo/) and play the three `handoff_*.mp3` files to hear the top transitions.
- Open [`results/sao_paulo/figures/`](results/sao_paulo/figures/) to see the MATLAB plots, including tempo, key, and crossfade visualizations.
- Open [`example_output/sao_paulo_summary.json`](example_output/sao_paulo_summary.json) for the saved scores and transition points.

Follow the steps below to generate fresh audio and data.

## Run

Requirements: Python 3.9+ and `ffmpeg` on your PATH. Open a terminal in the project folder.

1. Create and activate a virtual environment and install dependencies:

   **macOS / Linux (Terminal):**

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

2. With the virtual environment active, run the included example using `run_pipeline.py` (song A plays first):

   ```bash
   python run_pipeline.py "The Weeknd - São Paulo (Official Audio).mp3" "Rihanna - We Found Love (Audio) ft. Calvin Harris.mp3" --out results/sao_paulo --name-a "Sao Paulo" --name-b "We Found Love"
   ```

3. Listen to `results/sao_paulo/transition_recommended.mp3`. The scores and transition timing are in `results/sao_paulo/summary.json`.

The output includes the recommended transition as MP3 and WAV, plus three handoff MP3s. Handoff 1 is the same transition as the recommendation. Existing files in the output folder are not removed; choose a new `--out` folder to avoid seeing files from earlier runs.

For a quick look without running the pipeline, open the included example output: [`example_output/sao_paulo_summary.json`](example_output/sao_paulo_summary.json) (about 3.4 KB). It contains an example score, song features, and transition points.

## MATLAB plots

After running the Python pipeline:

- **MATLAB app:** Open MATLAB and navigate to `results/sao_paulo/` in the Current Folder panel.
- **MATLAB Online:** Open [MATLAB Online](https://matlab.mathworks.com/) and upload `transition_data.mat` and `transition_dsp_plots.m` from `results/sao_paulo/` into the same folder. Open that folder.

In the MATLAB Command Window, run:

```matlab
transition_dsp_plots
```

The PNG plots are saved in the `figures` folder in MATLAB's current directory.

The two included full MP3 inputs total about 10.2 MB. They were converted from YouTube: [“São Paulo”](https://www.youtube.com/watch?v=2kjolTLZ_Mg&list=RD2kjolTLZ_Mg&start_radio=1) and [“We Found Love”](https://www.youtube.com/watch?v=tg00YEETFzg&list=RDtg00YEETFzg&start_radio=1).
