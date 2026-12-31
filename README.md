# ExpoEnzy

ExpoEnzy links exposure-associated metabolic alterations to candidate enzyme targets. It scores 1,126 enzymes in every two-group comparison of public metabolomics studies with MetTD, keeps the targets that recur across studies once substrate degree is controlled, and publishes the whole evidence chain including the controls that fail.

Live site: https://exposuretargetatlas.qfxulab.site/

## What is in this repository

| Path | Content |
| --- | --- |
| `frontend/` | React and TypeScript source of the website, build configuration |
| `backend/` | Django REST Framework API, upload job queue, worker command, migrations |
| `pipeline/` | C++ peak extraction with centWave, retention time alignment and grouping, plus the MetTD pipeline runner |
| `tools/` | Linux and Windows executables for peak extraction and MetTD scoring |
| `local_bundle/` | Local analysis agent, helper bundle, requirements |
| `deploy/` | Docker Compose, container build files, nginx configuration, environment template |
| `etl/` | Scripts that build the database from public MetaboLights records |
| `docs/DEPLOYMENT.md` | Operations notes for running the site |

## Run the website

Requirements are Docker and Docker Compose.

```sh
cp deploy/.env.example deploy/.env    # fill in the two secrets
docker compose -f deploy/docker-compose.yml up -d --build
```

The database snapshot is not stored in the repository. `etl/build_dataset.py` rebuilds every load file from the mirror, and the container loads them on start when `LOAD_DATA_ON_BOOT=1`.

## Analyse your own data

Two routes use the same peak extraction and scoring code.

- Server queue. Upload a zip containing `design.csv` and mzML or mzXML files at https://exposuretargetatlas.qfxulab.site/analyze. Jobs run one at a time on a fixed budget of 4 CPU cores and 30 GB memory and return the peak table, per-contrast MetTD scores, recurrence tables, figures and a report.
- Local run. Open https://exposuretargetatlas.qfxulab.site/local and run the bundled agent on your own machine, so nothing is uploaded. Native Windows and Linux executables are included.

Groups need at least three samples each and the design needs at least two groups.

## Data

- PFOA multi-organ mouse case study: raw LC-MS files, sample metadata and processed peak tables in MetaboLights under accession [MTBLS ACCESSION].
- Every other study in the database is a public MetaboLights record, and its accession is listed on the study page.
- Database, derived tables and figures are released under CC BY 4.0.

## Citation

The manuscript describes the resource and the case study. The archived release of this code is on Zenodo under DOI 10.5281/zenodo.25830331. MetTD itself is published separately at https://github.com/Innovation888K/MetTD.

## Licence

The code in this repository is released under the MIT licence, see [LICENSE](LICENSE). The database, derived tables and figures are released under CC BY 4.0.
