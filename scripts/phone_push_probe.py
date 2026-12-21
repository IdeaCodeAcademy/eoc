"""Operator-only Odoo 20 shell probe for a dedicated, single-device test user."""

import hashlib
import json
import re
import secrets
from urllib.parse import urlsplit

PROVIDERS = {"fcm.googleapis.com": "/fcm/send/", "web.push.apple.com": "/"}


def target(env, database, origin, login):
    if not database or database != env.cr.dbname or not login:
        raise ValueError("Check the disposable database and test login")
    site = urlsplit(origin)
    https = (site.scheme == "https" and site.hostname and site.username is None
             and origin == "https://" + site.netloc)
    local_qa = (database, login, origin) == ("eoc_phone", "phone_eoc", "http://localhost:18069")
    if not (https or local_qa) or env["mail.push"].get_base_url() != origin:
        raise ValueError("Expected the approved HTTPS origin or the dedicated ADB loopback target")
    users = env["res.users"].search([("login", "=", login)], limit=2)
    if len(users) != 1:
        raise ValueError("Expected one active test user")
    devices = env["mail.push.device"].search([("partner_id", "=", users.partner_id.id)], limit=2)
    if len(devices) != 1:
        raise ValueError("Expected one isolated test subscription")
    endpoint = devices.endpoint
    url = urlsplit(endpoint)
    prefix = PROVIDERS.get(url.netloc)
    if (not prefix or not endpoint.startswith("https://" + url.netloc + prefix)
            or not re.fullmatch(r"[A-Za-z0-9_:.~-]+", endpoint[len("https://" + url.netloc + prefix):])):
        raise ValueError("Unsupported provider endpoint")
    return devices, url.netloc, hashlib.sha256(endpoint.encode()).hexdigest()


class SinglePost:
    """Keep the provider response private and refuse redirects or repeated sends."""

    def __init__(self, session, endpoint):
        self.session = session
        self.endpoint = endpoint
        self.attempted = False
        self.status = None

    def post(self, url, **kwargs):
        if self.attempted or url != self.endpoint:
            raise ValueError("Unexpected push destination or duplicate send")
        self.attempted = True
        response = self.session.post(url, allow_redirects=False, **kwargs)
        self.status = response.status_code
        # Stop before the Odoo helper logs an endpoint or an error body.
        if self.status != 201:
            raise ValueError("Provider did not accept the request")
        return response


def probe(env, database, origin, login, *, send_to=None):
    from odoo import release
    from odoo.addons.mail.tools.web_push import push_to_end_point
    from requests import RequestException, Session

    if release.version != "20.0":
        raise ValueError("Requires the reviewed Odoo 20.0 series")
    device, provider, fingerprint = target(env, database, origin, login)
    config = env["ir.config_parameter"]
    private = config.get_str("mail.web_push_vapid_private_key")
    public = config.get_str("mail.web_push_vapid_public_key")
    if not private or not public or not device.keys:
        raise ValueError("Missing subscription or existing VAPID configuration")
    report = {"provider": provider, "provider_status": "NOT_SENT", "phone_receipt": "UNVERIFIED"}
    if send_to is None:
        return {**report, "subscription_sha256": fingerprint}
    if send_to != fingerprint:
        raise ValueError("Subscription changed or not selected")
    code = secrets.token_hex(4)
    payload = json.dumps({"title": "EOC test " + code, "options": {
        "body": "Disposable Odoo notification check", "tag": "eoc-" + code, "silent": True}})
    with Session() as session:
        session.trust_env = False
        post = SinglePost(session, device.endpoint)
        try:
            push_to_end_point(origin, {"id": device.id, "endpoint": device.endpoint, "keys": device.keys},
                              payload, private, public, post)
        except (RequestException, ValueError, TypeError, KeyError):
            # The original exception may include a private subscription URL.
            report["transport_error"] = True
        report["http_status"] = post.status
        if post.status == 201:
            report.update(provider_status="ACCEPTED", expected_code=code)
        elif post.status is not None:
            report["provider_status"] = "REJECTED"
        elif post.attempted:
            report["provider_status"] = "UNKNOWN"
        return report
