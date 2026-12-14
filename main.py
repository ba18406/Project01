"""interface of Project01 Version 2.0 desktop."""

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import users


NAVY = "#142C4E"
WHITE = "#FFFFFF"
ERROR = "#A22626"
SUCCESS = "#17603D"


def create_window():
    """Build the window and connect its event handlers."""
    window = tk.Tk()
    store = users.UserStore()
    window.title("Project01 - User Login System")
    window.geometry("520x420")
    window.resizable(False, False)
    window.configure(bg=WHITE)

    header = tk.Frame(window, bg=NAVY, padx=36, pady=20)
    header.pack(fill="x")
    tk.Label(
        header, text="User Login", bg=NAVY, fg=WHITE,
        font=("TkDefaultFont", 24, "bold"),
    ).pack(anchor="w")

    form = tk.Frame(window, bg=WHITE, padx=36, pady=18)
    form.pack(fill="both", expand=True)

    tk.Label(form, text="Username", bg=WHITE, fg=NAVY).pack(anchor="w")
    username_entry = tk.Entry(
        form, bg=WHITE, fg=NAVY, insertbackground=NAVY,
        font=("TkDefaultFont", 13),
    )
    username_entry.pack(fill="x", ipady=5, pady=(3, 12))

    tk.Label(form, text="Password", bg=WHITE, fg=NAVY).pack(anchor="w")
    password_entry = tk.Entry(
        form, bg=WHITE, fg=NAVY, insertbackground=NAVY,
        font=("TkDefaultFont", 13), show="*",
    )
    password_entry.pack(fill="x", ipady=5, pady=(3, 6))
    show_password = tk.BooleanVar(value=False)

    def toggle_password():
        # Switching the display mask preserves the password already typed.
        password_entry.configure(show="" if show_password.get() else "*")

    tk.Checkbutton(
        form, text="Show password", variable=show_password,
        command=toggle_password, bg=WHITE, fg=NAVY,
        activebackground=WHITE, activeforeground=NAVY, selectcolor=WHITE,
    ).pack(anchor="w")

    def sign_in(event=None):
        try:
            session = store.authenticate(username_entry.get(), password_entry.get())
        except users.AccountError as exc:
            feedback.configure(text=str(exc), fg=ERROR)
            return
        password_entry.delete(0, tk.END)
        open_navigation(window, store, session, restore_login)

    def restore_login(message="Signed out.", color=SUCCESS):
        username_entry.delete(0, tk.END)
        password_entry.delete(0, tk.END)
        show_password.set(False)
        toggle_password()
        feedback.configure(text=message, fg=color)
        window.deiconify()
        username_entry.focus_set()

    def setup():
        try:
            if store.needs_setup():
                def save(name, username, password):
                    store.setup(name, username, password)
                    feedback.configure(text="Administrator created. Sign in to continue.", fg=SUCCESS)

                editor(window, "Set Up Administrator", save, setup=True)
        except users.AccountError as exc:
            feedback.configure(text=str(exc), fg=ERROR)

    tk.Button(
        form, text="Sign in", command=sign_in, fg=NAVY,
        font=("TkDefaultFont", 12, "bold"), pady=5,
    ).pack(fill="x", pady=(12, 8))
    feedback = tk.Label(form, bg=WHITE, anchor="w", justify="left", wraplength=440)
    feedback.pack(fill="x")

    window.bind("<Return>", sign_in)
    username_entry.focus_set()
    window.after_idle(setup)
    return window


def main():
    """Start Tkinter's event loop."""
    create_window().mainloop()


def open_navigation(root, store, session, restore_login):
    navigation, body = panel(root, "Project01", "380x350")
    navigation.transient("")
    features = {}

    def logout(message="Signed out.", color=SUCCESS):
        store.logout(session)
        navigation.destroy()
        restore_login(message, color)

    def open_feature(name):
        store.require_window(session, name)
        existing = features.get(name)
        if existing is not None and existing.winfo_exists():
            existing.lift()
            return
        if name == "User Management":
            features[name] = account_manager(navigation, store, session, refresh)
        else:
            feature, content = panel(navigation, name)
            tk.Label(content, text=f"{name} will be available in a future version.",
                     bg=WHITE, fg=NAVY).pack(anchor="w")
            features[name] = feature

    def refresh():
        try:
            profile, permissions = store.navigation(session)
        except users.AccountError as exc:
            logout(str(exc), ERROR)
            return
        for name in tuple(features):
            if name not in permissions:
                feature = features.pop(name)
                if feature.winfo_exists():
                    feature.destroy()
        for child in body.winfo_children():
            child.destroy()
        tk.Label(body, text=f"Welcome, {profile.full_name}", bg=WHITE, fg=NAVY,
                 wraplength=330, justify="left").pack(anchor="w", pady=(0, 12))
        for name in permissions:
            button(body, name, lambda name=name: guard(navigation, open_feature, name)).pack(fill="x")
        if not permissions:
            tk.Label(body, text="No features have been assigned to your account.",
                     bg=WHITE, fg=NAVY).pack(anchor="w")
        button(body, "Log out", logout).pack(fill="x", pady=(12, 0))

    navigation.protocol("WM_DELETE_WINDOW", logout)
    root.withdraw()
    refresh()


