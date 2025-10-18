# PingK

A simple Python/Matlab-based tool to monitor and log ICMP activity (pings). 

![Screenshot of PingK](screenshot.png)

## ! NOTICE !

**This is far from even an 'alpha'. Some sections are still a work in progress or not implemented at all. It also needs lots of testing.**

---

## Features

- ICMP ping monitoring using `ping`. Define your own `--host` (default is 1.1.1.1, Cloudflare)
- Live-updating Matplotlib graph; visualize live response times over hours or days
- CSV logging, and `--view` mode to load past logs
- `.desktop` launcher support

---

## Requirements

1. Python 3.8+
2. Dependencies listed in `requirements.txt`.

---

## Instructions

Clone the repo and enter its directory:

```
git clone https://github.com/rb1t/pingk.git
cd pingk
```

It's recommended to run this program from within a Python virtual environment for isolation and consistency, as follows:


```
# Create a virtual environment with the name "venv"
python -m venv venv

# Activate it (bash/zsh)
source venv/bin/activate

# Install requirements
pip install -r requirements.txt

# Run the live app
python pingk.py
```

---

## Desktop Applications


- Live monitoring Desktop app, `~/.local/share/applications/pingk.desktop`:

```
[Desktop Entry]
Version=1.0
Type=Application
Name=PingK
Comment=Monitor ICMP latency and record CSV logs
Exec=/path/to/pingk/venv/bin/python /path/to/pingk/pingk.py
Icon=/path/to/pingk/pingk_icon.png
Terminal=false
Categories=Network;Utility;
StartupNotify=true
```

- Log viewer Desktop app, `~/.local/share/applications/pingk-viewer.desktop`:

```
[Desktop Entry]
Version=1.0
Type=Application
Name=PingK Log Viewer
Comment=File selector for loading PingK CSV logs
Exec=/path/to/pingk/venv/bin/python /path/to/pingk/pingk.py --view
Icon=/path/to/pingk/pingk-viewer_icon.png
Terminal=false
Categories=Network;Utility;
StartupNotify=true
```

---

## Notes

- update the paths to match where you've cloned PingK onto your system.
- using `--view` without also supplying a filename will first launch a file selector, making it practical for the "viewer" Desktop app.
- keep in mind Python is being run from your _.../venv/..._ dir. 
- since `LOG_DIR_DEFAULT` uses `os.getcwd()`, the working directory becomes your home folder when running through a .desktop launcher, or most GUI environments. The shell environment isn't inherited, so the log path resolves to `~/`.
- dev note to self, to update the requirements file: `pip freeze > requirements.txt`
