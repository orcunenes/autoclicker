# AutoClicker

A desktop autoclicker for Windows, built with Python and Tkinter. It picks up where my first scripts in [LMAutoclicker](https://github.com/orcunenes/LMAutoclicker) left off: this one has a window, saved settings and hotkeys.

## Features

- Click at the mouse position, at one point, or cycle through several points
- Run until stopped, for a number of seconds, or for a number of clicks
- Click until an image appears on the screen, or click the image itself whenever it shows up
- Random delay and offset
- Global hotkeys you can change
- Points and settings are saved when you close it

## Run it

You need Windows and Python 3.10 or later.

```bash
pip install -r requirements.txt
python autoclicker.py
```

| Key | Action |
|---|---|
| <kbd>F6</kbd> | Start / stop |
| <kbd>F7</kbd> | Stop |
| <kbd>F8</kbd> | Add the point under the mouse |

To stop it in an emergency, move the mouse to the top-left corner of the screen.

## Image modes

Take a screenshot of the button with <kbd>Win</kbd>+<kbd>Shift</kbd>+<kbd>S</kbd>, save it as PNG and choose it with **Browse**. If it isn't found, lower the confidence a little.

If the target app runs as administrator, run this as administrator too.

## Build an exe

```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name AutoClicker autoclicker.py
```
