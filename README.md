# Project01 Version 2.0

Project01 is a Tkinter desktop application with local account management. Version 2.0 keeps the navy-blue and white login screen, including Enter to sign in and the **Show password** checkbox.

## Desktop setup

Use Python 3.10 or later with Tkinter and a graphical desktop session. Excel import and export require `openpyxl`. Account management and login use Python's standard library.

From the Project01 directory, use your chosen Python environment. If it needs the Excel dependency, install the requirements before running the app.

```sh
python3 -m pip install -r requirements.txt
python3 main.py
```

On first launch, complete **Set Up Administrator** and then sign in with the account you created. Passwords must be 12 to 1024 characters. Usernames are unique regardless of capitalization and may contain ASCII letters, digits, dots, underscores, and hyphens. They must start with a letter or digit.

## Accounts and privileges

- **Administrators** can open Dashboard, User Management, Reports, and Settings. In User Management, search by account details and select a row to edit, delete, activate, deactivate, or reset its password. At least one active administrator with a password must remain.
- **Standard users** can open their assigned Dashboard, Reports, and Settings windows. User Management is reserved for administrators. Dashboard, Reports, and Settings are placeholders.
- Use **Log out** or close the navigation window to return to the login form. Resetting the current account's password, deactivating it, or deleting it ends its session.
- The application creates `data/users.json` automatically during setup. It uses UTF-8, atomic saves, and individually salted PBKDF2-HMAC-SHA256 password hashes. Back up the account file privately. The local operating-system account controls filesystem access, so restrict access to the application directory and any backups.
- If the account file is damaged, the application reports a storage error. Restore a known-good private backup while the application is closed.

## Excel import and export

1. As an administrator, use **Export Excel** to create an `.xlsx` template. Keep the single `Accounts` sheet and its headers in the original order. Workbook data includes account metadata and window permissions.
2. Add or edit rows using the role names above, `Active` or `Inactive` for status, and `Yes` or `No` in each permission column. Set User Management to `No` for standard users. Administrators always receive every window.
3. Choose **Import Excel**. Review the additions and changes to existing accounts, then confirm or cancel. Rows match existing accounts by case-insensitive username. Rows missing from the workbook leave their accounts in place.
4. Use **Reset password** to set a password for each newly imported account before it can sign in. Existing accounts retain their passwords when their metadata changes.

Keep workbooks private. The repository ignores the data directory, account JSON and common backup files, workbook files, and common local credential files.

## Automated tests

```sh
python3 -m unittest discover -s tests -v
```

The tests use temporary account stores and do not launch Tkinter. Excel tests are skipped if `openpyxl` is unavailable.

## Manual desktop acceptance testing

Use a fresh development copy or a disposable account store for destructive checks.

1. Launch `python3 main.py` on the desktop. Create the first administrator, close and reopen the application, and verify that the setup prompt appears only on the first launch.
2. Check the original login layout and navy-blue and white colors. Test the visibility toggle, Enter-to-submit, missing fields, and invalid credentials. Sign in and open all four navigation entries.
3. In User Management, add a standard user with Reports access. Find it with search, edit its full name and permissions, and verify a case-variant duplicate username is rejected. Verify deletion, deactivation, and demotion of the sole active administrator are rejected.
4. Log out with feature windows open and verify they close and the login fields clear. Sign in as the standard user and check that navigation reflects the assigned permissions. As administrator, deactivate and reactivate the test user, reset its password, and verify that the new password works and the old one fails. Delete a disposable account and verify it disappears.
5. Export an Excel workbook and inspect the headers and columns. Add a new user and update an existing user. Cancel the preview once and check that there are no changes, then import again and confirm. Verify the existing password still works, and set a password for the new account before testing its login.
6. Import a workbook with a duplicate username or invalid permission and verify it is rejected. Try an import that deactivates the only active administrator and verify the account table remains unchanged.

## Source files

- `main.py` renders the login, navigation, and account administration interface.
- `users.py` provides the account store, authentication, window registry, authorization, and Excel operations.
- `tests/test_users.py` exercises the account service and workbook flow.

## Cross-platform Development

- **MacBook:** macOS, Python 3.10.9.
- **Windows:** Python 3.12.10.
- **Central repository:** GitHub — `ba18406/Project01`.
- **Development branch:** `development`.
- Synchronisation was initiated from the MacBook on 7 December 2026.
- **Windows synchronisation:** Successful on 8 December 2026. Windows received the MacBook documentation changes from GitHub via a fast-forward pull.
