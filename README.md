# Project01 User Login System

A Python 3 desktop login demo built with Tkinter. Use `test` for both the username and password. The credentials are hardcoded for demonstration.

## Run the application

Open a terminal in the Project01 folder and run:

```sh
python3 main.py
```

The application requires Python 3 with Tkinter support and a graphical desktop session. There are no third-party Python dependencies.

Enter the username and password, then click **Sign in** or press Enter. Use **Show password** to reveal or mask the password. The form displays feedback below the button.

## Project files

- `main.py` builds the window, handles user interaction, and validates the demo credentials.
- `README.md` describes the app and how to run it.
- `.gitignore` excludes Python bytecode, local virtual environments, and macOS Finder metadata.

## How the code works

- `main()` creates the window and starts Tkinter's event loop.
- `create_window()` builds the form, registers the event handlers, and puts keyboard focus in the username field.
- `toggle_password()` changes the display mask without editing the entered password.
- `sign_in()` reads both fields, calls `validate_login()`, and displays the result.
- `validate_login()` checks for blank fields and compares the input with the demo credentials. It trims whitespace around the username and compares nonblank passwords exactly as typed.
