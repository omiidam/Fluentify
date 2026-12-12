"""HTTP routing for /api/v1 and /health, mounted by webapp.Handler.

Kept transport-light: it takes the stdlib handler, reads a bounded JSON body,
and writes one consistent JSON envelope. No framework is introduced.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import admin as admin_service
from . import appdata, auth, config, db, entitlement as access, payments, security, sync
from .auth import ApiError, iso, utc_now
from .intelligence import actions as ai_actions
from .intelligence import assessment as ai_assessment
from .intelligence import assessment_engine as ai_assessment_engine
from .intelligence import assessment_sessions as ai_assessment_sessions
from .intelligence import assessment_sitting as ai_assessment_sitting
from .intelligence import knowledge as ai_knowledge
from .intelligence import prompts as ai_prompts
from .intelligence import provider as ai_provider
from .intelligence import security_intel as ai_security
from .intelligence import service as ai_service
from .intelligence import study_plan_ai as ai_study_plan
from .intelligence import tools as ai_tools
from .intelligence import usage as ai_usage

MAX_BODY = 256 * 1024
API_PREFIX = "/api/v1"


def _session_id(token: str | None) -> str | None:
    """The session an access token belongs to, for "this device" marking."""
    return (security.read_token(token or "") or {}).get("sid")


def _json_safe(value):
    return value


class Router:
    def __init__(self, handler):
        self.h = handler
        self.method = handler.command.upper()
        parsed = urlparse(handler.path)
        self.path = parsed.path.rstrip("/") or "/"
        self.query = parse_qs(parsed.query)
        self.headers = handler.headers
        self.ip = self._ip()
        self.status = 200
        self.extra_headers: list[tuple[str, str]] = []
        self.raw_body: bytes | None = None

    def _ip(self) -> str:
        forwarded = self.headers.get("X-Forwarded-For", "")
        if forwarded and config.environment() != "development":
            return forwarded.split(",")[0].strip()[:64]
        return str(getattr(self.h, "client_address", ("", 0))[0])[:64]

    # ---------------------------------------------------------- output
    def send_json(self, payload, status: int = 200, no_store: bool = True) -> None:
        body = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
        self.h._finish(body, "application/json; charset=utf-8", 0, status, no_store)
        for key, value in self.extra_headers:
            # _finish already ended the headers, so cookies cannot go through
            # it; they are written by send_json_cookies below instead.
            pass

    def respond(self, payload, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
        h = self.h
        accept = (h.headers.get("Accept-Encoding") or "").lower()
        import gzip
        if len(body) >= 1024 and "gzip" in accept:
            body = gzip.compress(body, 6, mtime=0)
            encoded = True
        else:
            encoded = False
        h.send_response(status)
        h.send_header("Content-Type", "application/json; charset=utf-8")
        h.send_header("Vary", "Accept-Encoding")
        if encoded:
            h.send_header("Content-Encoding", "gzip")
        h.send_header("Cache-Control", "no-store")
        h.send_header("X-Content-Type-Options", "nosniff")
        h.send_header("Referrer-Policy", "no-referrer")
        origin = h.headers.get("Origin", "")
        if origin and origin.rstrip("/") in config.allowed_origins():
            h.send_header("Access-Control-Allow-Origin", origin)
            h.send_header("Access-Control-Allow-Credentials", "true")
            h.send_header("Vary", "Origin")
            if self.method == "OPTIONS":
                h.send_header("Access-Control-Allow-Methods",
                              "GET, POST, PUT, PATCH, DELETE, OPTIONS")
                h.send_header("Access-Control-Allow-Headers",
                              "Content-Type, Authorization, X-Fluentify-Platform, "
                              "X-Fluentify-Version, X-Fluentify-Client")
                h.send_header("Access-Control-Max-Age", "600")
        for key, value in self.extra_headers:
            h.send_header(key, value)
        h.send_header("Content-Length", str(len(body)))
        h.end_headers()
        h.wfile.write(body)

    def cookie(self, name: str, value: str, max_age: int, path: str = "/") -> None:
        parts = [f"{name}={value}", f"Path={path}", f"Max-Age={max_age}", "HttpOnly",
                 f"SameSite={config.COOKIE_SAMESITE}"]
        if config.COOKIE_SECURE:
            parts.append("Secure")
        self.extra_headers.append(("Set-Cookie", "; ".join(parts)))

    def clear_cookie(self, name: str, path: str = "/") -> None:
        parts = [f"{name}=", f"Path={path}", "Max-Age=0", "HttpOnly",
                 f"SameSite={config.COOKIE_SAMESITE}"]
        if config.COOKIE_SECURE:
            parts.append("Secure")
        self.extra_headers.append(("Set-Cookie", "; ".join(parts)))

    # ----------------------------------------------------------- input
    def body(self) -> dict:
        if self.raw_body is not None:
            return json.loads(self.raw_body or b"{}")
        try:
            length = int(self.h.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length <= 0:
            self.raw_body = b"{}"
            return {}
        if length > MAX_BODY:
            raise ApiError(413, "too_large", "Request body is too large.")
        raw = self.h.rfile.read(length)
        self.raw_body = raw
        try:
            data = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            raise ApiError(400, "bad_json", "Request body must be JSON.")
        if not isinstance(data, dict):
            raise ApiError(400, "bad_json", "Request body must be an object.")
        return data

    def cookies(self) -> SimpleCookie:
        raw = self.h.headers.get("Cookie") or ""
        cookie = SimpleCookie()
        try:
            cookie.load(raw)
        except Exception:
            pass
        return cookie

    def bearer(self) -> str | None:
        header = self.h.headers.get("Authorization") or ""
        if header.lower().startswith("bearer "):
            return header[7:].strip()
        return None

    def same_origin(self) -> bool:
        origin = self.h.headers.get("Origin")
        if not origin:
            return True  # native clients do not send Origin
        allowed = set(config.allowed_origins())
        allowed.add(f"https://{self.h.headers.get('Host', '')}")
        allowed.add(f"http://{self.h.headers.get('Host', '')}")
        return origin.rstrip("/") in allowed

    # ------------------------------------------------------- principals
    def user(self, optional: bool = False):
        token = self.bearer()
        if not token:
            if optional:
                return None
            raise ApiError(401, "auth_required", "Sign in to continue.")
        payload = security.read_token(token, expected="user")
        if not payload:
            raise ApiError(401, "token_expired", "Your session expired. Refresh or sign in.")
        with db.db() as conn:
            row = conn.execute("SELECT * FROM users WHERE id=?", (payload.get("sub"),)).fetchone()
            if not row:
                raise ApiError(401, "auth_required", "Sign in to continue.")
            if row["status"] != "active":
                raise ApiError(403, "account_" + row["status"],
                               "This account is not active.")
            if not auth.session_user(conn, payload.get("sid"), row["id"]):
                raise ApiError(401, "session_revoked", "Your session ended. Sign in again.")
            return row

    def admin(self, permission: str | None = None) -> dict:
        cookie = self.cookies().get(config.ADMIN_COOKIE)
        token = self.bearer() or (cookie.value if cookie else None)
        principal = admin_service.authenticate(token)
        if permission:
            admin_service.require(principal, permission)
        return principal

    # ----------------------------------------------------------- routing
    def handle(self) -> None:
        try:
            self._route()
        except ApiError as exc:
            self.respond({"ok": False, "error": {"code": exc.code, "message": exc.message}})
            # rewrite status: respond() above used the default. Re-do cleanly.
            raise _AlreadyResponded(exc)
        except Exception as exc:  # never leak a stack trace to a client
            print(f"[api] unhandled {type(exc).__name__}: {exc}")
            self.respond({"ok": False, "error": {"code": "server_error",
                                                 "message": "The server could not complete that request."}})

    def _route(self) -> None:
        method, path = self.method, self.path
        if method == "OPTIONS":
            self.respond({"ok": True})
            return
        if config.is_production():
            # Behind Apache (cPanel/Passenger) or nginx, TLS is terminated at
            # the proxy and this header is the only way the process can know
            # the request was encrypted. An *absent* header therefore means
            # plain HTTP, not "unknown, allow": treating it as unknown let a
            # request that never went through the proxy skip the check.
            proto = (self.headers.get("X-Forwarded-Proto") or "").split(",")[0].strip().lower()
            if proto != "https":
                raise ApiError(400, "https_required", "This service requires HTTPS.")
        if not self.same_origin() and path.startswith(API_PREFIX):
            raise ApiError(403, "origin_denied", "This origin is not allowed.")

        # global maintenance blocks service changes but never bootstrap/login
        # ------------------------------------------------------------ auth
        if path == f"{API_PREFIX}/auth/register" and method == "POST":
            result = auth.register(self.body(), self.ip)
            self._user_session_cookies(result)
            return self.ok(result, 201)
        if path == f"{API_PREFIX}/auth/login" and method == "POST":
            result = auth.login(self.body(), self.ip)
            self._user_session_cookies(result)
            return self.ok(result)
        if path == f"{API_PREFIX}/auth/refresh" and method == "POST":
            payload = self.body()
            raw = payload.get("refresh_token") or self._cookie(config.USER_COOKIE)
            result = auth.refresh(raw or "", self.ip)
            self._user_session_cookies(result)
            return self.ok(result)
        if path == f"{API_PREFIX}/auth/logout" and method == "POST":
            payload = self.body()
            raw = payload.get("refresh_token") or self._cookie(config.USER_COOKIE)
            auth.logout(raw or "")
            self.clear_cookie(config.USER_COOKIE)
            return self.ok({"signed_out": True})
        if path == f"{API_PREFIX}/auth/logout-all" and method == "POST":
            user = self.user()
            payload = self.body()
            raw = payload.get("refresh_token") or self._cookie(config.USER_COOKIE)
            keep = None
            if raw:
                with db.db() as conn:
                    row = conn.execute("SELECT id FROM sessions WHERE refresh_hash=?",
                                       (security.hash_refresh(raw),)).fetchone()
                    keep = row["id"] if row else None
            count = auth.logout_all(user["id"], keep)
            self.clear_cookie(config.USER_COOKIE)
            return self.ok({"revoked": count})
        if path == f"{API_PREFIX}/auth/password/forgot" and method == "POST":
            return self.ok(auth.forgot(self.body(), self.ip))
        if path == f"{API_PREFIX}/auth/password/reset" and method == "POST":
            auth.reset(self.body(), self.ip)
            return self.ok({"reset": True})
        if path == f"{API_PREFIX}/auth/verify-email" and method == "POST":
            auth.verify_email(str(self.body().get("token") or ""), self.ip)
            return self.ok({"verified": True})

        # ------------------------------------------------------------ user
        if path == f"{API_PREFIX}/me" and method == "GET":
            user = self.user()
            with db.db() as conn:
                sub = conn.execute("SELECT * FROM subscriptions WHERE user_id=?",
                                   (user["id"],)).fetchone()
                sessions = auth.devices(user["id"], _session_id(self.bearer()))
            return self.ok({"user": auth.public_user(user),
                            "subscription": {
                                "plan": sub["plan"], "status": sub["status"],
                                "current_period_end": sub["current_period_end"]}
                            if sub else None,
                            "entitlement": access.snapshot(user),
                            "sessions": sessions})
        if path == f"{API_PREFIX}/me" and method == "PATCH":
            user = self.user()
            return self.ok({"user": auth.update_profile(user["id"], self.body())})
        if path == f"{API_PREFIX}/me/subscription" and method == "GET":
            user = self.user()
            with db.db() as conn:
                sub = conn.execute("SELECT * FROM subscriptions WHERE user_id=?",
                                   (user["id"],)).fetchone()
            return self.ok({"subscription": dict(sub) if sub else None})
        if path == f"{API_PREFIX}/me/entitlement" and method == "GET":
            user = self.user(optional=True)
            return self.ok({"entitlement": access.snapshot(
                user, device=self._device())})
        if path == f"{API_PREFIX}/me/market" and method == "GET":
            user = self.user(optional=True)
            return self.ok({"entitlement": access.snapshot(user, device=self._device()),
                            "market": access.market_catalog()})
        if path == f"{API_PREFIX}/me/market/order" and method == "POST":
            user = self.user()
            payload = self.body()
            kind = str(payload.get("kind") or "")
            tokens = payload.get("tokens") or payload.get("pack_tokens") or 0
            days = payload.get("subscription_days") or payload.get("days") or 0
            with db.db() as conn:
                order = access.create_purchase_order(
                    conn, user, kind, int(tokens or 0), int(days or 0))
            # A real gateway session next. This only stores the trackId on
            # the pending order; it grants nothing. The buyer pays at the
            # gateway, and the callback verifies before anything is given.
            pay_url = ""
            if payments.configured() and int(order.get("price_toman") or 0) > 0:
                session = payments.start_session(
                    order, "Fluentify " + str(order["kind"]) + " " + str(order["id"]))
                with db.db() as conn:
                    saved = access.set_order_provider(conn, order["id"], session["track_id"])
                order = saved
                pay_url = session["pay_url"]
            return self.ok({"order": order, "pay_url": pay_url,
                            "market": access.market_catalog()}, 201)
        if path == f"{API_PREFIX}/me/market/order/status" and method == "GET":
            user = self.user()
            oid = str((self.query.get("order") or [""])[0])[:128]
            with db.db() as conn:
                row = conn.execute(
                    "SELECT * FROM purchase_orders WHERE id=? AND user_id=?",
                    (oid, user["id"])).fetchone()
            if not row:
                raise ApiError(404, "order_not_found", "No such order.")
            return self.ok({"order": dict(row)})
        if path == f"{API_PREFIX}/market/callback" and method in ("GET", "POST"):
            # Zibal sends the payer back here with trackId and success.
            # The browser claim is never trusted: the server verifies with
            # Zibal first, checks the amount and the trackId, and only then
            # completes the order. A failed or unverified payment grants
            # nothing and leaves the order pending for a correct retry.
            params = {}
            if method == "GET":
                params = {k: (v or [""])[0] for k, v in self.query.items()}
            else:
                try:
                    params = self.body()
                except Exception:
                    params = {}
                if self.query:
                    merged = {k: (v or [""])[0] for k, v in self.query.items()}
                    merged.update(params or {})
                    params = merged
            oid = str(params.get("order") or params.get("orderId") or "")[:128]
            track_id = str(params.get("trackId") or params.get("track_id") or "")[:256]
            success = str(params.get("success") or "").strip()
            status_word = "pending"
            note = ""
            if success == "1" and track_id and oid:
                try:
                    verified = payments.verify(track_id)
                    amount_rial = int(verified.get("amount") or 0)
                    with db.db() as conn:
                        done = access.complete_paid_order(conn, oid, track_id, amount_rial)
                    status_word = "paid"
                    note = str(done.get("id") or oid)
                except ApiError as exc:
                    status_word = "failed"
                    note = exc.code
                except Exception:
                    status_word = "failed"
                    note = "payment_error"
            elif success == "0":
                status_word = "failed"
                note = "cancelled"
            self._market_return(status_word, oid, note)
            return
        if path == f"{API_PREFIX}/me/upgrade-request" and method == "POST":
            user = self.user()
            with db.db() as conn:
                queued = access.request_upgrade(conn, user, str(self.body().get("note") or ""))
            return self.ok({"request": queued,
                            "subscription": access.snapshot(user)["plan"]}, 201)
        if path == f"{API_PREFIX}/me/access-policy" and method == "GET":
            user = self.user(optional=True)
            return self.ok({"entitlement": access.snapshot(user, device=self._device())})
        if path == f"{API_PREFIX}/chat/quota" and method == "GET":
            user = self.user(optional=True)
            return self.ok({"chat": access.snapshot(
                user, device=self._device())["chat"]})
        if path == f"{API_PREFIX}/me/devices" and method == "GET":
            user = self.user()
            return self.ok({"devices": auth.devices(user["id"], _session_id(self.bearer()))})
        match = re.fullmatch(rf"{API_PREFIX}/me/devices/([A-Za-z0-9_-]+)", path)
        if match and method == "DELETE":
            user = self.user()
            auth.revoke_device(user["id"], match.group(1))
            return self.ok({"revoked": True})
        if path == f"{API_PREFIX}/me/password" and method == "POST":
            user = self.user()
            payload = self.body()
            token = self.bearer()
            session_id = (security.read_token(token or "") or {}).get("sid", "")
            raw = auth.change_password(user["id"], payload, session_id, self.ip)
            if raw:
                # This device stays signed in: its refresh credential is
                # replaced instead of dropped, so changing the password does
                # not throw the learner out of the account they just secured.
                self.cookie(config.USER_COOKIE, raw, config.REFRESH_TTL)
                result = {"changed": True}
                if self._wants_body_refresh():
                    result["refresh_token"] = raw
                return self.ok(result)
            self.clear_cookie(config.USER_COOKIE)
            return self.ok({"changed": True})

        # -------------------------------------------------------- bootstrap
        if path == f"{API_PREFIX}/app/bootstrap" and method == "GET":
            user = self.user(optional=True)
            return self.ok(appdata.bootstrap(user, self._platform(), self._version(),
                                             self._channel()))
        if path == f"{API_PREFIX}/app/config" and method == "GET":
            user = self.user(optional=True)
            with db.db() as conn:
                version, document = appdata.active_config(conn)
            return self.ok({"version": version, "document": document,
                            "account": auth.public_user(user) if user else None})
        if path == f"{API_PREFIX}/app/maintenance" and method == "GET":
            with db.db() as conn:
                _, document = appdata.active_config(conn)
            return self.ok(document["maintenance"])
        if path == f"{API_PREFIX}/app/announcements" and method == "GET":
            user = self.user(optional=True)
            return self.ok({"announcements": appdata.announcements_for(
                user["audience"] if user else None, self._platform())})

        # ---------------------------------------------------------- updates
        if path == f"{API_PREFIX}/app/updates/check" and method == "GET":
            return self.ok(appdata.check_update(self._platform(), self._version(),
                                                self._channel()))
        if path == f"{API_PREFIX}/app/releases" and method == "GET":
            with db.db() as conn:
                rows = conn.execute(
                    "SELECT * FROM releases WHERE status='published' ORDER BY version_code DESC"
                ).fetchall()
            return self.ok({"releases": [
                {k: r[k] for k in ("id", "platform", "channel", "version_name",
                                   "version_code", "minimum_version", "update_policy",
                                   "notes_en", "notes_fa", "download_url", "sha256",
                                   "file_size", "released_at")}
                for r in rows]})

        # ---------------------------------------------------------- content
        if path == f"{API_PREFIX}/content/manifest" and method == "GET":
            user = self.user(optional=True)
            return self.ok(appdata.content_manifest(user["audience"] if user else None))
        match = re.fullmatch(rf"{API_PREFIX}/content/packages/([A-Za-z0-9_-]+)", path)
        if match and method == "GET":
            user = self.user(optional=True)
            with db.db() as conn:
                pkg = appdata.package_for(conn, match.group(1))
            if not pkg or (pkg["audience"] not in ("all",
                            user["audience"] if user else "all")):
                raise ApiError(404, "not_found", "No such content package.")
            return self.ok({k: v for k, v in pkg.items() if k != "storage_path"})
        match = re.fullmatch(
            rf"{API_PREFIX}/content/packages/([A-Za-z0-9_-]+)/files/([A-Za-z0-9_.-]+)", path)
        if match and method == "GET":
            self._content_file(match.group(1), match.group(2))
            return

        # ------------------------------------------------------------- sync
        if path == f"{API_PREFIX}/sync/push" and method == "POST":
            user = self.user()
            return self.ok(sync.push(user["id"], self.body()))
        if path == f"{API_PREFIX}/sync/pull" and method == "GET":
            user = self.user()
            try:
                since = int((self.query.get("since") or ["0"])[0])
            except ValueError:
                since = 0
            return self.ok(sync.pull(user["id"], since))
        if path == f"{API_PREFIX}/sync/status" and method == "GET":
            user = self.user()
            return self.ok(sync.status(user["id"]))

        # ----------------------------------------------------- intelligence
        if path == f"{API_PREFIX}/intelligence/learning/chat" and method == "POST":
            user = self.user()
            return self.ok(ai_service.learning_chat(user, self.body()))
        if path == f"{API_PREFIX}/intelligence/assessment/blueprint" and method == "GET":
            self.user()
            bank = ai_assessment_engine.bank()
            return self.ok({
                "version": bank.get("version"),
                "blueprint": bank.get("blueprint"),
                "bands": bank.get("bands"),
                "skills": bank.get("skills"),
                "writing_scale": bank.get("writingScale"),
                "rubric": bank.get("rubric"),
                "caveat": bank.get("caveat"),
                "scoring": "Objective answers are scored in Python; placement is the engine's.",
            })
        if path == f"{API_PREFIX}/intelligence/assessment/sessions" and method == "POST":
            user = self.user()
            return self.ok(ai_assessment_sessions.create(user, self.body()), 201)
        match = re.fullmatch(
            rf"{API_PREFIX}/intelligence/assessment/sessions/([A-Za-z0-9_-]+)", path)
        if match and method == "GET":
            user = self.user()
            return self.ok(ai_assessment_sessions.get(user, match.group(1)))
        match = re.fullmatch(
            rf"{API_PREFIX}/intelligence/assessment/sessions/([A-Za-z0-9_-]+)/answer", path)
        if match and method == "POST":
            user = self.user()
            return self.ok(ai_assessment_sessions.answer(user, match.group(1), self.body()))
        match = re.fullmatch(
            rf"{API_PREFIX}/intelligence/assessment/sessions/([A-Za-z0-9_-]+)/finish", path)
        if match and method == "POST":
            user = self.user()
            return self.ok(ai_assessment_sessions.finish(user, match.group(1)))
        if path == f"{API_PREFIX}/intelligence/assessment/evaluate" and method == "POST":
            user = self.user()
            return self.ok(ai_assessment.evaluate(user, self.body(), admin=False))
        # The finished paper, submitted with the answers it was marked from.
        # Python re-marks it, DeepSeek diagnoses the same evidence, and both are
        # stored against the account (or the page's own install key). The level
        # in the response is the engine's, never the model's and never the
        # page's.
        if path == f"{API_PREFIX}/intelligence/assessment/sitting" and method == "POST":
            body = self.body()
            user = self.user(optional=True)
            if user is not None:
                audience = str(user["audience"] or "adult")
                if audience != "adult":
                    raise ApiError(403, "not_available",
                                   "The assessment evaluator is for adult accounts.")
                owner = "user:" + str(user["id"])
            else:
                key = str(body.get("k") or "").strip()
                if not re.fullmatch(r"[A-Za-z0-9_-]{8,64}", key):
                    raise ApiError(401, "auth_required",
                                   "Sign in, or send this install's sync key.")
                owner, audience = "device:" + key, "adult"
            return self.ok(ai_assessment_sitting.submit(owner, body, audience=audience))
        # -------------------------------------------------- the study plan
        # One compact DeepSeek call per completed assessment, validated here
        # before it is stored or shown. An account is preferred; the page's own
        # sync key stands in on an install with no account, which is the same
        # anonymous identity its quest sync already uses.
        if path == f"{API_PREFIX}/study-plan" and method == "POST":
            body = self.body()
            user = self.user(optional=True)
            if user is not None:
                audience = str(user["audience"] or "adult")
                if audience != "adult":
                    raise ApiError(403, "not_available",
                                   "Study plans are for adult accounts.")
                owner = "user:" + str(user["id"])
            else:
                key = str(body.get("k") or "").strip()
                if not re.fullmatch(r"[A-Za-z0-9_-]{8,64}", key):
                    raise ApiError(401, "auth_required",
                                   "Sign in, or send this install's sync key.")
                owner, audience = "device:" + key, "adult"
            result = body.get("result")
            if not isinstance(result, dict):
                raise ApiError(400, "invalid_assessment",
                               "Send the completed assessment result.")
            return self.ok(ai_study_plan.ensure(owner, result, audience=audience))
        if path == f"{API_PREFIX}/intelligence/admin/chat" and method == "POST":
            principal = self.admin("dashboard.read")
            return self.ok(ai_service.admin_chat(principal, self.body()))
        if path == f"{API_PREFIX}/intelligence/developer/chat" and method == "POST":
            principal = self.admin()
            return self.ok(ai_service.developer_chat(principal, self.body()))
        if path == f"{API_PREFIX}/intelligence/assessment/admin/evaluate" and method == "POST":
            principal = self.admin("users.read")
            return self.ok(ai_assessment.evaluate(principal, self.body(), admin=True))
        if path == f"{API_PREFIX}/intelligence/usage" and method == "GET":
            self.admin("dashboard.read")
            try:
                days = int((self.query.get("days") or ["7"])[0] or 7)
            except ValueError:
                days = 7
            return self.ok(ai_usage.summary(days))
        if path == f"{API_PREFIX}/intelligence/admin/reports" and method == "GET":
            principal = self.admin("dashboard.read")
            return self.ok(ai_service.reports(principal))
        if path == f"{API_PREFIX}/intelligence/admin/health" and method == "GET":
            self.admin("dashboard.read")
            return self.ok({**ai_provider.health(), "knowledge": ai_knowledge.stats(),
                            "prompt_versions": ai_prompts.VERSIONS})
        if path == f"{API_PREFIX}/intelligence/admin/tools" and method == "GET":
            self.admin("dashboard.read")
            return self.ok({"tools": ai_tools.catalogue("admin")})
        if path == f"{API_PREFIX}/intelligence/admin/alerts" and method == "GET":
            self.admin("audit.read")
            return self.ok({"alerts": ai_security.list_alerts(
                (self.query.get("status") or ["open"])[0], 50)})
        match = re.fullmatch(rf"{API_PREFIX}/intelligence/admin/alerts/([A-Za-z0-9_-]+)", path)
        if match and method == "PATCH":
            principal = self.admin("audit.read")
            return self.ok(ai_security.set_status(
                match.group(1), str(self.body().get("status") or ""), principal))
        if path == f"{API_PREFIX}/intelligence/admin/detect" and method == "POST":
            self.admin("audit.read")
            return self.ok(ai_security.detect())
        if path == f"{API_PREFIX}/intelligence/admin/actions" and method == "GET":
            principal = self.admin("dashboard.read")
            return self.ok({"actions": ai_actions.list_actions(principal)})
        if path == f"{API_PREFIX}/intelligence/admin/actions" and method == "POST":
            principal = self.admin()
            return self.ok(ai_actions.prepare(principal, self.body(), self.ip), 201)
        match = re.fullmatch(
            rf"{API_PREFIX}/intelligence/admin/actions/([A-Za-z0-9_-]+)/confirm", path)
        if match and method == "POST":
            principal = self.admin()
            payload = self.body()
            return self.ok(ai_actions.execute(principal, match.group(1),
                                              str(payload.get("token") or ""), self.ip))

        # ------------------------------------------------------------ admin
        if path == f"{API_PREFIX}/admin/login" and method == "POST":
            payload = self.body()
            result = admin_service.login(payload, self.ip)
            self.cookie(config.ADMIN_COOKIE, result["access_token"],
                        int(result["expires_in"]), path="/")
            result.pop("refresh_token", None)
            return self.ok(result)
        if path == f"{API_PREFIX}/admin/logout" and method == "POST":
            principal = self.admin()
            admin_service.logout(principal)
            self.clear_cookie(config.ADMIN_COOKIE)
            return self.ok({"signed_out": True})
        if path == f"{API_PREFIX}/admin/me" and method == "GET":
            principal = self.admin()
            return self.ok({"admin": {k: v for k, v in principal.items()
                                      if k != "session_id"}})
        if path == f"{API_PREFIX}/admin/mfa/enrol" and method == "POST":
            principal = self.admin()
            return self.ok(admin_service.enrol_mfa(principal))
        if path == f"{API_PREFIX}/admin/dashboard" and method == "GET":
            self.admin("dashboard.read")
            return self.ok(admin_service.dashboard())
        if path == f"{API_PREFIX}/admin/users" and method == "GET":
            self.admin("users.read")
            principal = self.admin()
            return self.ok(admin_service.list_users(
                (self.query.get("q") or [""])[0], (self.query.get("status") or [""])[0],
                int((self.query.get("limit") or ["50"])[0] or 50),
                int((self.query.get("offset") or ["0"])[0] or 0), principal["role"]))
        match = re.fullmatch(rf"{API_PREFIX}/admin/users/([A-Za-z0-9_-]+)", path)
        if match:
            principal = self.admin()
            if method == "GET":
                admin_service.require(principal, "users.read")
                return self.ok({"user": admin_service.get_user(match.group(1), principal["role"])})
            if method == "PATCH":
                admin_service.require(principal, "users.manage")
                payload = self.body()
                if payload.get("status"):
                    return self.ok({"user": admin_service.set_user_status(
                        principal, match.group(1), payload["status"], self.ip)})
                if "subscription" in payload and isinstance(payload["subscription"], dict):
                    admin_service.require(principal, "users.subscription")
                    return self.ok(admin_service.set_subscription(
                        principal, match.group(1), payload["subscription"], self.ip))
                raise ApiError(400, "nothing_to_change", "No supported change was supplied.")
            if method == "DELETE":
                admin_service.require(principal, "users.delete")
                admin_service.soft_delete(principal, match.group(1), self.ip)
                return self.ok({"deleted": True})
        match = re.fullmatch(rf"{API_PREFIX}/admin/users/([A-Za-z0-9_-]+)/access", path)
        if match:
            principal = self.admin("users.subscription")
            if method == "PUT":
                payload = self.body()
                return self.ok(access.set_developer_grant(
                    principal, match.group(1), bool(payload.get("developer")), self.ip))
            if method == "GET":
                user_id = match.group(1)
                with db.db() as conn:
                    row = conn.execute("SELECT id FROM users WHERE id=?", (user_id,)).fetchone()
                    if not row:
                        raise ApiError(404, "not_found", "No such account.")
                    dev = access.has_developer_grant(conn, user_id)
                return self.ok({"user_id": user_id, "developer": dev})
        if path == f"{API_PREFIX}/admin/upgrade-requests" and method == "GET":
            self.admin("users.read")
            with db.db() as conn:
                rows = conn.execute(
                    "SELECT * FROM upgrade_requests ORDER BY created_at DESC LIMIT 100"
                ).fetchall()
            return self.ok({"requests": [dict(r) for r in rows]})
        match = re.fullmatch(rf"{API_PREFIX}/admin/users/([A-Za-z0-9_-]+)/sessions", path)
        if match and method == "DELETE":
            principal = self.admin("users.sessions")
            admin_service.revoke_sessions(principal, match.group(1), self.ip)
            return self.ok({"revoked": True})

        if path == f"{API_PREFIX}/admin/app/config" and method == "GET":
            self.admin("config.read")
            with db.db() as conn:
                version, document = appdata.active_config(conn)
            return self.ok({"version": version, "document": document,
                            "history": appdata.list_configs()})
        if path == f"{API_PREFIX}/admin/app/config" and method == "PUT":
            principal = self.admin("config.write")
            payload = self.body()
            document = payload.get("document")
            if document is None:
                raise ApiError(400, "invalid_config", "document is required.")
            saved = appdata.publish_config(principal, document,
                                           str(payload.get("notes") or ""), self.ip)
            return self.ok(saved)
        if path == f"{API_PREFIX}/admin/app/config/rollback" and method == "POST":
            principal = self.admin("config.write")
            try:
                version = int(self.body().get("version"))
            except (TypeError, ValueError):
                raise ApiError(400, "invalid_version", "version is required.")
            return self.ok(appdata.rollback_config(principal, version, self.ip))

        if path == f"{API_PREFIX}/admin/features" and method == "GET":
            self.admin("flags.read")
            return self.ok({"features": appdata.all_flags()})
        match = re.fullmatch(rf"{API_PREFIX}/admin/features/([A-Za-z0-9_]+)", path)
        if match and method == "PUT":
            principal = self.admin("flags.write")
            return self.ok({"feature": appdata.update_flag(
                principal, match.group(1), self.body(), self.ip)})

        if path == f"{API_PREFIX}/admin/announcements" and method == "GET":
            self.admin("announcements.read")
            return self.ok({"announcements": appdata.announcements_for(
                None, self._platform(), include_inactive=True)})
        if path == f"{API_PREFIX}/admin/announcements" and method == "POST":
            principal = self.admin("announcements.write")
            return self.ok(appdata.create_announcement(principal, self.body(), self.ip), 201)
        match = re.fullmatch(rf"{API_PREFIX}/admin/announcements/([A-Za-z0-9_-]+)", path)
        if match and method == "PATCH":
            principal = self.admin("announcements.write")
            appdata.set_announcement_active(principal, match.group(1),
                                            bool(self.body().get("active")), self.ip)
            return self.ok({"updated": True})

        if path == f"{API_PREFIX}/admin/releases" and method == "GET":
            self.admin("releases.read")
            with db.db() as conn:
                rows = conn.execute("SELECT * FROM releases ORDER BY created_at DESC").fetchall()
            return self.ok({"releases": [dict(r) for r in rows]})
        if path == f"{API_PREFIX}/admin/releases" and method == "POST":
            principal = self.admin("releases.write")
            return self.ok(appdata.create_release(principal, self.body(), self.ip), 201)

        if path == f"{API_PREFIX}/admin/content/packages" and method == "GET":
            self.admin("content.read")
            with db.db() as conn:
                rows = conn.execute(
                    "SELECT * FROM content_packages ORDER BY created_at DESC LIMIT 100"
                ).fetchall()
            return self.ok({"packages": [
                {"id": r["id"], "version": r["version"], "category": r["category"],
                 "audience": r["audience"], "size": r["size"], "sha256": r["sha256"],
                 "status": r["status"], "published_at": r["published_at"]} for r in rows]})
        if path == f"{API_PREFIX}/admin/content/packages" and method == "POST":
            principal = self.admin("content.write")
            return self.ok(appdata.publish_content(principal, self.body(), self.ip), 201)
        match = re.fullmatch(rf"{API_PREFIX}/admin/content/packages/([A-Za-z0-9_-]+)", path)
        if match and method == "PATCH":
            principal = self.admin("content.write")
            payload = self.body()
            if not payload.get("status"):
                raise ApiError(400, "missing_status", "status is required.")
            return self.ok(appdata.set_package_status(
                principal, match.group(1), str(payload["status"]), self.ip))

        if path == f"{API_PREFIX}/admin/audit-logs" and method == "GET":
            self.admin("audit.read")
            return self.ok(admin_service.audit_logs(
                int((self.query.get("limit") or ["100"])[0] or 100),
                int((self.query.get("offset") or ["0"])[0] or 0),
                (self.query.get("action") or [""])[0]))
        if path == f"{API_PREFIX}/admin/admins" and method == "GET":
            self.admin("admins.read")
            return self.ok({"admins": admin_service.list_admins()})
        if path == f"{API_PREFIX}/admin/admins" and method == "POST":
            principal = self.admin("admins.write")
            payload = self.body()
            created = admin_service.create_admin(
                str(payload.get("email") or ""), str(payload.get("password") or ""),
                str(payload.get("name") or "Administrator"),
                str(payload.get("role") or "analyst"), principal)
            return self.ok({"admin": created}, 201)

        raise ApiError(404, "not_found", "No such endpoint.")

    def _user_session_cookies(self, result: dict) -> None:
        raw = result.get("refresh_token")
        if raw:
            self.cookie(config.USER_COOKIE, raw, int(result.get("refresh_expires_in", 0)))
            result["refresh_in_cookie"] = True
        if not self._wants_body_refresh():
            result.pop("refresh_token", None)

    def _wants_body_refresh(self) -> bool:
        # The Android client names itself and needs the refresh token in the
        # body because its page is served from appassets, a different origin.
        return (self.headers.get("X-Fluentify-Client") or "").lower() == "android"

    def _cookie(self, name: str) -> str | None:
        item = self.cookies().get(name)
        return item.value if item else None

    def _content_file(self, pkg_id: str, name: str) -> None:
        if name not in appdata.PUBLISHABLE_FILES:
            raise ApiError(404, "not_found", "No such content file.")
        with db.db() as conn:
            pkg = appdata.package_for(conn, pkg_id)
        if not pkg:
            raise ApiError(404, "not_found", "No such content package.")
        known = {f["name"]: f for f in pkg["manifest"].get("files", [])}
        if name not in known:
            raise ApiError(404, "not_found", "That file is not part of the package.")
        path = Path(pkg["storage_path"]) / name
        if not path.is_file():
            raise ApiError(404, "not_found", "The packaged file is missing.")
        self.h._finish(path.read_bytes(), "application/json; charset=utf-8", 0,
                       no_store=True)

    def _device(self) -> str:
        raw = (self.headers.get("X-Fluentify-Device") or "").strip()
        return raw[:64] if re.fullmatch(r"[A-Za-z0-9_-]{6,64}", raw or "") else ""

    def _platform(self) -> str:
        value = (self.headers.get("X-Fluentify-Platform") or
                 (self.query.get("platform") or ["web"])[0]).lower()
        return value if value in ("web", "android") else "web"

    def _version(self) -> str:
        value = (self.headers.get("X-Fluentify-Version") or
                 (self.query.get("version") or ["1.0.0"])[0])
        return value if re.fullmatch(r"\d+\.\d+\.\d+", value or "") else "1.0.0"

    def _market_return(self, status_word: str, order_id: str, note: str) -> None:
        """The page a payer lands on after Zibal. Small, Persian, no secrets."""
        if status_word == "paid":
            title = "پرداخت انجام شد"
            body = "خریدت کامل شد. بازارچه را باز کن تا توکن‌ها یا اشتراکت را ببینی."
        elif status_word == "failed":
            title = "پرداخت کامل نشد"
            body = "این پرداخت تأیید نشد و چیزی اضافه نشد. می‌توانی از بازارچه دوباره تلاش کنی."
        else:
            title = "بازارچه"
            body = "وضعیت پرداخت معلوم نیست. بازارچه را باز کن و سفارش را ببین."
        html = ("<!doctype html><html lang=\"fa\" dir=\"rtl\"><head><meta charset=\"utf-8\">"
                "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
                "<title>" + title + "</title></head><body style=\"font-family:system-ui,sans-serif;"
                "text-align:center;padding:48px 20px;color:#1d2433\">"
                "<h1 style=\"font-size:22px\">" + title + "</h1>"
                "<p style=\"font-size:15px;line-height:1.8\">" + body + "</p>"
                "<p><a href=\"/\" style=\"color:#7a5a12;font-weight:700\">بازگشت به فلوئنتیفای</a></p>"
                "</body></html>")
        raw = html.encode("utf-8")
        h = self.h
        h.send_response(200)
        h.send_header("Content-Type", "text/html; charset=utf-8")
        h.send_header("Cache-Control", "no-store")
        h.send_header("X-Content-Type-Options", "nosniff")
        h.send_header("Content-Length", str(len(raw)))
        h.end_headers()
        h.wfile.write(raw)

    def _channel(self) -> str:
        value = (self.query.get("channel") or ["stable"])[0]
        return value if value in ("development", "beta", "stable") else "stable"

    def ok(self, data, status: int = 200) -> None:
        payload = {"ok": True, "data": data}
        self.respond(payload, status)


class _AlreadyResponded(Exception):
    pass


def handle(handler) -> bool:
    """Route a request if it belongs to this service.

    Returns True when it was handled, so webapp.Handler can leave its own
    static routing untouched for everything else.
    """
    path = urlparse(handler.path).path
    if path == "/health/live":
        handler._finish(json.dumps({"status": "ok"}).encode(), "application/json",
                        0, 200, no_store=True)
        return True
    if path == "/health/ready":
        try:
            with db.db() as conn:
                conn.execute("SELECT 1").fetchone()
            payload = {"status": "ready", "database": "ok",
                       "environment": config.environment()}
            status = 200
        except Exception:
            payload = {"status": "not_ready", "database": "error"}
            status = 503
        handler._finish(json.dumps(payload).encode(), "application/json", 0,
                        status, no_store=True)
        return True
    if path.startswith(API_PREFIX) or path.startswith("/api/v1"):
        router = Router(handler)
        try:
            router._route()
        except ApiError as exc:
            router.respond({"ok": False, "error": {"code": exc.code,
                                                   "message": exc.message}}, exc.status)
        except Exception as exc:
            print(f"[api] unhandled {type(exc).__name__}: {exc}")
            router.respond({"ok": False, "error": {"code": "server_error",
                                                   "message": "The server could not complete that request."}},
                           500)
        return True
    return False
