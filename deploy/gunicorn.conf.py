# Gunicorn settings. Container knobs come from the environment so the compose
# file stays the single place that tunes a deployment.
import multiprocessing
import os

bind = '0.0.0.0:8000'

# The CSV exports stream while they walk 3.5M rows, so a request is not short.
# Four workers is enough for a read-only public mirror; scale up if the tunnel
# queue grows.
workers = int(os.environ.get('GUNICORN_WORKERS', max(2, multiprocessing.cpu_count())))
timeout = int(os.environ.get('GUNICORN_TIMEOUT', 60))
graceful_timeout = 30
keepalive = 5

accesslog = '-'
errorlog = '-'
loglevel = os.environ.get('GUNICORN_LOG_LEVEL', 'info')

# Cloudflare terminates TLS; trust the forwarded scheme so redirects stay https.
forwarded_allow_ips = '*'