def button(parent, text, command):
    return tk.Button(parent, text=text, command=command, fg=NAVY, pady=3)


def panel(parent, title, geometry=None):
    window = tk.Toplevel(parent)
    window.title(title)
    window.transient(parent)
    window.configure(bg=WHITE)
    if geometry:
        window.geometry(geometry)
    tk.Label(window, text=title, bg=NAVY, fg=WHITE, padx=18, pady=12,
             anchor="w", font=("TkDefaultFont", 17, "bold")).pack(fill="x")
    body = tk.Frame(window, bg=WHITE, padx=18, pady=14)
    body.pack(fill="both", expand=True)
    return window, body


def guard(parent, action, *args):
    try:
        return action(*args)
    except users.AccountError as exc:
        messagebox.showerror("Project01", str(exc), parent=parent)
        return None


def field(parent, label, value="", masked=False):
    tk.Label(parent, text=label, bg=WHITE, fg=NAVY).pack(anchor="w")
    entry = tk.Entry(parent, bg=WHITE, fg=NAVY, show="*" if masked else "")
    entry.insert(0, value)
    entry.pack(fill="x", pady=(2, 8))
    return entry


def editor(parent, title, save, profile=None, *, setup=False, reset=False):
    dialog, body = panel(parent, title)
    dialog.grab_set()
    if not reset:
        name = field(body, "Full name", profile.full_name if profile else "")
        username = field(body, "Username", profile.username if profile else "")
        name.focus_set()

    if not setup and not reset:
        tk.Label(body, text="Role", bg=WHITE, fg=NAVY).pack(anchor="w")
        role = tk.StringVar(body, value=profile.role if profile else users.STANDARD)
        ttk.Combobox(body, values=users.ROLES, textvariable=role, state="readonly").pack(fill="x")
        active = tk.BooleanVar(body, value=profile.active if profile else True)
        tk.Checkbutton(body, text="Active", variable=active, bg=WHITE, fg=NAVY).pack(anchor="w")
        tk.Label(body, text="Window permissions", bg=WHITE, fg=NAVY).pack(anchor="w")
        grants = {}
        grant_widgets = {}
        for permission in users.GRANTS:
            grants[permission] = tk.BooleanVar(body, value=profile is not None and permission in profile.permissions)
            grant_widgets[permission] = tk.Checkbutton(
                body, text=permission, variable=grants[permission], bg=WHITE, fg=NAVY)
            grant_widgets[permission].pack(anchor="w")

        def update_grants(*_):
            admin = role.get() == users.ADMIN
            for widget in grant_widgets.values():
                widget.configure(state="disabled" if admin else "normal")
            grant_note.configure(text="Administrators have access to all windows." if admin else "")

        grant_note = tk.Label(body, bg=WHITE, fg=NAVY)
        grant_note.pack(anchor="w")
        role.trace_add("write", update_grants)
        update_grants()

    password = None
    if profile is None:
        password = field(body, "Password (at least 12 characters)", masked=True)
        confirm = field(body, "Confirm password", masked=True)
        if reset:
            password.focus_set()

    def submit(event=None):
        try:
            if password is not None and password.get() != confirm.get():
                raise users.AccountError("The passwords must match.")
            if reset:
                save(password.get())
            elif setup:
                save(name.get(), username.get(), password.get())
            else:
                data = users.validate_profile(
                    name.get(), username.get(), role.get(), active.get(),
                    [permission for permission, value in grants.items() if value.get()],
                )
                if password is None:
                    save(data)
                else:
                    save(data, password.get())
        except users.AccountError as exc:
            messagebox.showerror(title, str(exc), parent=dialog)
            return
        dialog.destroy()

    controls = tk.Frame(body, bg=WHITE)
    controls.pack(fill="x", pady=(8, 0))
    button(controls, "Save", submit).pack(side="left")
    button(controls, "Cancel", dialog.destroy).pack(side="right")
    dialog.bind("<Return>", submit)
    dialog.bind("<Escape>", lambda event: dialog.destroy())


