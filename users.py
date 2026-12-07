"""Account storage, authentication, authorization, and workbook operations."""

from collections.abc import Mapping
from contextlib import contextmanager
from dataclasses import asdict, dataclass, replace
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import tempfile
from types import MappingProxyType
from uuid import uuid4


ADMIN = "Administrator"
STANDARD = "Standard User"
ROLES = (ADMIN, STANDARD)
WINDOWS = MappingProxyType({
    "Dashboard": False,
    "User Management": True,
    "Reports": False,
    "Settings": False,
})
GRANTS = tuple(name for name, admin_only in WINDOWS.items() if not admin_only)
HEADERS = ("Full Name", "Username", "Role", "Status", *WINDOWS)
DATA_PATH = Path(__file__).resolve().parent / "data" / "users.json"
ITERATIONS = 600_000
USERNAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
HEX = re.compile(r"[0-9a-f]+")


class AccountError(Exception):
    """An account operation failed with a message suitable for the UI."""


@dataclass(frozen=True)
class Profile:
    full_name: str
    username: str
    role: str
    active: bool
    permissions: tuple[str, ...]


@dataclass(frozen=True)
class Account:
    profile: Profile
    account_id: str
    salt: str | None
    password_hash: str | None
    iterations: int | None

    @property
    def password_pending(self):
        return self.password_hash is None


@dataclass(frozen=True)
class ImportPreview:
    changes: tuple[tuple[str, Profile, Profile | None], ...]
    _revision: str


def validate_profile(full_name, username, role, active, permissions):
    if (not isinstance(full_name, str) or not 1 <= len(full_name.strip()) <= 120
            or not all(char.isprintable() for char in full_name)):
        raise AccountError("Enter a full name of 1 to 120 printable characters.")
    if not isinstance(username, str) or not USERNAME.fullmatch(username.strip()):
        raise AccountError("Use 1 to 64 ASCII letters, digits, dots, underscores, or hyphens "
                           "for the username, starting with a letter or digit.")
    if role not in ROLES:
        raise AccountError("Choose a valid role.")
    if type(active) is not bool:
        raise AccountError("Choose Active or Inactive status.")
    if (not isinstance(permissions, (list, tuple))
            or any(not isinstance(name, str) or name not in WINDOWS for name in permissions)
            or len(set(permissions)) != len(permissions)):
        raise AccountError("Choose valid, unique window permissions.")
    if role == STANDARD and any(WINDOWS[name] for name in permissions):
        raise AccountError("User Management is reserved for administrators.")
    grants = tuple(name for name in WINDOWS if role == ADMIN or name in permissions)
    return Profile(full_name.strip(), username.strip(), role, active, grants)


def _derive(password, salt, iterations):
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)


def _with_password(account, password):
    if not isinstance(password, str) or not 12 <= len(password) <= 1024 or not password.strip():
        raise AccountError("Use a password of 12 to 1024 characters with at least one non-space character.")
    salt = secrets.token_bytes(16)
    return replace(account, salt=salt.hex(), iterations=ITERATIONS,
                   password_hash=_derive(password, salt, ITERATIONS).hex())


def _new_account(profile):
    return Account(profile, uuid4().hex, None, None, None)


def _check_admin(accounts):
    if not any(account.profile.role == ADMIN and account.profile.active
               and not account.password_pending for account in accounts.values()):
        raise AccountError("Keep at least one active administrator with a password.")


def _is_hex(value, size):
    return isinstance(value, str) and len(value) == size and HEX.fullmatch(value)


def _decode(records):
    if not isinstance(records, list):
        raise AccountError("Account records must be a list.")
    accounts = {}
    ids = set()
    for record in records:
        if not isinstance(record, dict) or record.keys() != Account.__dataclass_fields__.keys():
            raise AccountError("Invalid account record fields.")
        account = Account(validate_profile(**record["profile"]),
                          record["account_id"], record["salt"],
                          record["password_hash"], record["iterations"])
        key = account.profile.username.lower()
        if key in accounts or not _is_hex(account.account_id, 32) or account.account_id in ids:
            raise AccountError("Account usernames and identifiers must be unique and valid.")
        if (account.salt, account.password_hash, account.iterations) != (None, None, None):
            if (not _is_hex(account.salt, 32) or not _is_hex(account.password_hash, 64)
                    or type(account.iterations) is not int
                    or not 600_000 <= account.iterations <= 2_000_000):
                raise AccountError("Invalid password record.")
        accounts[key] = account
        ids.add(account.account_id)
    _check_admin(accounts)
    return accounts


def _unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise AccountError("Duplicate JSON field.")
        result[key] = value
    return result


def _excel():
    try:
        import openpyxl
    except ImportError as exc:
        raise AccountError("Excel features require openpyxl. See the README for setup.") from exc
    return openpyxl


