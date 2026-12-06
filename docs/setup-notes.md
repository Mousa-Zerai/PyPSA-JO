# Setup notes and fixes

!!! note
    This page is the record of how PyPSA-Earth was first set up for Jordan
    (Phase 1, Dec 2026) and every problem met on the way. For a clean install
    follow [Installation (Mac)](install-mac.md). The "Assumptions" table at the
    end describes the first test run (6 clusters, 2013 weather); the current
    settings are in `config/config.jordan.yaml` and [Data sources](data-sources.md).

This page records how PyPSA-Earth was set up for Jordan, every problem we hit, and how each one was fixed. Add to it whenever something new comes up.

## Machine used

| Item | Value |
|---|---|
| Computer | Apple Silicon Mac (`uname -m` → `arm64`) |
| macOS | 26.3 |
| conda | Anaconda at `/opt/anaconda3`, platform `osx-arm64` (native) |
| PyPSA-Earth | cloned from `main`, commit `ff6729b` (3 Dec 2026), config version 0.10.0 |
| Environment | `pypsa-earth`, from `envs/osx-arm64.lock.yaml` |
| Versions | Snakemake 9.27.1, PyPSA 1.2.4, HiGHS (`highspy`) |

## Folder layout

```
~/Developer/
├── pypsa-jo/       this repo (MIT)
└── pypsa-earth/    PyPSA-Earth, unmodified (AGPL-3.0)
```

PyPSA-Earth is kept **outside** this repo and is never edited, so PyPSA-JO can stay MIT-licensed.
`pypsa-earth/config.yaml` is a symbolic link to `pypsa-jo/config/config.jordan.yaml`.

## Installation steps

```bash
cd ~/Developer
git clone https://github.com/pypsa-meets-earth/pypsa-earth.git
cd pypsa-earth
conda env create -f envs/osx-arm64.lock.yaml     # 10-30 minutes
conda activate pypsa-earth
conda install -c conda-forge openjdk -y          # Java, needed by build_powerplants
conda deactivate && conda activate pypsa-earth  # reload so Java is found
snakemake --version
python -c "import pypsa, highspy; print(pypsa.__version__)"
conda clean --all -y                             # frees a few GB of installer files
ln -s ~/Developer/pypsa-jo/config/config.jordan.yaml config.yaml
```

## Problems and fixes

| # | Problem | Fix |
|---|---|---|
| 1 | `brew install gh` failed: the Homebrew in `/usr/local` is an old **Intel** copy (carried over from an earlier Mac) and needs Xcode tools to build from source. | Installed the GitHub CLI with conda instead: `conda install -n base -c conda-forge gh`. Homebrew is not needed for PyPSA-JO. |
| 2 | `conda env create` failed with `[Errno 28] No space left on device` (only 125 MB free). | Ran `conda clean --all -y` and freed disk space by hand. **Have at least 30 GB free before you start.** |
| 4 | `build_powerplants` failed: `Java is not installed or not in the system's PATH`. powerplantmatching uses a Java tool (Duke) to match plants across databases, and the lock file does not include Java. | `conda install -n pypsa-earth -c conda-forge openjdk -y`, then `conda deactivate && conda activate pypsa-earth`, then rerun Snakemake (it resumes from the failed step). PyPSA-Earth's install docs list this step. |
| 5 | The weather download printed `NameResolutionError ... cds.climate.copernicus.eu` | A short loss of internet connection. Atlite retries by itself (up to 500 times), so no action is needed. Keep the Mac plugged in and on Wi-Fi. |
| 6 | Rerunning after the cutout was built failed: `build_cutout ... is enabled, while a cutout file ... still exists`. This is a safety check so the weather file is not overwritten. | Set `build_cutout: false` in `config/config.jordan.yaml` once `cutouts/cutout-2013-era5.nc` exists. |
| 3 | PyPSA-Earth's ready-made weather cutout for Asia (which covers Jordan) is **about 31 GB zipped**. | Build a Jordan-only cutout from ERA5 instead (`retrieve_cutout: false`, `build_cutout: true`). This needs a free Copernicus CDS account; see below. |

## Copernicus CDS API key (needed to build the weather cutout)

1. Create a free account at https://cds.climate.copernicus.eu
2. Open the ERA5 single levels dataset page and accept its licence (the download fails until you do).
3. Copy your API key from your profile page into `~/.cdsapirc`:
   ```
   url: https://cds.climate.copernicus.eu/api
   key: YOUR-PERSONAL-KEY
   ```
4. **Never commit this file.** It is listed in `.gitignore`.

## Assumptions in `config/config.jordan.yaml`

| Setting | Value | Why | To improve |
|---|---|---|---|
| Clusters | 6 | small first run (the brief asks for 5-10) | compare with NEPCO's 400/132 kV substations |
| Time resolution | 3-hourly, no CO2 cap | fast first solve; the default CO2 limit is a European figure | add a Jordan cap in Phase 3 |
| Cost year | 2030 | PyPSA-Earth default | base year 2023 in Phases 3-4 |
| Weather year | 2013 | PyPSA-Earth's reference year | try a more recent year later |
| Demand | GEGIS profile, 2013 weather, projected to 2030 | PyPSA-Earth default | NEPCO load data (Phase 2) |
| Offshore wind | removed | Jordan has only the short Aqaba coast | none needed |
| Hydro | removed | very small in Jordan; the hydro step needs extra data | add King Talal and others in Phase 2 |
