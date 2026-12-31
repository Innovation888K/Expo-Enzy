# Pipeline binaries

Place the C peak-extraction executable here as `msproc_full`.

It is mounted read-only into the API and worker containers at `/app/tools/msproc_full` and called as:

```
msproc_full <block_dir> <positive|negative> <outdir>
```

It must write one `*_peaktable.csv` into `<outdir>` with columns `variable_id,mz,rt,<sample columns>`.
