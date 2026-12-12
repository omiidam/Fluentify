"""Configuration, feature flags, announcements, releases and content packages.

Remote configuration is a schema-checked document, never executable code. The
same rule applies to content: only named JSON files from the repository's
verified content set can be published, and every file carries a SHA-256 hash
the client checks before activating it.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from datetime import datetime
from typing import Any

from . import config, db, entitlement as access, security
from .auth import ApiError, iso, parse_iso, public_user, utc_now

TOP_KEYS = {"schema_version", "maintenance", "application", "content", "ux"}
PLATFORMS = {"web", "android"}
PUBLISHABLE_FILES = {
    "daily.json", "journeys.json", "phrases.json", "listen_map.json",
    "grammar.json", "kids.json", "books.json", "travel.json", "reading.json",
    "reading_loop.json", "stories.json", "listening.json",
    "word_arch.json", "vocab_examples.json", "vocab_use.json",
    "distinctions.json", "idioms.json", "collocations.json", "jokes.json",
    "foxes.json", "heroquest.json", "wordquest.json", "level_test.json",
    "path.json", "daily.json",
}
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")


def version_tuple(text: str) -> tuple:
    try:
        return tuple(int(p) for p in str(text).split(".")[:3])
    except ValueError:
        return (0, 0, 0)


def active_config(conn) -> tuple[int, dict]:
    version = int(db.get_setting("active_config_version", "1") or 1)
    row = conn.execute("SELECT * FROM config_versions WHERE version=?", (version,)).fetchone()
    if not row:
        return version, dict(db.DEFAULT_CONFIG)
    try:
        return row["version"], json.loads(row["document"])
    except json.JSONDecodeError:
        return version, dict(db.DEFAULT_CONFIG)


def _check_string(value, name: str, max_len: int = 500, allow_empty: bool = True) -> str:
    if not isinstance(value, str) or len(value) > max_len:
        raise ApiError(400, "invalid_config", f"{name} must be a string of at most {max_len} characters.")
    if not allow_empty and not value.strip():
        raise ApiError(400, "invalid_config", f"{name} cannot be empty.")
    return value


def validate_config(document: dict) -> dict:
    if not isinstance(document, dict):
        raise ApiError(400, "invalid_config", "Configuration must be an object.")
    unknown = set(document) - TOP_KEYS
    if unknown:
        raise ApiError(400, "invalid_config", f"Unknown configuration keys: {', '.join(sorted(unknown))}")
    out: dict[str, Any] = {"schema_version": 1}
    maintenance = document.get("maintenance", {})
    if not isinstance(maintenance, dict):
        raise ApiError(400, "invalid_config", "maintenance must be an object.")
    m_keys = {"enabled", "message_en", "message_fa", "starts_at", "ends_at", "platforms"}
    if set(maintenance) - m_keys:
        raise ApiError(400, "invalid_config", "Unknown maintenance keys.")
    platforms = maintenance.get("platforms", ["web", "android"])
    if not isinstance(platforms, list) or any(p not in PLATFORMS for p in platforms):
        raise ApiError(400, "invalid_config", "maintenance.platforms must be web and/or android.")
    out["maintenance"] = {
        "enabled": bool(maintenance.get("enabled", False)),
        "message_en": _check_string(maintenance.get("message_en", ""), "maintenance.message_en"),
        "message_fa": _check_string(maintenance.get("message_fa", ""), "maintenance.message_fa"),
        "starts_at": maintenance.get("starts_at"),
        "ends_at": maintenance.get("ends_at"),
        "platforms": sorted(set(platforms)),
    }
    application = document.get("application", {})
    if not isinstance(application, dict):
        raise ApiError(400, "invalid_config", "application must be an object.")
    a_keys = {"minimum_version", "latest_version", "update_policy", "store_url",
              "notes_en", "notes_fa"}
    if set(application) - a_keys:
        raise ApiError(400, "invalid_config", "Unknown application keys.")
    for key in ("minimum_version", "latest_version"):
        value = _check_string(application.get(key, "1.0.0"), f"application.{key}", 20, False)
        if not SEMVER.match(value):
            raise ApiError(400, "invalid_config", f"application.{key} must look like 1.2.3.")
    policy = application.get("update_policy", "optional")
    if policy not in ("optional", "recommended", "required"):
        raise ApiError(400, "invalid_config", "update_policy must be optional, recommended or required.")
    store = _check_string(application.get("store_url", ""), "application.store_url", 500)
    if store and not re.match(r"^https://", store):
        raise ApiError(400, "invalid_config", "store_url must be https.")
    out["application"] = {
        "minimum_version": application.get("minimum_version", "1.0.0"),
        "latest_version": application.get("latest_version", "1.0.0"),
        "update_policy": policy,
        "store_url": store,
        "notes_en": _check_string(application.get("notes_en", ""), "application.notes_en", 1000),
        "notes_fa": _check_string(application.get("notes_fa", ""), "application.notes_fa", 1000),
    }
    content = document.get("content", {})
    if not isinstance(content, dict) or set(content) - {"manifest_version"}:
        raise ApiError(400, "invalid_config", "content may only carry manifest_version.")
    try:
        manifest_version = int(content.get("manifest_version", 0))
    except (TypeError, ValueError):
        raise ApiError(400, "invalid_config", "manifest_version must be a number.")
    out["content"] = {"manifest_version": max(0, manifest_version)}
    ux = document.get("ux", {})
    if not isinstance(ux, dict) or set(ux) - {"announcements", "show_sync_status"}:
        raise ApiError(400, "invalid_config", "ux has an unknown key.")
    out["ux"] = {"announcements": bool(ux.get("announcements", True)),
                 "show_sync_status": bool(ux.get("show_sync_status", True))}
    return out


def publish_config(admin: dict, document: dict, notes: str = "", ip: str = "") -> dict:
    document = validate_config(document)
    with db.db() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key='active_config_version'").fetchone()
        version = int(row["value"] if row else 0) + 1
        cfg_id = security.new_id("cfg")
        conn.execute(
            "INSERT INTO config_versions(id, version, document, status, notes, created_by, published_at)"
            " VALUES (?,?,?,'published',?,?,?)",
            (cfg_id, version, json.dumps(document, ensure_ascii=False), notes[:500],
             admin["id"], iso()))
        # Older versions stay published history: the active pointer decides
        # what clients receive, so a rollback never needs a retired row.
        conn.execute(
            "INSERT INTO settings(key, value, updated_at) VALUES ('active_config_version', ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
            (str(version), iso()))
        db.audit(conn, admin["id"], admin["email"], "config.publish", str(version),
                 {"notes": notes[:200]}, ip)
    return {"id": cfg_id, "version": version, "document": document}


def rollback_config(admin: dict, version: int, ip: str = "") -> dict:
    with db.db() as conn:
        row = conn.execute("SELECT * FROM config_versions WHERE version=?", (version,)).fetchone()
        if not row:
            raise ApiError(404, "not_found", "No such configuration version.")
        db.set_setting("active_config_version", str(version))
        db.audit(conn, admin["id"], admin["email"], "config.rollback", str(version), {}, ip)
        return {"version": version, "document": json.loads(row["document"])}


def list_configs() -> list[dict]:
    with db.db() as conn:
        active = db.get_setting("active_config_version", "0")
        rows = conn.execute("SELECT * FROM config_versions ORDER BY version DESC LIMIT 50").fetchall()
    return [{"id": r["id"], "version": r["version"], "status": r["status"],
             "notes": r["notes"], "created_at": r["created_at"],
             "published_at": r["published_at"], "active": str(r["version"]) == active}
            for r in rows]


def flag_row(row) -> dict:
    return {
        "key": row["key"], "description": row["description"],
        "enabled": bool(row["enabled"]),
        "platforms": json.loads(row["platforms"] or "[]"),
        "min_version": row["min_version"],
        "audiences": json.loads(row["audiences"] or "[]"),
        "rollout_percent": row["rollout_percent"],
        "subscription_required": bool(row["subscription_required"]),
        "status": row["status"], "version": row["version"],
        "updated_at": row["updated_at"],
    }


def all_flags() -> list[dict]:
    with db.db() as conn:
        return [flag_row(r) for r in conn.execute("SELECT * FROM feature_flags ORDER BY key")]


def effective_flags(platform: str, version: str, audience: str,
                    subject: str = "", subscription_active: bool = True) -> dict[str, bool]:
    result: dict[str, bool] = {}
    for flag in all_flags():
        if flag["status"] != "published" or not flag["enabled"]:
            result[flag["key"]] = False
            continue
        if flag["subscription_required"] and not subscription_active:
            result[flag["key"]] = False
            continue
        if platform not in flag["platforms"]:
            result[flag["key"]] = False
            continue
        if audience not in flag["audiences"]:
            result[flag["key"]] = False
            continue
        if flag["min_version"] and version_tuple(version) < version_tuple(flag["min_version"]):
            result[flag["key"]] = False
            continue
        if flag["rollout_percent"] < 100:
            bucket = int(hashlib.sha256(
                f"{flag['key']}:{subject or 'anon'}".encode()).hexdigest()[:8], 16) % 100
            if bucket >= flag["rollout_percent"]:
                result[flag["key"]] = False
                continue
        result[flag["key"]] = True
    return result


def update_flag(admin: dict, key: str, payload: dict, ip: str = "") -> dict:
    with db.db() as conn:
        row = conn.execute("SELECT * FROM feature_flags WHERE key=?", (key,)).fetchone()
        if not row:
            raise ApiError(404, "not_found", "No such feature flag.")
        current = flag_row(row)
        next_value = dict(current)
        if "enabled" in payload:
            next_value["enabled"] = bool(payload["enabled"])
        if "description" in payload:
            next_value["description"] = _check_string(payload["description"], "description", 300)
        if "platforms" in payload:
            platforms = payload["platforms"]
            if not isinstance(platforms, list) or not platforms or any(p not in PLATFORMS for p in platforms):
                raise ApiError(400, "invalid_flag", "platforms must list web and/or android.")
            next_value["platforms"] = sorted(set(platforms))
        if "audiences" in payload:
            audiences = payload["audiences"]
            if not isinstance(audiences, list) or any(a not in ("adult", "kids") for a in audiences):
                raise ApiError(400, "invalid_flag", "audiences must list adult and/or kids.")
            next_value["audiences"] = sorted(set(audiences))
        if "min_version" in payload:
            value = payload["min_version"]
            if value not in (None, "") and (not isinstance(value, str) or not SEMVER.match(value)):
                raise ApiError(400, "invalid_flag", "min_version must look like 1.2.3.")
            next_value["min_version"] = value or None
        if "rollout_percent" in payload:
            try:
                pct = int(payload["rollout_percent"])
            except (TypeError, ValueError):
                raise ApiError(400, "invalid_flag", "rollout_percent must be 0-100.")
            if pct < 0 or pct > 100:
                raise ApiError(400, "invalid_flag", "rollout_percent must be 0-100.")
            next_value["rollout_percent"] = pct
        if "subscription_required" in payload:
            next_value["subscription_required"] = bool(payload["subscription_required"])
        if "status" in payload:
            if payload["status"] not in ("draft", "published", "retired"):
                raise ApiError(400, "invalid_flag", "Unknown flag status.")
            next_value["status"] = payload["status"]
        conn.execute(
            "UPDATE feature_flags SET description=?, enabled=?, platforms=?, min_version=?,"
            " audiences=?, rollout_percent=?, subscription_required=?, status=?,"
            " version=version+1, updated_by=?, updated_at=? WHERE key=?",
            (next_value["description"], int(next_value["enabled"]),
             json.dumps(next_value["platforms"]), next_value["min_version"],
             json.dumps(next_value["audiences"]), next_value["rollout_percent"],
             int(next_value["subscription_required"]), next_value["status"],
             admin["id"], iso(), key))
        db.audit(conn, admin["id"], admin["email"], "flag.update", key,
                 {"before": current, "after": next_value}, ip)
        row = conn.execute("SELECT * FROM feature_flags WHERE key=?", (key,)).fetchone()
        return flag_row(row)


def announcements_for(audience: str | None, platform: str, include_inactive: bool = False) -> list[dict]:
    now = utc_now()
    with db.db() as conn:
        rows = conn.execute("SELECT * FROM announcements ORDER BY priority DESC, created_at DESC").fetchall()
    out = []
    for row in rows:
        if not include_inactive and not row["active"]:
            continue
        if row["audience"] not in ("all", audience or "all"):
            continue
        if platform not in json.loads(row["platforms"] or "[]"):
            continue
        start, end = parse_iso(row["starts_at"]), parse_iso(row["ends_at"])
        if start and start > now:
            continue
        if end and end < now:
            continue
        out.append({"id": row["id"], "message_en": row["message_en"],
                    "message_fa": row["message_fa"], "severity": row["severity"],
                    "audience": row["audience"], "priority": row["priority"],
                    "starts_at": row["starts_at"], "ends_at": row["ends_at"]})
    return out


def create_announcement(admin: dict, payload: dict, ip: str = "") -> dict:
    message_en = _check_string(payload.get("message_en", ""), "message_en", 500, False)
    message_fa = _check_string(payload.get("message_fa", ""), "message_fa", 500)
    severity = payload.get("severity", "info")
    if severity not in ("info", "notice", "warning", "maintenance", "update"):
        raise ApiError(400, "invalid_announcement", "Unknown severity.")
    audience = payload.get("audience", "all")
    if audience not in ("all", "adult", "kids"):
        raise ApiError(400, "invalid_announcement", "Unknown audience.")
    platforms = payload.get("platforms") or ["web", "android"]
    if not isinstance(platforms, list) or any(p not in PLATFORMS for p in platforms):
        raise ApiError(400, "invalid_announcement", "platforms must be web and/or android.")
    starts = payload.get("starts_at") or None
    ends = payload.get("ends_at") or None
    for at, name in ((starts, "starts_at"), (ends, "ends_at")):
        if at and not parse_iso(at):
            raise ApiError(400, "invalid_announcement", f"{name} must be an ISO timestamp.")
    try:
        priority = int(payload.get("priority", 0))
    except (TypeError, ValueError):
        raise ApiError(400, "invalid_announcement", "priority must be a number.")
    aid = security.new_id("a")
    with db.db() as conn:
        conn.execute(
            "INSERT INTO announcements(id, message_en, message_fa, severity, audience,"
            " platforms, priority, starts_at, ends_at, active, created_by)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (aid, message_en, message_fa, severity, audience, json.dumps(platforms),
             max(-100, min(100, priority)), starts, ends, 1, admin["id"]))
        db.audit(conn, admin["id"], admin["email"], "announcement.create", aid, {}, ip)
    return {"id": aid}


def set_announcement_active(admin: dict, aid: str, active: bool, ip: str = "") -> None:
    with db.db() as conn:
        row = conn.execute("SELECT id FROM announcements WHERE id=?", (aid,)).fetchone()
        if not row:
            raise ApiError(404, "not_found", "No such announcement.")
        conn.execute("UPDATE announcements SET active=?, updated_at=? WHERE id=?",
                     (int(active), iso(), aid))
        db.audit(conn, admin["id"], admin["email"], "announcement.update", aid,
                 {"active": active}, ip)


# ------------------------------------------------------------- releases
def release_row(row) -> dict:
    return {key: row[key] for key in row.keys()}


def latest_release(conn, platform: str, channel: str = "stable") -> dict | None:
    row = conn.execute(
        "SELECT * FROM releases WHERE platform=? AND channel=? AND status='published'"
        " ORDER BY version_code DESC LIMIT 1", (platform, channel)).fetchone()
    return release_row(row) if row else None


def create_release(admin: dict, payload: dict, ip: str = "") -> dict:
    platform = payload.get("platform", "android")
    channel = payload.get("channel", "stable")
    if platform not in ("android", "web"):
        raise ApiError(400, "invalid_release", "Unknown platform.")
    if channel not in ("development", "beta", "stable"):
        raise ApiError(400, "invalid_release", "Unknown channel.")
    version_name = _check_string(payload.get("version_name", ""), "version_name", 20, False)
    if not SEMVER.match(version_name):
        raise ApiError(400, "invalid_release", "version_name must look like 1.2.3.")
    try:
        version_code = int(payload.get("version_code"))
    except (TypeError, ValueError):
        raise ApiError(400, "invalid_release", "version_code must be a number.")
    minimum = payload.get("minimum_version", "1.0.0")
    if not isinstance(minimum, str) or not SEMVER.match(minimum):
        raise ApiError(400, "invalid_release", "minimum_version must look like 1.2.3.")
    policy = payload.get("update_policy", "optional")
    if policy not in ("optional", "recommended", "required"):
        raise ApiError(400, "invalid_release", "Unknown update policy.")
    download = _check_string(payload.get("download_url", ""), "download_url", 500)
    if download and not download.startswith("https://"):
        raise ApiError(400, "invalid_release", "download_url must be https.")
    sha = str(payload.get("sha256") or "").strip().lower()
    if sha and not re.fullmatch(r"[0-9a-f]{64}", sha):
        raise ApiError(400, "invalid_release", "sha256 must be 64 hex characters.")
    rid = security.new_id("r")
    status = "published" if payload.get("publish") else "draft"
    with db.db() as conn:
        conn.execute(
            "INSERT INTO releases(id, platform, channel, version_name, version_code,"
            " minimum_version, update_policy, notes_en, notes_fa, status, download_url,"
            " file_size, sha256, signing_sha256, released_at, created_by)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (rid, platform, channel, version_name, version_code, minimum, policy,
             str(payload.get("notes_en") or "")[:2000],
             str(payload.get("notes_fa") or "")[:2000], status, download,
             payload.get("file_size"), sha, str(payload.get("signing_sha256") or "")[:128],
             iso() if status == "published" else None, admin["id"]))
        db.audit(conn, admin["id"], admin["email"], "release.create", rid,
                 {"version": version_name, "status": status}, ip)
    return {"id": rid, "status": status}


def check_update(platform: str, version: str, channel: str = "stable") -> dict:
    with db.db() as conn:
        latest = latest_release(conn, platform, channel)
    if not latest:
        return {"update_available": False, "policy": "optional"}
    current = version_tuple(version)
    available = version_tuple(latest["version_name"]) > current
    required = current < version_tuple(latest["minimum_version"]) or latest["update_policy"] == "required"
    return {
        "update_available": bool(available),
        "required": bool(required and available),
        "policy": latest["update_policy"],
        "current_version": version,
        "latest_version": latest["version_name"],
        "minimum_version": latest["minimum_version"],
        "version_code": latest["version_code"],
        "notes_en": latest["notes_en"],
        "notes_fa": latest["notes_fa"],
        "download_url": latest["download_url"],
        "sha256": latest["sha256"],
        "file_size": latest["file_size"],
        "released_at": latest["released_at"],
    }


# -------------------------------------------------------------- content
def _file_hash(path) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    with open(path, "rb") as handle:
        while True:
            chunk = handle.read(1024 * 256)
            if not chunk:
                break
            size += len(chunk)
            digest.update(chunk)
    return digest.hexdigest(), size


def publish_content(admin: dict, payload: dict, ip: str = "") -> dict:
    names = payload.get("files") or sorted(PUBLISHABLE_FILES)
    if not isinstance(names, list) or not names:
        raise ApiError(400, "invalid_content", "Choose at least one content file.")
    unknown = [n for n in names if n not in PUBLISHABLE_FILES]
    if unknown:
        raise ApiError(400, "invalid_content", f"Not publishable: {', '.join(unknown[:5])}")
    category = _check_string(payload.get("category", "learning"), "category", 40, False)
    if not re.fullmatch(r"[a-z][a-z0-9_-]{2,40}", category):
        raise ApiError(400, "invalid_content", "category must be a short lowercase id.")
    audience = payload.get("audience", "all")
    if audience not in ("all", "adult", "kids"):
        raise ApiError(400, "invalid_content", "Unknown audience.")
    target = payload.get("target_app_version") or None
    if target and not SEMVER.match(str(target)):
        raise ApiError(400, "invalid_content", "target_app_version must look like 1.2.3.")
    status = payload.get("status", "published")
    if status not in ("draft", "review", "approved", "published", "retired"):
        raise ApiError(400, "invalid_content", "Unknown package status.")
    pkg_id = security.new_id("pkg")
    dest = config.CONTENT_DIR / pkg_id
    dest.mkdir(parents=True, exist_ok=True)
    files = []
    total = 0
    for name in names:
        source = config.ROOT / name
        if not source.exists():
            raise ApiError(400, "invalid_content", f"{name} is missing from this build.")
        target_path = dest / name
        shutil.copyfile(source, target_path)
        sha, size = _file_hash(target_path)
        total += size
        files.append({"name": name, "sha256": sha, "size": size})
    manifest = {
        "package_id": pkg_id,
        "category": category,
        "audience": audience,
        "target_app_version": target,
        "created_at": iso(),
        "files": files,
    }
    canonical = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
    package_hash = hashlib.sha256(canonical).hexdigest()
    with db.db() as conn:
        row = conn.execute("SELECT MAX(version) AS v FROM content_packages WHERE category=?",
                           (category,)).fetchone()
        version = int(row["v"] or 0) + 1
        conn.execute(
            "INSERT INTO content_packages(id, version, category, target_app_version,"
                         " audience, levels, size, manifest, sha256, status, storage_path,"
             " published_at, created_by) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (pkg_id, version, category, target, audience, json.dumps(payload.get("levels") or []),
             total, json.dumps(manifest), package_hash, status, str(dest),
             iso() if status == "published" else None, admin["id"]))
        db.audit(conn, admin["id"], admin["email"], "content.publish", pkg_id,
                 {"category": category, "version": version, "status": status,
                  "files": names}, ip)
    return {"id": pkg_id, "version": version, "category": category,
            "sha256": package_hash, "size": total, "status": status,
            "files": files}


def set_package_status(admin: dict, pkg_id: str, status: str, ip: str = "") -> dict:
    """Move a package through draft -> review -> approved -> published -> retired."""
    order = ["draft", "review", "approved", "published", "retired"]
    if status not in order:
        raise ApiError(400, "invalid_content", "Unknown package status.")
    with db.db() as conn:
        row = conn.execute("SELECT * FROM content_packages WHERE id=?", (pkg_id,)).fetchone()
        if not row:
            raise ApiError(404, "not_found", "No such content package.")
        current = order.index(row["status"]) if row["status"] in order else 0
        if order.index(status) < current and status != "retired":
            raise ApiError(400, "invalid_transition", "A package cannot move backwards.")
        conn.execute(
            "UPDATE content_packages SET status=?, published_at=CASE WHEN ?='published' "
            "THEN COALESCE(published_at, ?) ELSE published_at END WHERE id=?",
            (status, status, iso(), pkg_id))
        db.audit(conn, admin["id"], admin["email"], "content.status", pkg_id,
                 {"before": row["status"], "after": status}, ip)
    return {"id": pkg_id, "status": status}


def content_manifest(audience: str | None) -> dict:
    with db.db() as conn:
        rows = conn.execute(
            "SELECT * FROM content_packages WHERE status='published' ORDER BY id").fetchall()
    packages = []
    for row in rows:
        if row["audience"] not in ("all", audience or "all"):
            continue
        manifest = json.loads(row["manifest"])
        packages.append({
            "id": row["id"], "version": row["version"], "category": row["category"],
            "audience": row["audience"], "target_app_version": row["target_app_version"],
            "size": row["size"], "sha256": row["sha256"],
            "published_at": row["published_at"],
            "files": manifest.get("files", []),
        })
    return {"schema_version": 1, "packages": packages,
            "version": max([p["version"] for p in packages], default=0)}


def package_for(conn, pkg_id: str) -> dict | None:
    row = conn.execute("SELECT * FROM content_packages WHERE id=?", (pkg_id,)).fetchone()
    if not row:
        return None
    return {"id": row["id"], "version": row["version"], "category": row["category"],
            "audience": row["audience"], "sha256": row["sha256"],
            "storage_path": row["storage_path"], "manifest": json.loads(row["manifest"])}


def bootstrap(user_row, platform: str, version: str, channel: str = "stable") -> dict:
    with db.db() as conn:
        version_no, document = active_config(conn)
        release = latest_release(conn, platform, channel)
        audience = user_row["audience"] if user_row else None
        anns = announcements_for(audience, platform)
        subscription = None
        paid = False
        if user_row:
            sub = conn.execute("SELECT * FROM subscriptions WHERE user_id=?",
                               (user_row["id"],)).fetchone()
            subscription = {"plan": sub["plan"], "status": sub["status"],
                            "current_period_end": sub["current_period_end"]} if sub else {
                                "plan": "free", "status": "none"}
            paid = (subscription["plan"] != "free"
                    and subscription["status"] in ("active", "trialing"))
        # Entitlement is decided here, from the stored subscription, never from
        # a client-supplied flag.
        flags = effective_flags(platform, version, audience or "adult",
                                user_row["id"] if user_row else "",
                                subscription_active=paid)
        manifest = conn.execute(
            "SELECT MAX(version) AS v FROM content_packages WHERE status='published'").fetchone()
        content_version = int(manifest["v"] or 0)
    if release:
        # A published release is the newest statement of what a client should
        # run; the config's version fields remain the fallback when no release
        # has been published for this platform and channel.
        application = dict(document["application"],
                           latest_version=release["version_name"],
                           minimum_version=release["minimum_version"],
                           update_policy=release["update_policy"],
                           notes_en=release["notes_en"], notes_fa=release["notes_fa"],
                           store_url=release["download_url"] or "")
    else:
        application = document["application"]
    account = public_user(user_row) if user_row else None
    if account:
        account = {"id": account["id"], "status": account["status"],
                   "audience": account["audience"], "name": account["name"],
                   "username": account["username"], "email_verified": account["email_verified"]}
    return {
        "schema_version": 1,
        "config_version": version_no,
        "server_time": iso(),
        "account": account,
        "subscription": subscription,
        "entitlement": access.snapshot(user_row),
        "maintenance": document["maintenance"],
        "application": application,
        "content": {"manifest_version": content_version,
                    "config_manifest_version": document["content"]["manifest_version"]},
        "features": flags,
        "announcements": anns,
        "ux": document["ux"],
        "offline_grace_days": config.OFFLINE_GRACE_DAYS,
    }
