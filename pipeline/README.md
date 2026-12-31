# Upload pipeline contract

The worker calls the command named by `ATLAS_PIPELINE_CMD` with two arguments:

```
<pipeline-command> <input-dir> <output-dir>
```

The input directory contains:

- `design_resolved.tsv` with columns `sample`, `group`, `polarity`, `block`, `file`
- the mzML or mzXML files named in the `file` column

The output directory must contain:

- `peak_tables/*_peaktable.csv`
- `scores/*_mettd.csv` and `*_ref.csv`
- `all_enzyme_scores.tsv`
- `contrast_summary.tsv`
- `top20_targets.tsv`
- `target_recurrence.tsv`
- `hub_corrected_targets.tsv`
- `figures/*.png`
- `summary.json`
- `report.html`

`pipeline/run.py` is the reference adapter. It expects:

- `MSPROC_BIN`: the C peak-extraction executable, called as `<bin> <block_dir> <positive|negative> <outdir>`
- `METTD_DIR`: a directory containing `mettd_core`, `model_dist.bin`, `enzyme.csv`, `hmdb_ms1_export.csv` and `db_object.csv`

The worker container is limited to 4 CPU cores and 30 GB RAM. Only one job runs at a time.

## C peak extractor

The C implementation is in `pipeline/src/`. It filters MS1 spectra, builds 25 ppm ROIs, runs the bundled centWave CWT stage, aligns retention times to the richest sample with a piecewise-linear offset, and groups peaks across samples with a 5 s density bandwidth. A feature must occur in at least 20 percent of samples.

Build on node01:

```bash
cd pipeline/src
./build_msproc.sh
```

The binary is written to `tools/msproc_full`. The API image installs `libgomp1` for the OpenMP runtime.

## Local agent mode

The website page `/local` generates a configured `expo-enzy-local.zip`. The bundle contains `local_agent.py`, the same `pipeline/run.py`, Windows and Linux C binaries, and a `config.json`.

The agent watches a local input queue for zip files and writes result zip files plus JSON status files to a local output queue. It runs one job at a time. CPU affinity is applied on both Windows and Linux. On Linux the memory limit is enforced with `RLIMIT_AS`. On Windows the agent attempts a Job Object memory limit and warns if the host already places the process in a job that cannot be nested.

The current MetTD path is MS1-only. `ms2_ppm` is accepted and recorded but not used.

## One-click local helper

The `/local` page now uses a primary Run locally button. It checks for the helper at `127.0.0.1:8765`, sends the configuration to `/run`, and polls `/status`. The helper opens native folder dialogs for missing input, output, and MetTD paths.

The Windows helper is served at `/api/local/agent/` as an 11 MB single-file PE executable. The first Run locally click downloads this helper if it is not running. The user must launch the downloaded executable once and keep it open; after that, Run locally calls the helper directly. Browsers cannot execute a downloaded native binary automatically, so this one-time launch is a browser security boundary rather than a missing feature.

The helper bootstraps `requirements.txt` with the system Python on first use and then runs the bundled C binaries through that Python environment.
