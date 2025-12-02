# 📥 INSTALL.md – AuthGoo Installation Guide  
This document explains how to install, configure, and run **AuthGoo** on Linux and Windows.

---

# 🐧 Linux Installation

AuthGoo runs natively on Linux using Python and Qt (PySide6 or PyQt6).

## 1️⃣ Install system requirements
On most Linux distros you need:

### **Ubuntu / Debian**
```bash
sudo apt update
sudo apt install python3 python3-pip python3-venv libzbar0
```

### **Fedora**
```bash
sudo dnf install python3 python3-pip python3-virtualenv zbar
```

### **Arch Linux / Manjaro**
```bash
sudo pacman -S python python-pip zbar
```

---

## 2️⃣ Clone the repository
```bash
git clone https://github.com/DEIN_USERNAME/AuthGoo.git
cd AuthGoo
```

---

## 3️⃣ Create a virtual environment (optional, recommended)
```bash
python3 -m venv venv
source venv/bin/activate
```

---

## 4️⃣ Install Python dependencies
```bash
pip install -r requirements.txt
```

---

## 5️⃣ Run the GUI (account manager)
```bash
python totp_gui.py
```

Or using your launcher script:
```bash
./run_authgoo.sh
```

---

## 6️⃣ Run the Tray Overlay
```bash
python authgoo_tray.py
```

Or via Linux launcher:
```bash
./run_authgoo_overlay.sh
```

The tray icon will appear in your system tray.

---

## 7️⃣ (Optional) Install as a desktop application
You can create a `.desktop` file so AuthGoo appears in your app menu:

```
[Desktop Entry]
Type=Application
Name=AuthGoo
Exec=/PATH/TO/AuthGoo/run_authgoo.sh
Icon=/PATH/TO/AuthGoo/icon.png
Terminal=false
Categories=Utility;Security;
```

Save as:
```
~/.local/share/applications/authgoo.desktop
```

Make executable:
```bash
chmod +x ~/.local/share/applications/authgoo.desktop
```

---

# 🪟 Windows Installation

AuthGoo works on Windows using Python 3 and PySide6/PyQt6.

## 1️⃣ Install Python  
Download Python from:  
https://www.python.org/downloads/

✔ Ensure you check:  
**[x] Add Python to PATH**

---

## 2️⃣ Install ZBar (needed for QR code scanning)

```powershell
pip install zbar-py
```

Alternative fallback:
```powershell
pip install pyzbar
```

---

## 3️⃣ Clone the repository
```powershell
git clone https://github.com/DEIN_USERNAME/AuthGoo.git
cd AuthGoo
```

---

## 4️⃣ Install Python dependencies
```powershell
pip install -r requirements.txt
```

If PySide6 fails on Windows ARM or old hardware, switch to PyQt6:

```powershell
pip install PyQt6
```

---

## 5️⃣ Run the GUI
```powershell
python totp_gui.py
```

---

## 6️⃣ Run the Tray Overlay
```powershell
python authgoo_tray.py
```

The tray icon will appear in the Windows system tray (taskbar corner).

---

# 🗂 File Locations

## ❗ Important Data File
All accounts are stored locally in:

```
totp_accounts.json
```

Do **NOT** delete or share this file.

---

# 🔧 Troubleshooting

## Problem: ZBar not found  
Install the Windows zbar wheel:

```powershell
pip install zbar-py
```

or (fallback):
```powershell
pip install pyzbar
```

---

## Problem: No system tray available  
On Linux (GNOME):
```bash
sudo apt install gnome-shell-extension-appindicator
```

Restart GNOME afterwards.

---

## Problem: Icons not loading  
Ensure `authgoo.ico` or `icon.png` are placed next to the script files.

---

# 🎉 Finished!

AuthGoo should now be fully installed and running on your system.  
If you run into issues, open a GitHub Issue or Discussion.
