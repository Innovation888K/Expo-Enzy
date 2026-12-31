Deployment notes for the ExpoEnzy site

A public, read-only database of MetTD enzyme-target scores computed from
MetaboLights metabolomics contrasts, with the controls and negative results
that constrain how the scores may be cited.

This release (`atlas-2026.11`) is a snapshot of the ES&T delivery mirror:

| Level | Count |
| --- | --- |
| MetaboLights studies | 442 |
| Analysis blocks | 917 |
| Two-group contrasts | 4,014 (3,151 with per-enzyme detail) |
| Enzymes in the scoring universe | 1,126 |
| Target rows | 3,548,026 |
| Core targets | 86 (T1 8, T2 5, T3 73) |

The site is English-only and publishes every figure, including the four
analyses that failed their own controls. The mode-of-action benchmark is a
negative result and is presented as one.

## What the site claims, and what it refuses to claim

Supported:

* A low-degree core set recurs far above a degree-weighted null, under real but
  not shuffled metabolite annotation, and survives every leave-one-study-out
  fold.
* Target identity depends on real annotation: 13 core enzymes never recur when
  annotation is shuffled.
* Enzyme scores increase monotonically with dose and time where a design has at
  least four levels.

Refused: that these scores recover a mode of action. Twenty curated
pollutant–enzyme pairs, zero recoveries, median reference-enzyme rank 1,024 of
1,126.

## Repository layout

```
backend/            Django 5.2 + DRF project (config, atlas app)
  config/           settings, urls, wsgi
  atlas/
    models.py       read-only models mirroring the published schema
    views.py        JSON API + streaming CSV exports
    serializers.py
    figures.json    figure metadata (main + appendix)
    static/figures/ the published PNGs
    management/commands/load_atlas.py
etl/
  build_dataset.py  SQLite + TSVs -> data/out/*.csv (+ target.csv.gz)
  fetch_ec_names.py ExPASy ENZYME name cache (data/ec_names.json)
  shoot.py          Playwright screenshot harness for visual review
deploy/
  docker-compose.yml  postgres + api + web, loopback-bound
  Dockerfile.api / Dockerfile.web / nginx.conf / entrypoint.sh
  requirements.txt / .env.example / cloudflared.example.yml
frontend/           React 19 + TypeScript + Vite SPA
data/
  exptarget_db.sqlite   result mirror (not versioned)
  *.tsv                 node2 derived statistics (not versioned)
  out/                  generated load files (not versioned)
  ec_names.json         ExPASy cache (not versioned)
  figures/              source copies of the PNGs (not versioned)
```

## Ports

Uncommon ports are deliberate: this host runs other sites in development.

| Service | Dev | Prod (host, loopback only) |
| --- | --- | --- |
| PostgreSQL | 127.0.0.1:34182 | 127.0.0.1:34182 |
| Django API | 127.0.0.1:34817 | 127.0.0.1:34817 |
| Vite dev server | 127.0.0.1:34819 | — |
| nginx (SPA + proxy) | — | 127.0.0.1:34818 |

The dev Django server and the `api` container share 34817 on purpose — only one
runs at a time. Use `docker compose stop api` before `runserver`, or point the
Vite proxy at 34818 to reuse the container.

## Local development

```bash
# The 248 MB result mirror and the node2 TSVs are release artefacts, not in
# the repository: drop data/ into the checkout first (see "Repository layout").
python3 -m venv .venv
.venv/bin/pip install -r deploy/requirements.txt

# 1. Postgres (compose brings up only the db service)
cp deploy/.env.example deploy/.env      # fill in the two secrets
cd deploy && docker compose up -d db && cd ..

# 2. Build the load files and fetch EC names once (~25 min, resumable)
.venv/bin/python etl/build_dataset.py
.venv/bin/python etl/fetch_ec_names.py

# 3. Reload after the name cache exists so Enzyme.name is populated
.venv/bin/python etl/build_dataset.py

# 4. Create the schema and import (3.5M target rows via COPY, ~150 s)
export POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=34182
set -a; . deploy/.env; set +a
.venv/bin/python backend/manage.py migrate
.venv/bin/python backend/manage.py load_atlas --truncate

# 5. Run
.venv/bin/python backend/manage.py runserver 127.0.0.1:34817
cd frontend && npm install && npm run dev     # http://127.0.0.1:34819
```

`load_atlas` flags:

* `--truncate` wipes every table first (use for a new release).
* `--skip-targets` reloads metadata and leaves the 3.5M target rows in place.
* `--targets-only` reloads only target rows.

Parent tables are upserted, never deleted, because `atlas_target` cascades from
`atlas_contrast`; deleting a parent would silently empty the target table.

## Production

```bash
cd deploy
cp .env.example .env      # set POSTGRES_PASSWORD, DJANGO_SECRET_KEY, hosts
docker compose build
docker compose up -d
docker compose run --rm api python manage.py load_atlas --truncate   # first boot only
```

