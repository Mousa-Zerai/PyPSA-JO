# Installation (Mac, Apple Silicon)

Tested on macOS 26 on an Apple Silicon Mac. Linux works the same way with the
Linux lock file. Allow about an hour, most of it downloads.

## What you need

- **At least 30 GB free disk space** (environment, OpenStreetMap and weather data).
- **Conda** (Anaconda or Miniforge).
- **git**, and optionally the GitHub CLI (`conda install -n base -c conda-forge gh`).
- A free **Copernicus CDS account**, to download ERA5 weather data.

## 1. Get both repositories, side by side

```bash
mkdir -p ~/Developer && cd ~/Developer
git clone https://github.com/Mousa-Zerai/PyPSA-JO.git pypsa-jo
git clone https://github.com/pypsa-meets-earth/pypsa-earth.git
```

```
~/Developer/
├── pypsa-jo/       this model (MIT)
└── pypsa-earth/    PyPSA-Earth, never edited (AGPL-3.0)
```

PyPSA-JO was built with PyPSA-Earth commit `ff6729b` (3 Dec 2026). To get the
same version: `cd pypsa-earth && git checkout ff6729b`.

## 2. Create the environment

```bash
cd ~/Developer/pypsa-earth
conda env create -f envs/osx-arm64.lock.yaml     # 10-30 minutes
conda activate pypsa-earth
conda install -c conda-forge openjdk -y          # Java, needed to match power plants
conda deactivate && conda activate pypsa-earth
python -c "import pypsa, highspy; print(pypsa.__version__)"
```

## 3. Point PyPSA-Earth at the Jordan configuration

```bash
cd ~/Developer/pypsa-earth
ln -s ~/Developer/pypsa-jo/config/config.jordan.yaml config.yaml
```

## 4. Weather data (Copernicus CDS key)

1. Create an account at <https://cds.climate.copernicus.eu>.
2. Open the "ERA5 hourly data on single levels" dataset page and accept its
   licence (downloads fail until you do).
3. Put your key in `~/.cdsapirc`:

    ```
    url: https://cds.climate.copernicus.eu/api
    key: YOUR-PERSONAL-KEY
    ```

4. **Never commit this file.** It is in `.gitignore`.

The first run builds a Jordan-only weather file (about 100 MB) in about
15 minutes. Set `enable: build_cutout: true` in `config/config.jordan.yaml`
for that first run and back to `false` afterwards (PyPSA-Earth refuses to
overwrite an existing cutout). Then make the wind-corrected copy:

```bash
cd ~/Developer/pypsa-jo
python scripts/adjust_wind_cutout.py
```

## 5. Check the install

```bash
cd ~/Developer/pypsa-jo
pip install pytest      # once
python -m pytest -q     # about 30 seconds, no downloads
```

Then [run the model](running.md). Problems we met and their fixes are in
[Setup notes](setup-notes.md).