class UserStore:
    """Recheck session privileges from the store for each protected operation."""

    def __init__(self, path=DATA_PATH):
        self.path = Path(path)
        self._sessions = {}

    @contextmanager
    def _locked(self):
        """Serialize read-modify-write operations across desktop instances."""
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.with_suffix(".lock").open("a+b") as lock:
                if os.name == "nt":
                    import msvcrt

                    lock.seek(0)
                    msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
                else:
                    import fcntl

                    fcntl.flock(lock, fcntl.LOCK_EX)
                yield
        except OSError as exc:
            raise AccountError(f"Account storage error: {exc}") from exc

    def _read(self, allow_missing=False):
        try:
            raw = self.path.read_bytes()
        except FileNotFoundError:
            if allow_missing:
                return {}, ""
            raise AccountError("Account storage is missing.") from None
        try:
            document = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_keys)
            if (
                not isinstance(document, Mapping)
                or document.keys() != {"version", "accounts"}
                or type(document["version"]) is not int
                or document["version"] != 2
            ):
                raise AccountError("Unsupported account file version.")
            return _decode(document["accounts"]), hashlib.sha256(raw).hexdigest()
        except (ValueError, TypeError, KeyError, AttributeError, AccountError) as exc:
            raise AccountError(f"Invalid account file: {exc}") from exc

    def _save(self, accounts):
        _check_admin(accounts)
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=self.path.parent, prefix=".users-", delete=False
            ) as stream:
                temp_path = Path(stream.name)
                json.dump({"version": 2, "accounts": [asdict(account) for account in accounts.values()]},
                          stream, ensure_ascii=False, indent=2)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp_path, self.path)
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

    def needs_setup(self):
        with self._locked():
            accounts, _ = self._read(allow_missing=True)
            return not accounts

    def setup(self, full_name, username, password):
        with self._locked():
            accounts, _ = self._read(allow_missing=True)
            if accounts:
                raise AccountError("The initial administrator is already configured.")
            profile = validate_profile(full_name, username, ADMIN, True, ())
            account = _with_password(_new_account(profile), password)
            self._save({profile.username.lower(): account})

    def authenticate(self, username, password):
        if not username.strip() or not password.strip():
            raise AccountError("Enter both your username and password.")
        if len(password) > 1024:
            raise AccountError("Incorrect username or password.")
        with self._locked():
            accounts, _ = self._read()
            account = accounts.get(username.strip().lower())
            stored = account is not None and not account.password_pending
            salt = bytes.fromhex(account.salt) if stored else bytes(16)
            iterations = account.iterations if stored else ITERATIONS
            candidate = _derive(password, salt, iterations).hex()
            expected = account.password_hash if stored else "0" * 64
            matches = hmac.compare_digest(candidate, expected)
            if not (stored and matches and account.profile.active):
                raise AccountError("Sign-in failed. Check your credentials or contact an administrator.")
            session = secrets.token_urlsafe(32)
            self._sessions[session] = (account.account_id, account.password_hash)
            return session

    def logout(self, session):
        self._sessions.pop(session, None)

    def _current(self, accounts, session):
        identity = self._sessions.get(session)
        for account in accounts.values():
            if (account.account_id, account.password_hash) == identity and account.profile.active:
                return account.profile
        raise AccountError("Your session is no longer active. Sign in again.")

    def _require_admin(self, accounts, session):
        if self._current(accounts, session).role != ADMIN:
            raise AccountError("Only administrators can manage accounts.")

    def navigation(self, session):
        with self._locked():
            accounts, _ = self._read()
            profile = self._current(accounts, session)
            return profile, profile.permissions

    def require_window(self, session, name):
        profile, permissions = self.navigation(session)
        if name not in WINDOWS or name not in permissions:
            raise AccountError("You do not have permission to open this window.")
        if WINDOWS[name] and profile.role != ADMIN:
            raise AccountError("This window requires administrator access.")

    def list_accounts(self, session):
        with self._locked():
            accounts, _ = self._read()
            self._require_admin(accounts, session)
            return [(account.profile, account.password_pending) for account in accounts.values()]

    def add(self, session, profile, password):
        with self._locked():
            accounts, _ = self._read()
            self._require_admin(accounts, session)
            profile = validate_profile(**asdict(profile))
            key = profile.username.lower()
            if key in accounts:
                raise AccountError("This username is already in use.")
            accounts[key] = _with_password(_new_account(profile), password)
            self._save(accounts)

    def _change(self, session, username, *, profile=None, active=None, password=None, delete=False):
        with self._locked():
            accounts, _ = self._read()
            self._require_admin(accounts, session)
            key = username.lower()
            if key not in accounts:
                raise AccountError("This account no longer exists.")
            account = accounts.pop(key)
            if not delete:
                if profile is not None:
                    account = _with_profile(account, validate_profile(**asdict(profile)))
                if active is not None:
                    account = _with_profile(account, replace(account.profile, active=active))
                if password is not None:
                    account = _with_password(account, password)
                new_key = account.profile.username.lower()
                if new_key in accounts:
                    raise AccountError("This username is already in use.")
                accounts[new_key] = account
            self._save(accounts)

    def edit(self, session, username, profile):
        self._change(session, username, profile=profile)

    def set_active(self, session, username, active):
        if type(active) is not bool:
            raise AccountError("Choose Active or Inactive status.")
        self._change(session, username, active=active)

    def reset_password(self, session, username, password):
        if not isinstance(password, str):
            raise AccountError("Enter a new password.")
        self._change(session, username, password=password)

    def delete(self, session, username):
        self._change(session, username, delete=True)

    def export_excel(self, session, path):
        rows = self.list_accounts(session)
        if Path(path).suffix.lower() != ".xlsx" or Path(path).resolve() == self.path.resolve():
            raise AccountError("Choose an Excel workbook filename ending in .xlsx.")
        workbook = _excel().Workbook()
        sheet = workbook.active
        sheet.title = "Accounts"
        sheet.append(HEADERS)
        for profile, _ in rows:
            sheet.append((profile.full_name, profile.username, profile.role,
                          "Active" if profile.active else "Inactive",
                          *("Yes" if name in profile.permissions else "No" for name in WINDOWS)))
            for cell in sheet[sheet.max_row]:
                cell.data_type = "s"
        try:
            with tempfile.NamedTemporaryFile(suffix=".xlsx", dir=Path(path).parent, delete=False) as stream:
                temp_path = Path(stream.name)
            try:
                workbook.save(temp_path)
                os.replace(temp_path, path)
            finally:
                temp_path.unlink(missing_ok=True)
        except OSError as exc:
            raise AccountError(f"Could not export workbook: {exc}") from exc
        finally:
            workbook.close()

    def preview_import(self, session, path):
        with self._locked():
            accounts, revision = self._read()
            self._require_admin(accounts, session)
        profiles = _read_workbook(path)
        _, changes = _merge_profiles(accounts, profiles)
        return ImportPreview(changes, revision)

    def apply_import(self, session, preview):
        with self._locked():
            accounts, revision = self._read()
            self._require_admin(accounts, session)
            if revision != preview._revision:
                raise AccountError("Accounts changed after the preview. Import the workbook again.")
            updated, changes = _merge_profiles(accounts, [profile for _, profile, _ in preview.changes])
            if changes != preview.changes:
                raise AccountError("Import preview is invalid.")
            if changes:
                self._save(updated)
            return len(changes)


