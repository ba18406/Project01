"""Headless tests for the account service."""

import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import users


PASSWORD = "sample password for tests"
NEW_PASSWORD = "replacement password for tests"


class StoreTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.base = Path(directory.name)
        self.path = self.base / "data" / "users.json"
        self.store = users.UserStore(self.path)
        self.assertTrue(self.store.needs_setup())
        self.store.setup("Élodie Admin", "Owner", PASSWORD)
        self.session = self.store.authenticate("owner", PASSWORD)

    def profile(self, name="Reader", username="reader", role=users.STANDARD,
                active=True, permissions=("Reports",)):
        return users.validate_profile(name, username, role, active, permissions)

    def add_reader(self):
        self.store.add(self.session, self.profile(), PASSWORD)
        return self.store.authenticate("reader", PASSWORD)

    def test_setup_and_persistence(self):
        self.assertFalse(self.store.needs_setup())
        with self.assertRaises(users.AccountError):
            self.store.setup("Second", "second", PASSWORD)
        self.add_reader()
        raw = self.path.read_text(encoding="utf-8")
        self.assertIn("Élodie", raw)
        self.assertNotIn(PASSWORD, raw)
        first, second = json.loads(raw)["accounts"]
        self.assertEqual(first["iterations"], users.ITERATIONS)
        self.assertNotEqual(first["salt"], second["salt"])
        self.assertNotEqual(first["password_hash"], second["password_hash"])
        reopened = users.UserStore(self.path)
        session = reopened.authenticate("  OWNER  ", PASSWORD)
        self.assertEqual(reopened.navigation(session)[0].full_name, "Élodie Admin")

    def test_login_password_reset_and_logout(self):
        reader = self.add_reader()
        with self.assertRaises(users.AccountError):
            self.store.authenticate("reader", PASSWORD + " ")
        self.store.reset_password(self.session, "reader", NEW_PASSWORD)
        with self.assertRaises(users.AccountError):
            self.store.navigation(reader)
        with self.assertRaises(users.AccountError):
            self.store.authenticate("reader", PASSWORD)
        reader = self.store.authenticate("reader", NEW_PASSWORD)
        self.store.logout(reader)
        with self.assertRaises(users.AccountError):
            self.store.navigation(reader)
        self.store.set_active(self.session, "reader", False)
        with self.assertRaises(users.AccountError):
            self.store.authenticate("reader", NEW_PASSWORD)
        self.store.set_active(self.session, "reader", True)
        self.assertTrue(self.store.authenticate("reader", NEW_PASSWORD))

    def test_permissions_and_protected_operations(self):
        reader = self.add_reader()
        self.assertEqual(self.store.navigation(reader)[1], ("Reports",))
        self.store.require_window(reader, "Reports")
        for name in ("User Management", "Settings", "Unknown"):
            with self.subTest(window=name), self.assertRaises(users.AccountError):
                self.store.require_window(reader, name)
        for name in users.WINDOWS:
            self.store.require_window(self.session, name)
        for operation, args in (
            (self.store.list_accounts, ()),
            (self.store.add, (self.profile(), PASSWORD)),
            (self.store.edit, ("owner", self.profile())),
            (self.store.delete, ("owner",)),
            (self.store.set_active, ("owner", False)),
            (self.store.reset_password, ("owner", NEW_PASSWORD)),
            (self.store.export_excel, (self.base / "denied.xlsx",)),
            (self.store.preview_import, (self.base / "denied.xlsx",)),
            (self.store.apply_import, (None,)),
        ):
            with self.subTest(operation=operation.__name__), self.assertRaisesRegex(users.AccountError, "Only administrators"):
                operation(reader, *args)
        self.store.edit(self.session, "reader", self.profile(permissions=("Settings",)))
        with self.assertRaises(users.AccountError):
            self.store.require_window(reader, "Reports")
        self.store.require_window(reader, "Settings")

    def test_validation_and_last_active_admin(self):
        for kwargs in (
            {"name": ""}, {"username": "invalid name"}, {"role": "root"},
            {"permissions": ("User Management",)}, {"permissions": ("Other",)},
            {"permissions": ("Reports", "Reports")}, {"active": "Active"},
        ):
            with self.subTest(values=kwargs), self.assertRaises(users.AccountError):
                self.profile(**kwargs)
        with self.assertRaisesRegex(users.AccountError, "already in use"):
            self.store.add(self.session, self.profile(username="OWNER"), PASSWORD)
        with self.assertRaises(users.AccountError):
            self.store.add(self.session, self.profile(), "short")
        for operation, args in (
            (self.store.delete, ("owner",)),
            (self.store.set_active, ("owner", False)),
            (self.store.edit, ("owner", self.profile(username="owner"))),
        ):
            with self.subTest(operation=operation.__name__), self.assertRaisesRegex(users.AccountError, "active administrator"):
                operation(self.session, *args)
        self.store.add(self.session, self.profile(username="backup", role=users.ADMIN), PASSWORD)
        self.store.delete(self.session, "owner")
        with self.assertRaises(users.AccountError):
            self.store.navigation(self.session)
        self.assertTrue(self.store.authenticate("backup", PASSWORD))

    def test_corrupted_store_fails_closed(self):
        for malformed in ('{"version": 2, "accounts": []}', '{"version": 2, "version": 2}', '{'):
            self.path.write_text(malformed, encoding="utf-8")
            with self.subTest(data=malformed), self.assertRaisesRegex(users.AccountError, "Invalid account file"):
                self.store.needs_setup()
            with self.assertRaises(users.AccountError):
                self.store.setup("Replacement", "replacement", PASSWORD)
            self.assertEqual(self.path.read_text(encoding="utf-8"), malformed)

    def test_failed_atomic_replace_keeps_original(self):
        initial = self.path.read_bytes()
        with patch.object(users.os, "replace", side_effect=OSError("write failed")):
            with self.assertRaisesRegex(users.AccountError, "write failed"):
                self.store.add(self.session, self.profile(), PASSWORD)
        self.assertEqual(self.path.read_bytes(), initial)
        self.assertEqual(list(self.path.parent.glob(".users-*")), [])


