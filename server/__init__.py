"""Fluentify's central service.

The desktop/website server in webapp.py stays the web surface; this package
adds the authoritative account, configuration, content, release and sync
services it mounts under /api/v1, plus the browser admin panel at /admin.

Nothing here replaces the offline app: the Android bundle keeps its own copy
of the learning content and its local progress, and every client call is
optional at runtime.
"""
