# data/

Everything in `data/` is ignored by git **except** this file and `data/jordan/`.

- Downloaded inputs (OSM, weather cutouts, databases) go here, but are never committed. `docs/setup-notes.md` explains how to download them.
- `data/jordan/` holds small, hand-curated CSV files that override PyPSA-Earth's defaults for Jordan. Collaborators can edit these directly.
