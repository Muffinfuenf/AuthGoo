# 🔐 AuthGoo
**A Python tool for managing Google Authenticator TOTP secrets with a modern GUI and a live TOTP tray overlay.**

AuthGoo allows you to import, store, and manage Google Authenticator accounts locally — and provides a real-time system tray overlay showing active TOTP codes.
Everything is stored offline in a simple JSON file (`totp_accounts.json`).

AuthGoo is ideal for anyone wanting full control over their 2FA tokens.

---

# ✨ Features

## 📷 Import Google Authenticator QR Codes
The GUI (see `totp_gui.py`) allows you to:
- Load QR code images
- Automatically extract secret keys from `otpauth://` URIs
- Parse account names and issuers
- Add, edit, or remove TOTP entries

All tokens are saved locally in:
```
totp_accounts.json
```

---

## 🗂 Manage Accounts (GUI → `totp_gui.py`)
- Rename accounts
- Edit secrets
- Delete tokens
- Add new accounts manually
- Clean JSON structure
- No cloud sync → Fully local & private

---

## 🖥 System Tray Overlay (→ `authgoo_tray.py`)
A modern overlay window provides:
- Live TOTP codes
- Countdown indicators
- Click-to-copy
- Search/filter
- Dark/Light mode
- Adjustable opacity (100/90/80)
- Font size options (S/M/L)
- Draggable floating window
- System tray menu controls
- Auto reload accounts
- Automatic refresh every second

This overlay launches directly from the tray icon.

---

# 📁 Project Structure

```
topt/
├── authgoo_tray.py          # System tray + overlay app
├── totp_gui.py              # Main GUI for account management
├── STray.py                 # Helper code for tray logic
├── totp_accounts.json       # Your stored TOTP accounts (auto-created)
├── requirements.txt         # Dependencies
├── authgoo.ico              # App icon (ICO)
├── icon.png                 # App icon (PNG)
├── run_authgoo.sh           # Linux launcher for GUI
├── run_authgoo_overlay.sh   # Linux launcher for tray overlay
├── README.md                # Project documentation
└── make.make                # Optional build/utility script
```

---

# 📦 Installation

## 1. Clone the repository
```bash
git clone https://github.com/DEIN_USERNAME/AuthGoo.git
cd AuthGoo
```

## 2. Install dependencies
Recommended: **Python 3.9+**

```bash
pip install -r requirements.txt
```

`requirements.txt`:
```
PySide6>=6.5; platform_system!="Darwin" or platform_machine!="arm64"
pyotp>=2.9
pillow>=10.0
pyzbar>=0.1.9
```

---

# ▶️ Usage

## Start the GUI (Account Manager)
```bash
python totp_gui.py
```

Or on Linux:
```bash
./run_authgoo.sh
```

## Start the Tray Overlay
```bash
python authgoo_tray.py
```

Or on Linux:
```bash
./run_authgoo_overlay.sh
```

The tray icon will:
- show a menu
- toggle the overlay
- reload accounts
- start/stop updates
- quit the app

---

# 🔧 How the Overlay Works

The overlay displays all accounts loaded from:

```
totp_accounts.json
```

Each entry contains:
```json
{
    "name": "My Account",
    "issuer": "Service",
    "secret": "JBSWY3DPEHPK3PXP"
}
```

The overlay supports:
- Filtering
- Click-to-copy
- Opacity cycling
- Theme switching
- Font size cycling

The UI updates every second to:
- Refresh the TOTP code
- Update the countdown
- Prevent code drift

---

# 🔒 Security Notice

Your 2FA secrets are stored **locally only**.
You are responsible for protecting `totp_accounts.json`.

🛑 Do **not**:
- Upload it to GitHub
- Sync it in plaintext
- Share it with anyone

AuthGoo is intended for **personal, offline use only**.

---

# 📄 License

This project is licensed under:

**Creative Commons BY-NC-SA 4.0**
(Attribution — Non-Commercial — Share Alike)

✔ Private use allowed
❌ Commercial use prohibited
✔ Modifications allowed
❌ You must not sell the software
✔ Derivatives must keep the same license

License badge:
[![License: CC BY-NC-SA 4.0](https://img.shields.io/badge/License-CC%20BY--NC--SA%204.0-blue.svg)](https://creativecommons.org/licenses/by-nc-sa/4.0/)

Full text available in the `LICENSE` file.

---

# ❤️ Contributing

Contributions are welcome — as long as they follow the **Non-Commercial** license.

Recommended contributions:
- Better QR decoding
- Encrypted local storage (AES/Fernet)
- UI improvements
- Packaging (AppImage, EXE, DMG)
- Window pinning & transparency
- Multi-device support

---

# 📨 Contact

If you have questions or feature ideas, please open an Issue or Discussion.

---

Thank you for using **AuthGoo**!
Stay safe and secure 🔐
