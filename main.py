"""A small Tkinter login demo."""

import tkinter as tk


NAVY = "#142C4E"
WHITE = "#FFFFFF"
ERROR = "#A22626"
SUCCESS = "#17603D"


def validate_login(username, password):
    """Return a message and whether the demonstration sign-in succeeded."""
    username = username.strip()
    if not username or not password.strip():
        return "Enter both your username and password.", False
    if username == "test" and password == "test":
        return "Sign-in successful. Welcome, test!", True
    return "Incorrect username or password.", False


def create_window():
    """Build the window and connect its event handlers."""
    window = tk.Tk()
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
        message, succeeded = validate_login(
            username_entry.get(), password_entry.get()
        )
        feedback.configure(text=message, fg=SUCCESS if succeeded else ERROR)

    tk.Button(
        form, text="Sign in", command=sign_in, fg=NAVY,
        font=("TkDefaultFont", 12, "bold"), pady=5,
    ).pack(fill="x", pady=(12, 8))
    feedback = tk.Label(form, bg=WHITE, anchor="w")
    feedback.pack(fill="x")

    window.bind("<Return>", sign_in)
    username_entry.focus_set()
    return window


def main():
    """Start Tkinter's event loop."""
    create_window().mainloop()


if __name__ == "__main__":
    main()