nginx answers on `127.0.0.1:34818` and proxies `/api/` and `/static/` to the
API on `127.0.0.1:34817`. Nothing binds a public interface.

Build notes:

* Both images pull from `docker.m.daocloud.io`; the API image rewrites the
  Debian sources to a fast mirror (`DEBIAN_MIRROR`, default TUNA) because
  `deb.debian.org` crawls from this network. Pass
  `--build-arg DEBIAN_MIRROR=http://deb.debian.org` elsewhere.
* `PIP_INDEX_URL` (compose arg) and `NPM_REGISTRY` (compose build arg) point
  at whatever registry is reachable. The defaults are the public ones.
* `.dockerignore` keeps `.venv`, `node_modules` and `data/` out of the build
  context; the 293 MB mirror would otherwise be copied on every build.
* gunicorn reads `deploy/gunicorn.conf.py`; `GUNICORN_WORKERS` and
  `GUNICORN_TIMEOUT` from the environment override the defaults.

### Cloudflare Tunnel

The public site is `https://exposuretargetatlas.qfxulab.site`. The tunnel is a
dashboard-managed (token) tunnel run by systemd on the host, not by compose:

```bash
systemctl status cloudflared        # runs: cloudflared tunnel run --token-file /etc/cloudflared/token
```

Its ingress rules live in the Cloudflare dashboard, so `deploy/cloudflared.example.yml`
is only a template for a locally-run tunnel. Whichever way it is created, the
ingress must map the hostname to the loopback port:

```yaml
tunnel: <tunnel-id>
credentials-file: /etc/cloudflared/<tunnel-id>.json
ingress:
  - hostname: exposuretargetatlas.qfxulab.site
    service: http://127.0.0.1:34818
  - service: http_status:404
```

Set `DJANGO_ALLOWED_HOSTS=exposuretargetatlas.qfxulab.site,localhost,127.0.0.1`
and `DJANGO_CSRF_TRUSTED_ORIGINS=https://exposuretargetatlas.qfxulab.site` in
`deploy/.env`, then `docker compose up -d api` so the container picks it up.
A missing entry here is the cause of the `<h1>Bad Request (400)</h1>` page on
`/api/*` while the static pages still load.

Keep `127.0.0.1` in the ingress, not `localhost`: the host resolves `localhost`
to `::1` first, and the web container only publishes IPv4, so an ingress that
says `http://localhost:34818` fails to connect.

#### When the site answers 502 / 530

A 502 or `error code 1033` page from Cloudflare is the tunnel, not nginx: if
nginx cannot reach the API it logs a `502` and the API container is named in
the message. Check, in this order:

```bash
curl -s http://127.0.0.1:34818/healthz                # ok => nginx and the SPA are fine
curl -s http://127.0.0.1:20241/ready                  # 200 + readyConnections>0 => tunnel connected
docker logs --tail=50 exposure-target-atlas-web-1     # 5xx entries here => real upstream problem
```

`readyConnections: 0` while the cloudflared process is up means the host lost
its path to the Cloudflare edge. On 2026-11-13 that happened for ~7 minutes
and the process stayed in that state indefinitely, because nothing restarts a
cloudflared that is alive but unregistered. Two pieces in `deploy/tunnel/`
close that gap; both need root and are installed once, not by compose:

```bash
sudo install -m 755 deploy/tunnel/cloudflared-watchdog.sh /usr/local/sbin/cloudflared-watchdog
sudo install -m 644 deploy/tunnel/cloudflared-watchdog.service deploy/tunnel/cloudflared-watchdog.timer \
    /etc/systemd/system/
sudo install -D -m 644 deploy/tunnel/cloudflared.service.d/10-transport.conf \
    /etc/systemd/system/cloudflared.service.d/10-transport.conf
sudo systemctl daemon-reload
sudo systemctl enable --now cloudflared-watchdog.timer
sudo systemctl restart cloudflared
```

* The **watchdog** polls `/ready` every 30 s and restarts cloudflared after 3
  consecutive failures (~90 s down). Without it an outage lasts until the
  process happens to reconnect on its own.
* `10-transport.conf` sets `TUNNEL_TRANSPORT_PROTOCOL=http2`. The default
  prefers QUIC over UDP/7844, and on this campus network that path degrades:
  over 40 h the tunnel re-registered 1698 times (~every 85 s). TCP/7844 is
  slower per request but holds up. Delete the file and restart to go back to
  QUIC if UDP becomes the stable path instead.

If restarts cluster while the host has no working default route — a second
DHCP default route via the Wi-Fi interface is present and that interface had
100% packet loss on 2026-11-13 — fix the routing rather than the watchdog.

## Rate limiting