def _read_workbook(path):
    excel = _excel()
    try:
        workbook = excel.load_workbook(path, read_only=True)
        try:
            if workbook.sheetnames != ["Accounts"]:
                raise AccountError("Use a workbook with one sheet named Accounts.")
            sheet = workbook["Accounts"]
            sheet.reset_dimensions()
            rows = sheet.iter_rows()
            if tuple(cell.value for cell in next(rows, ())) != HEADERS:
                raise AccountError("Workbook headers must match an exported Accounts template.")
            profiles = []
            for number, cells in enumerate(rows, start=2):
                row = tuple(cell.value for cell in cells)
                if all(value is None for value in row):
                    continue
                try:
                    if any(cell.data_type in ("f", "e") for cell in cells):
                        raise AccountError("Use plain values instead of formulas or Excel errors.")
                    if len(row) != len(HEADERS):
                        raise AccountError("Expected a value in every account column.")
                    full_name, username, role, status, *grants = row
                    if status not in ("Active", "Inactive") or any(value not in ("Yes", "No") for value in grants):
                        raise AccountError("Use Active or Inactive for status and Yes or No for permissions.")
                    profiles.append(validate_profile(
                        full_name, username, role, status == "Active",
                        [name for name, value in zip(WINDOWS, grants) if value == "Yes"],
                    ))
                except AccountError as exc:
                    raise AccountError(f"Row {number}: {exc}") from exc
            return profiles
        finally:
            workbook.close()
    except AccountError:
        raise
    except Exception as exc:
        raise AccountError(f"Could not read workbook: {exc}") from exc


def _with_profile(account, profile):
    if account.profile.active and not profile.active:
        # Reactivation must require a fresh login, even across app instances.
        return replace(account, profile=profile, account_id=uuid4().hex)
    return replace(account, profile=profile)


def _merge_profiles(accounts, profiles):
    updated = accounts.copy()
    changes = []
    seen = set()
    for profile in profiles:
        profile = validate_profile(**asdict(profile))
        key = profile.username.lower()
        if key in seen:
            raise AccountError(f"Duplicate username in workbook: {profile.username}")
        seen.add(key)
        existing = accounts.get(key)
        if existing is None:
            updated[key] = _new_account(profile)
            changes.append(("Add", profile, None))
        elif existing.profile != profile:
            updated[key] = _with_profile(existing, profile)
            changes.append(("Update", profile, existing.profile))
    _check_admin(updated)
    return updated, tuple(changes)
