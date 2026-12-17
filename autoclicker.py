import json
import random
import sys
import threading
import time
from pathlib import Path

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import pyautogui
from pynput import keyboard

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0


def key_to_str(key) -> str | None:
    if isinstance(key, keyboard.Key):
        return key.name
    if isinstance(key, keyboard.KeyCode):
        if key.char and key.char.isprintable():
            return key.char.lower()
        if key.vk is not None:
            return f"vk_{key.vk}"
    return None


def key_display(s: str) -> str:
    if not s:
        return "?"
    if s.startswith("vk_"):
        return s.upper()
    return s.replace("_", " ").upper()


if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).parent
else:
    BASE_DIR = Path(__file__).parent
CONFIG_FILE = BASE_DIR / "autoclicker_settings.json"


class AutoClickerApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("AutoClicker")
        root.attributes("-topmost", True)
        root.resizable(False, False)

        self.running = False
        self.worker: threading.Thread | None = None
        self.points: list[tuple[int, int]] = []

        pad = {"padx": 8, "pady": 3}

        frm_click = ttk.LabelFrame(root, text="Click settings")
        frm_click.pack(fill="x", **pad)

        ttk.Label(frm_click, text="Interval (ms):").grid(row=0, column=0, sticky="w", **pad)
        self.var_interval = tk.StringVar(value="100")
        ttk.Entry(frm_click, textvariable=self.var_interval, width=8).grid(row=0, column=1, **pad)

        ttk.Label(frm_click, text="Button:").grid(row=0, column=2, sticky="w", **pad)
        self.var_button = tk.StringVar(value="left")
        ttk.Combobox(frm_click, textvariable=self.var_button, width=7, state="readonly",
                     values=("left", "right", "middle")).grid(row=0, column=3, **pad)

        ttk.Label(frm_click, text="Type:").grid(row=0, column=4, sticky="w", **pad)
        self.var_clicktype = tk.StringVar(value="single")
        ttk.Combobox(frm_click, textvariable=self.var_clicktype, width=7, state="readonly",
                     values=("single", "double")).grid(row=0, column=5, **pad)

        ttk.Label(frm_click, text="Start delay (s):").grid(row=1, column=0, sticky="w", **pad)
        self.var_delay = tk.StringVar(value="0")
        ttk.Entry(frm_click, textvariable=self.var_delay, width=8).grid(row=1, column=1, **pad)

        ttk.Label(frm_click, text="Jitter (%):").grid(row=1, column=2, sticky="w", **pad)
        self.var_jitter = tk.StringVar(value="0")
        ttk.Entry(frm_click, textvariable=self.var_jitter, width=8).grid(row=1, column=3, **pad)

        ttk.Label(frm_click, text="Offset (px):").grid(row=1, column=4, sticky="w", **pad)
        self.var_offset = tk.StringVar(value="0")
        ttk.Entry(frm_click, textvariable=self.var_offset, width=8).grid(row=1, column=5, **pad)

        frm_pts = ttk.LabelFrame(root, text="Points  (empty = click at current mouse position)")
        frm_pts.pack(fill="x", **pad)

        self.lst_points = tk.Listbox(frm_pts, height=5, width=30)
        self.lst_points.grid(row=0, column=0, rowspan=3, **pad)

        self.btn_capture = ttk.Button(frm_pts, text="Add point under mouse",
                                      command=self.capture_point)
        self.btn_capture.grid(row=0, column=1, sticky="ew", **pad)
        ttk.Button(frm_pts, text="Remove selected",
                   command=self.remove_point).grid(row=1, column=1, sticky="ew", **pad)
        ttk.Button(frm_pts, text="Clear all",
                   command=self.clear_points).grid(row=2, column=1, sticky="ew", **pad)

        frm_mode = ttk.LabelFrame(root, text="Run mode")
        frm_mode.pack(fill="x", **pad)

        self.var_mode = tk.StringVar(value="forever")

        ttk.Radiobutton(frm_mode, text="Run until stopped",
                        variable=self.var_mode, value="forever").grid(row=0, column=0, columnspan=3, sticky="w", **pad)

        ttk.Radiobutton(frm_mode, text="Click for", variable=self.var_mode,
                        value="seconds").grid(row=1, column=0, sticky="w", **pad)
        self.var_seconds = tk.StringVar(value="10")
        ttk.Entry(frm_mode, textvariable=self.var_seconds, width=8).grid(row=1, column=1, **pad)
        ttk.Label(frm_mode, text="seconds").grid(row=1, column=2, sticky="w", **pad)

        ttk.Radiobutton(frm_mode, text="Click", variable=self.var_mode,
                        value="count").grid(row=2, column=0, sticky="w", **pad)
        self.var_count = tk.StringVar(value="100")
        ttk.Entry(frm_mode, textvariable=self.var_count, width=8).grid(row=2, column=1, **pad)
        ttk.Label(frm_mode, text="times").grid(row=2, column=2, sticky="w", **pad)

        ttk.Radiobutton(frm_mode, text="Click until image appears (then stop)",
                        variable=self.var_mode, value="image").grid(row=3, column=0, columnspan=3, sticky="w", **pad)
        ttk.Radiobutton(frm_mode, text="Click ON the image whenever it is found",
                        variable=self.var_mode, value="imageclick").grid(row=4, column=0, columnspan=3, sticky="w", **pad)

        self.var_image = tk.StringVar(value="")
        ttk.Entry(frm_mode, textvariable=self.var_image, width=34).grid(row=5, column=0, columnspan=2, **pad)
        ttk.Button(frm_mode, text="Browse…", command=self.browse_image).grid(row=5, column=2, **pad)

        ttk.Label(frm_mode, text="Match confidence (0.5–1.0):").grid(row=6, column=0, sticky="w", **pad)
        self.var_confidence = tk.StringVar(value="0.8")
        ttk.Entry(frm_mode, textvariable=self.var_confidence, width=8).grid(row=6, column=1, **pad)

        frm_keys = ttk.LabelFrame(
            root, text="Hotkeys (global) — click a button, then press any key to bind it")
        frm_keys.pack(fill="x", **pad)

        self.var_key_start = tk.StringVar(value="f6")
        self.var_key_stop = tk.StringVar(value="f7")
        self.var_key_capture = tk.StringVar(value="f8")
        self.binding_target: str | None = None
        self.bind_buttons: dict[str, ttk.Button] = {}
        for col, (label, action) in enumerate((("Start/toggle:", "start"),
                                               ("Stop:", "stop"),
                                               ("Add point:", "capture"))):
            ttk.Label(frm_keys, text=label).grid(row=0, column=col * 2, sticky="w", **pad)
            btn = ttk.Button(frm_keys, width=10,
                             command=lambda a=action: self.begin_binding(a))
            btn.grid(row=0, column=col * 2 + 1, **pad)
            self.bind_buttons[action] = btn

        frm_ctl = ttk.Frame(root)
        frm_ctl.pack(fill="x", **pad)

        self.btn_start = ttk.Button(frm_ctl, command=self.start)
        self.btn_start.pack(side="left", expand=True, fill="x", padx=4)
        self.btn_stop = ttk.Button(frm_ctl, command=self.stop, state="disabled")
        self.btn_stop.pack(side="left", expand=True, fill="x", padx=4)

        self.var_status = tk.StringVar(value="Idle. Tip: move mouse to top-left corner to emergency-abort.")
        ttk.Label(root, textvariable=self.var_status, anchor="w").pack(fill="x", padx=8, pady=(0, 8))

        self.load_settings()
        self.update_key_labels()

        self.listener = keyboard.Listener(on_press=self.on_key)
        self.listener.daemon = True
        self.listener.start()

        root.protocol("WM_DELETE_WINDOW", self.on_close)

    def update_key_labels(self):
        k_start = key_display(self.var_key_start.get())
        k_stop = key_display(self.var_key_stop.get())
        k_cap = key_display(self.var_key_capture.get())
        self.btn_start.config(text=f"▶ Start ({k_start})")
        self.btn_stop.config(text=f"■ Stop ({k_stop})")
        self.btn_capture.config(text=f"Add point under mouse ({k_cap})")
        for action, var in (("start", self.var_key_start),
                            ("stop", self.var_key_stop),
                            ("capture", self.var_key_capture)):
            if self.binding_target == action:
                self.bind_buttons[action].config(text="Press a key…")
            else:
                self.bind_buttons[action].config(text=key_display(var.get()))
        self.root.title(f"AutoClicker  ({k_start} start | {k_stop} stop | {k_cap} add point)")

    def begin_binding(self, action: str):
        self.binding_target = action
        self.update_key_labels()
        self.set_status("Press any key to bind it (Esc to cancel).")

    def finish_binding(self, key, ks: str | None):
        action = self.binding_target
        self.binding_target = None
        if action is None:
            return
        if key == keyboard.Key.esc or ks is None:
            self.update_key_labels()
            return self.set_status("Binding cancelled.")
        target_var = {"start": self.var_key_start, "stop": self.var_key_stop,
                      "capture": self.var_key_capture}[action]
        others = [v for v in (self.var_key_start, self.var_key_stop, self.var_key_capture)
                  if v is not target_var]
        if any(v.get() == ks for v in others):
            self.update_key_labels()
            return self.set_status(f"'{key_display(ks)}' is already used by another action.")
        target_var.set(ks)
        self.update_key_labels()
        self.save_settings()
        self.set_status(f"Bound {action} to '{key_display(ks)}'.")

    def on_key(self, key):
        ks = key_to_str(key)
        if self.binding_target is not None:
            self.root.after(0, lambda: self.finish_binding(key, ks))
            return
        if ks is None:
            return
        if ks == self.var_key_start.get():
            self.root.after(0, self.toggle)
        elif ks == self.var_key_stop.get():
            self.root.after(0, self.stop)
        elif ks == self.var_key_capture.get():
            self.root.after(0, self.capture_point)

    def toggle(self):
        if self.running:
            self.stop()
        else:
            self.start()

    def capture_point(self):
        x, y = pyautogui.position()
        self.points.append((x, y))
        self.lst_points.insert("end", f"{len(self.points)}.  ({x}, {y})")
        self.set_status(f"Captured point ({x}, {y})")

    def remove_point(self):
        sel = self.lst_points.curselection()
        if not sel:
            return
        self.points.pop(sel[0])
        self.refresh_points()

    def clear_points(self):
        self.points.clear()
        self.refresh_points()

    def refresh_points(self):
        self.lst_points.delete(0, "end")
        for i, (x, y) in enumerate(self.points, 1):
            self.lst_points.insert("end", f"{i}.  ({x}, {y})")

    def browse_image(self):
        path = filedialog.askopenfilename(
            title="Pick the image to search for",
            filetypes=[("Images", "*.png;*.jpg;*.jpeg;*.bmp"), ("All files", "*.*")])
        if path:
            self.var_image.set(path)
            if self.var_mode.get() not in ("image", "imageclick"):
                self.var_mode.set("image")

    def load_settings(self):
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        simple = {
            "interval": self.var_interval, "button": self.var_button,
            "clicktype": self.var_clicktype, "delay": self.var_delay,
            "jitter": self.var_jitter, "offset": self.var_offset,
            "mode": self.var_mode, "seconds": self.var_seconds,
            "count": self.var_count, "image": self.var_image,
            "confidence": self.var_confidence, "key_start": self.var_key_start,
            "key_stop": self.var_key_stop, "key_capture": self.var_key_capture,
        }
        for name, var in simple.items():
            if name in data:
                value = str(data[name])
                if name.startswith("key_"):
                    value = value.lower()
                var.set(value)
        self.points = [tuple(p) for p in data.get("points", []) if len(p) == 2]
        self.refresh_points()

    def save_settings(self):
        data = {
            "interval": self.var_interval.get(), "button": self.var_button.get(),
            "clicktype": self.var_clicktype.get(), "delay": self.var_delay.get(),
            "jitter": self.var_jitter.get(), "offset": self.var_offset.get(),
            "mode": self.var_mode.get(), "seconds": self.var_seconds.get(),
            "count": self.var_count.get(), "image": self.var_image.get(),
            "confidence": self.var_confidence.get(), "key_start": self.var_key_start.get(),
            "key_stop": self.var_key_stop.get(), "key_capture": self.var_key_capture.get(),
            "points": self.points,
        }
        try:
            CONFIG_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except OSError:
            pass

    def start(self):
        if self.running:
            return
        try:
            interval = max(0.001, float(self.var_interval.get()) / 1000.0)
        except ValueError:
            return messagebox.showerror("AutoClicker", "Interval must be a number (milliseconds).")
        try:
            delay = max(0.0, float(self.var_delay.get() or 0))
        except ValueError:
            delay = 0.0
        try:
            jitter = min(90.0, max(0.0, float(self.var_jitter.get() or 0))) / 100.0
        except ValueError:
            jitter = 0.0
        try:
            offset = max(0, int(float(self.var_offset.get() or 0)))
        except ValueError:
            offset = 0

        mode = self.var_mode.get()
        limit_seconds = limit_count = None
        image_path = None
        confidence = 0.8

        if mode == "seconds":
            try:
                limit_seconds = float(self.var_seconds.get())
            except ValueError:
                return messagebox.showerror("AutoClicker", "Seconds must be a number.")
        elif mode == "count":
            try:
                limit_count = int(self.var_count.get())
            except ValueError:
                return messagebox.showerror("AutoClicker", "Click count must be a whole number.")
        elif mode in ("image", "imageclick"):
            image_path = self.var_image.get().strip()
            if not image_path or not Path(image_path).is_file():
                return messagebox.showerror("AutoClicker", "Pick a valid image file first (Browse…).")
            try:
                confidence = min(1.0, max(0.5, float(self.var_confidence.get())))
            except ValueError:
                confidence = 0.8

        self.running = True
        self.btn_start.config(state="disabled")
        self.btn_stop.config(state="normal")
        self.save_settings()

        self.worker = threading.Thread(
            target=self.click_loop,
            args=(interval, self.var_button.get(),
                  2 if self.var_clicktype.get() == "double" else 1,
                  list(self.points), limit_seconds, limit_count,
                  mode, image_path, confidence, delay, jitter, offset),
            daemon=True)
        self.worker.start()

    def stop(self):
        self.running = False

    def finish(self, message: str):
        self.running = False
        self.btn_start.config(state="normal")
        self.btn_stop.config(state="disabled")
        self.set_status(message)

    def set_status(self, message: str):
        self.var_status.set(message)

    def click_loop(self, interval, button, clicks, points, limit_seconds, limit_count,
                   mode, image_path, confidence, delay, jitter, offset):
        done = 0
        try:
            end_delay = time.monotonic() + delay
            while self.running and time.monotonic() < end_delay:
                remaining = end_delay - time.monotonic()
                self.ui(lambda r=remaining: self.set_status(f"Starting in {r:.1f}s…"))
                time.sleep(min(0.1, remaining))
            if not self.running:
                return self.ui(lambda: self.finish("Cancelled during start delay."))

            start_time = time.monotonic()
            point_index = 0
            last_image_check = 0.0
            last_status = 0.0

            while self.running:
                now = time.monotonic()

                if limit_seconds is not None and now - start_time >= limit_seconds:
                    return self.ui(lambda: self.finish(f"Done: ran {limit_seconds:g}s, {done} clicks."))
                if limit_count is not None and done >= limit_count:
                    return self.ui(lambda: self.finish(f"Done: {done} clicks."))
                if mode == "image" and now - last_image_check >= 0.5:
                    last_image_check = now
                    if self.find_image(image_path, confidence):
                        return self.ui(lambda: self.finish(f"Image found — stopped after {done} clicks."))

                if mode == "imageclick":
                    box = self.find_image(image_path, confidence)
                    if box:
                        cx, cy = pyautogui.center(box)
                        cx, cy = self.jitter_point(cx, cy, offset)
                        pyautogui.click(x=cx, y=cy, clicks=clicks, button=button)
                        done += 1
                elif points:
                    x, y = points[point_index % len(points)]
                    point_index += 1
                    x, y = self.jitter_point(x, y, offset)
                    pyautogui.click(x=x, y=y, clicks=clicks, button=button)
                    done += 1
                else:
                    pyautogui.click(clicks=clicks, button=button)
                    done += 1

                if now - last_status >= 0.5:
                    last_status = now
                    elapsed = now - start_time
                    self.ui(lambda d=done, e=elapsed: self.set_status(
                        f"Running… {d} clicks, {e:.0f}s elapsed."))

                sleep = interval
                if jitter:
                    sleep *= random.uniform(1 - jitter, 1 + jitter)
                time.sleep(max(0.001, sleep))
        except pyautogui.FailSafeException:
            self.ui(lambda: self.finish("Aborted by failsafe (mouse in top-left corner)."))
        except Exception as exc:
            self.ui(lambda: self.finish(f"Error: {exc}"))
        else:
            self.ui(lambda d=done: self.finish(f"Stopped. {d} clicks."))

    @staticmethod
    def jitter_point(x, y, offset):
        if offset:
            x += random.randint(-offset, offset)
            y += random.randint(-offset, offset)
        return x, y

    @staticmethod
    def find_image(image_path, confidence):
        try:
            return pyautogui.locateOnScreen(image_path, confidence=confidence)
        except pyautogui.ImageNotFoundException:
            return None
        except Exception:
            try:
                return pyautogui.locateOnScreen(image_path)
            except Exception:
                return None

    def ui(self, fn):
        self.root.after(0, fn)

    def on_close(self):
        self.running = False
        self.save_settings()
        self.listener.stop()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    AutoClickerApp(root)
    root.mainloop()