cloudflared connects from loopback, so without help every visitor would share
one throttle bucket. `ATLAS_TRUST_FORWARDED_FOR=1` turns on
`atlas.middleware.RealClientIPMiddleware`, which promotes `CF-Connecting-IP`
to `REMOTE_ADDR`; DRF's per-IP throttles then apply per visitor. `NUM_PROXIES
= 0` in `settings.py` makes DRF key on `REMOTE_ADDR` instead of the forwarded
chain (which nginx always starts with `127.0.0.1`).

| Scope | Default |
| --- | --- |
| `anon` (all JSON reads) | 120/min per IP |
| `download` (CSV exports) | 12/min per IP |

DRF keeps throttle counters in a file cache
(`DJANGO_CACHE_DIR`, default `/tmp/atlas-django-cache`) rather than locmem, so
the limit is shared across gunicorn workers instead of multiplied by them.

Warning: only enable the forwarded-header trust when the API port is
unreachable except through the tunnel. If someone can hit `34818` directly,
they can forge `CF-Connecting-IP` and choose their own bucket.

## Data conventions the UI enforces

* `score <= -9999` is a sentinel meaning "no usable substrate in this
  contrast". Sentinel rows are excluded from every aggregate and never shown
  as a ranking.
* `has_targets = 0` means the contrast was not scored in this release. It is
  rendered as "target detail pending", never as "zero targets".
* q values saturate in this design (about 46% of target rows have q < 0.05), so
  the primary criterion is top-20 recurrence and q is shown as a secondary
  column.
* Exposure axes are curated upstream with Chinese labels; one contains a
  slash, so the site keys them by ASCII slug (`drugs-clinical`, ...) and
  renders English titles from `frontend/src/axisLabels.ts`. The original label
  is kept as `source_label` and shown on the axis page.
* Enzyme names come from ExPASy ENZYME. Partial EC numbers (`5.4.4.-`) have no
  single accepted name by construction and are labelled as partial.

## Licence

Data: CC BY 4.0. Cite the release, not the mirror:

> Exposure Target Atlas, release 2026.11. Enzyme target scores from 4,014
> metabolomics contrasts across 442 MetaboLights studies. CC BY 4.0.

Preprint in preparation; not peer reviewed.

# 重新部署
不用再部署了——所有改动已经在线上运行。 每改一处我都当场重建并 up -d 过，刚才逐项验证了线上实况：

┌───────────────────┬────────────────────────────────────────────────┐
│       改动        │                    线上证据                    │
├───────────────────┼────────────────────────────────────────────────┤
│ 页脚版权行        │ 打包后的 JS 里含 All rights reserved           │
├───────────────────┼────────────────────────────────────────────────┤
│ About 页 Contact  │ JS 里含 tfxu@zju.edu.cn                        │
├───────────────────┼────────────────────────────────────────────────┤
│ 发布日期到月份    │ /api/meta/ → date: '2026-11'                   │
├───────────────────┼────────────────────────────────────────────────┤
│ 研究对比 500 修复 │ /api/studies/MTBLS2259/contrasts/?page=1 → 200 │
├───────────────────┼────────────────────────────────────────────────┤
│ 域名接入          │ /.env 的 ALLOWED_HOSTS 已改，公网 200          │
├───────────────────┼────────────────────────────────────────────────┤
│ 隧道              │ readyConnections: 4                            │
└───────────────────┴────────────────────────────────────────────────┘

三个容器全部 healthy、已稳定运行 10–16 小时。现在真正剩下的只有 git 提交，那是版本管理，不影响线上。

以后的标准部署命令（按改动类型选，不要无脑全量重建）

cd /home/data/zhengxiao/new_project/exposure_target_atlas/deploy

只改了前端（frontend/src/**、styles.css）——最快，约 40 秒：
docker compose build web && docker compose up -d web

只改了后端（backend/**、views.py、settings.py）：
docker compose build api && docker compose up -d api

两边都改了（这次就是这种）：
docker compose build api web && docker compose up -d api web

只改了 deploy/.env（域名、限流、密钥）——不用 build，但必须重建容器才读得到新值：
docker compose up -d api

只改了 deploy/nginx.conf —— 它在 Dockerfile.web 里被 COPY 进镜像，所以必须重建 web：
docker compose build web && docker compose up -d web

改完验证（三行都要过）：
curl -s http://127.0.0.1:34818/healthz                                    # → ok
curl -s http://127.0.0.1:34818/api/meta/ | head -c 120                    # → JSON
curl -s -o /dev/null -w '%{http_code}\n' \
  https://exposuretargetatlas.qfxulab.site/api/meta/                      # → 200

三个容易踩的坑（这次都遇到过）

1. 改了 .env 只 restart 不够，要用 up -d。compose 的环境变量在容器创建时注入，restart 复用旧容器定义。
2. 改了 nginx.conf 不要只 restart web，它被打进镜像了，必须 build web。
3. 重建完必须走公网验一次。本地 200 不代表公网 200——上次 /api/* 全 400 就是本地全绿、只有公网才暴露的。

