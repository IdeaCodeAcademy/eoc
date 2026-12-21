"""Offline routing and single-send guards. No provider access."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from scripts.phone_push_probe import SinglePost, target


class PhonePushTests(unittest.TestCase):
    def setUp(self):
        self.endpoint = "https://fcm.googleapis.com/fcm/send/test"
        self.origin = "https://test.example.invalid"
        self.env = Mock()
        self.env.cr.dbname = "demo"
        self.devices = Mock()
        self.devices.endpoint = self.endpoint
        self.env.__getitem__ = Mock(side_effect={
            "mail.push": Mock(get_base_url=Mock(return_value=self.origin)),
            "res.users": Mock(search=Mock(return_value=self.users())),
            "mail.push.device": Mock(search=Mock(return_value=self.devices)),
        }.__getitem__)
        self.devices.__len__ = Mock(return_value=1)

    @staticmethod
    def users():
        users = Mock(partner_id=SimpleNamespace(id=8))
        users.__len__ = Mock(return_value=1)
        return users

    def test_preview_selects_test_partner(self):
        _, host, fingerprint = target(self.env, "demo", self.origin, "test")
        self.assertEqual(host, "fcm.googleapis.com")
        self.assertEqual(len(fingerprint), 64)
        self.env["mail.push.device"].search.assert_called_once_with([("partner_id", "=", 8)], limit=2)

    def test_only_dedicated_android_loopback_is_allowed_without_https(self):
        self.env.cr.dbname = "eoc_phone"
        site = "http://localhost:18069"
        self.env["mail.push"].get_base_url.return_value = site
        target(self.env, "eoc_phone", site, "phone_eoc")
        with self.assertRaises(ValueError):
            target(self.env, "eoc_phone", site, "other")
        for other in ("http://localhost:8069", "http://example.invalid:18069"):
            self.env["mail.push"].get_base_url.return_value = other
            with self.assertRaises(ValueError):
                target(self.env, "eoc_phone", other, "phone_eoc")

    def test_wrong_scope(self):
        for db, site in (("other", self.origin), ("demo", "https://other.invalid")):
            with self.assertRaises(ValueError):
                target(self.env, db, site, "test")
        for count in (0, 2):
            self.devices.__len__.return_value = count
            with self.assertRaises(ValueError):
                target(self.env, "demo", self.origin, "test")

    def test_unknown_providers_and_redirects(self):
        for endpoint in ("http://fcm.googleapis.com/fcm/send/test", "https://fcm.googleapis.com@other/test",
                         "https://web.push.apple.com.evil.invalid/test", self.endpoint + "?query"):
            self.devices.endpoint = endpoint
            with self.assertRaises(ValueError):
                target(self.env, "demo", self.origin, "test")
        session = Mock()
        session.post.return_value.status_code = 302
        sender = SinglePost(session, self.endpoint)
        with self.assertRaises(ValueError):
            sender.post(self.endpoint)
        session.post.assert_called_once_with(self.endpoint, allow_redirects=False)

    def test_no_second_attempt_even_on_timeout(self):
        session = Mock()
        sender = SinglePost(session, self.endpoint)
        with self.assertRaises(ValueError):
            sender.post(self.endpoint + "other")
        session.post.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            sender.post(self.endpoint)
        with self.assertRaises(ValueError):
            sender.post(self.endpoint)
        self.assertEqual(session.post.call_count, 1)
