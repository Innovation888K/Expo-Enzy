"""Middleware that recovers the real client address behind a tunnel.

The deployment runs behind Cloudflare Tunnel. cloudflared connects to the
loopback port, so every request arrives with REMOTE_ADDR=127.0.0.1 and the
per-client DRF throttle would collapse into one shared bucket. Cloudflare
sends the visitor address in CF-Connecting-IP; this middleware promotes it
to REMOTE_ADDR, which is what DRF's throttle and Django's logging read.

It is only active when ATLAS_TRUST_FORWARDED_FOR=1, because trusting a
forwarding header from an arbitrary peer would let anyone pick their own
rate-limit bucket.
"""
import ipaddress


class RealClientIPMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        candidate = (request.META.get('HTTP_CF_CONNECTING_IP')
                     or request.META.get('HTTP_TRUE_CLIENT_IP')
                     or '')
        if not candidate:
            forwarded = request.META.get('HTTP_X_FORWARDED_FOR', '')
            candidate = forwarded.split(',')[0].strip() if forwarded else ''
        try:
            request.META['REMOTE_ADDR'] = str(ipaddress.ip_address(candidate))
        except ValueError:
            pass
        return self.get_response(request)