@unittest.skipUnless(importlib.util.find_spec("openpyxl"), "openpyxl is unavailable")
class ExcelTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.base = Path(directory.name)
        self.store = users.UserStore(self.base / "users.json")
        self.store.setup("Owner", "owner", PASSWORD)
        self.session = self.store.authenticate("owner", PASSWORD)
        self.workbook_path = self.base / "account-test.xlsx"

    def workbook(self, *rows, headers=users.HEADERS):
        from openpyxl import Workbook

        workbook = Workbook()
        workbook.active.title = "Accounts"
        workbook.active.append(headers)
        for row in rows:
            workbook.active.append(row)
        workbook.save(self.workbook_path)
        workbook.close()

    def row(self, name="Reader", username="reader", role=users.STANDARD,
            status="Active", grants=("No", "No", "Yes", "No")):
        return (name, username, role, status, *grants)

    def test_export_is_metadata_only_and_round_trips(self):
        from openpyxl import load_workbook

        profile = users.validate_profile("=2+2", "reader", users.STANDARD, True, ("Reports",))
        self.store.add(self.session, profile, PASSWORD)
        self.store.export_excel(self.session, self.workbook_path)
        workbook = load_workbook(self.workbook_path)
        with self.addCleanup(workbook.close) if False else self.subTest("export contents"):
            rows = list(workbook["Accounts"].values)
            self.assertEqual(rows[0], users.HEADERS)
            self.assertEqual(rows[2], self.row(name="=2+2"))
            self.assertEqual(workbook["Accounts"]["A3"].data_type, "s")
            self.assertNotIn(PASSWORD, repr(rows))
        workbook.close()
        self.assertEqual(self.store.preview_import(self.session, self.workbook_path).changes, ())

    def test_import_preview_confirmation_and_pending_password(self):
        self.workbook(self.row(name="Renamed Owner", username="owner", role=users.ADMIN,
                               grants=("Yes",) * 4), self.row())
        before = self.store.path.read_bytes()
        preview = self.store.preview_import(self.session, self.workbook_path)
        self.assertEqual([action for action, _, _ in preview.changes], ["Update", "Add"])
        self.assertEqual(self.store.path.read_bytes(), before)
        self.assertEqual(self.store.apply_import(self.session, preview), 2)
        self.assertTrue(self.store.authenticate("owner", PASSWORD))
        with self.assertRaises(users.AccountError):
            self.store.authenticate("reader", PASSWORD)
        self.assertTrue(dict((p.username, pending) for p, pending in self.store.list_accounts(self.session))["reader"])
        self.store.reset_password(self.session, "reader", NEW_PASSWORD)
        self.assertTrue(self.store.authenticate("reader", NEW_PASSWORD))
        with self.assertRaisesRegex(users.AccountError, "changed after the preview"):
            self.store.apply_import(self.session, preview)

    def test_bad_import_is_rejected_without_writes(self):
        before = self.store.path.read_bytes()
        examples = (
            (users.HEADERS[:-1], (self.row(),)),
            (users.HEADERS, (self.row(role="Unknown"),)),
            (users.HEADERS, (self.row(username="bad name"),)),
            (users.HEADERS, (self.row(status="maybe"),)),
            (users.HEADERS, (self.row(grants=("No", "Yes", "No", "No")),)),
            (users.HEADERS, (self.row(grants=("?", "No", "No", "No")),)),
            (users.HEADERS, (self.row(), self.row(username="READER"))),
            (users.HEADERS, (self.row(name="=2+2"),)),
            (users.HEADERS, (self.row(username="owner"),)),
            (users.HEADERS, (self.row(username="owner", role=users.ADMIN, status="Inactive"),
                             self.row(username="replacement", role=users.ADMIN))),
        )
        for headers, rows in examples:
            with self.subTest(rows=rows, headers=headers):
                self.workbook(*rows, headers=headers)
                with self.assertRaises(users.AccountError):
                    self.store.preview_import(self.session, self.workbook_path)
                self.assertEqual(self.store.path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