def account_manager(parent, store, session, refresh_navigation):
    window, body = panel(parent, "User Management", "960x510")
    search = field(body, "Search accounts")
    table_frame = tk.Frame(body, bg=WHITE)
    table_frame.pack(fill="both", expand=True)
    columns = ("Full name", "Username", "Role", "Status", "Window permissions", "Password")
    table = ttk.Treeview(table_frame, show="headings", columns=columns, selectmode="browse")
    scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=table.yview)
    table.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")
    table.pack(side="left", fill="both", expand=True)
    for column, width in zip(columns, (145, 115, 110, 75, 310, 95)):
        table.heading(column, text=column)
        table.column(column, width=width, minwidth=65)
    controls = tk.Frame(body, bg=WHITE)
    controls.pack(fill="x", pady=(8, 0))
    feedback = tk.Label(body, bg=WHITE, fg=SUCCESS, anchor="w")
    feedback.pack(fill="x")
    visible = {}

    def refresh(message=""):
        accounts = store.list_accounts(session)
        query = search.get().strip().casefold()
        table.delete(*table.get_children())
        visible.clear()
        for profile, pending in sorted(accounts, key=lambda item: item[0].username.lower()):
            values = (profile.full_name, profile.username, profile.role,
                      "Active" if profile.active else "Inactive",
                      ", ".join(profile.permissions), "Setup required" if pending else "Set")
            if any(query in value.casefold() for value in values):
                item = table.insert("", "end", values=values)
                visible[item] = profile
        feedback.configure(text=message)

    def completed(message):
        # A change can revoke the current session or remove this window.
        refresh_navigation()
        if window.winfo_exists():
            refresh(message)
        else:
            messagebox.showinfo("User Management", message, parent=parent.master)

    def selected():
        store.require_window(session, "User Management")
        if not table.selection():
            raise users.AccountError("Select an account first.")
        return visible[table.selection()[0]]

    def add():
        store.require_window(session, "User Management")

        def save(profile, password):
            store.add(session, profile, password)
            window.after_idle(completed, "Account added.")

        editor(window, "Add Account", save)

    def edit():
        current = selected()

        def save(profile):
            store.edit(session, current.username, profile)
            window.after_idle(completed, "Account updated.")

        editor(window, "Edit Account", save, current)

    def set_active(active):
        current = selected()
        if not active and not messagebox.askyesno(
            "Deactivate Account", f"Deactivate {current.username}?", parent=window
        ):
            return
        store.set_active(session, current.username, active)
        completed("Account activated." if active else "Account deactivated.")

    def delete():
        current = selected()
        if messagebox.askyesno("Delete Account", f"Delete {current.username}?", parent=window):
            store.delete(session, current.username)
            completed("Account deleted.")

    def reset():
        current = selected()

        def save(password):
            store.reset_password(session, current.username, password)
            window.after_idle(completed, "Password set.")

        editor(window, f"Reset Password for {current.username}", save, reset=True)

    def export():
        store.require_window(session, "User Management")
        path = filedialog.asksaveasfilename(
            parent=window, defaultextension=".xlsx", initialfile="accounts.xlsx",
            filetypes=[("Excel workbook", "*.xlsx")],
        )
        if path:
            store.export_excel(session, path)
            feedback.configure(text="Accounts exported.")

    def import_accounts():
        store.require_window(session, "User Management")
        path = filedialog.askopenfilename(parent=window, filetypes=[("Excel workbook", "*.xlsx")])
        if not path:
            return
        preview = store.preview_import(session, path)
        if not preview.changes:
            feedback.configure(text="The workbook contains no account changes.")
            return
        dialog, preview_body = panel(window, "Confirm Account Import", "720x470")
        dialog.grab_set()
        preview_frame = tk.Frame(preview_body, bg=WHITE)
        preview_frame.pack(fill="both", expand=True)
        preview_text = tk.Text(preview_frame, wrap="word", bg=WHITE, fg=NAVY)
        scroll = ttk.Scrollbar(preview_frame, command=preview_text.yview)
        preview_text.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        preview_text.pack(side="left", fill="both", expand=True)

        def describe(profile):
            status = "Active" if profile.active else "Inactive"
            grants = ", ".join(profile.permissions) or "None"
            return f"{profile.full_name}  |  {profile.role}  |  {status}\nWindows: {grants}\n"

        for action, profile, previous in preview.changes:
            preview_text.insert("end", f"{action} {profile.username}\n")
            if previous:
                preview_text.insert("end", "Current: " + describe(previous))
                preview_text.insert("end", "Proposed: " + describe(profile))
            else:
                preview_text.insert("end", describe(profile) + "Password setup required\n")
            preview_text.insert("end", "\n")
        preview_text.configure(state="disabled")

        def apply():
            count = guard(dialog, store.apply_import, session, preview)
            if count is not None:
                dialog.destroy()
                completed(f"Import complete. Accounts changed: {count}.")

        button(preview_body, "Confirm import", apply).pack(side="left", pady=(8, 0))
        button(preview_body, "Cancel", dialog.destroy).pack(side="right", pady=(8, 0))

    for label, action in (
        ("Add", add), ("Edit", edit), ("Delete", delete),
        ("Activate", lambda: set_active(True)), ("Deactivate", lambda: set_active(False)),
        ("Reset password", reset), ("Import Excel", import_accounts), ("Export Excel", export),
    ):
        button(controls, label, lambda action=action: guard(window, action)).pack(side="left", padx=(0, 4))
    search.bind("<KeyRelease>", lambda event: guard(window, refresh))
    try:
        refresh()
    except users.AccountError:
        window.destroy()
        raise
    return window


if __name__ == "__main__":
    main()
