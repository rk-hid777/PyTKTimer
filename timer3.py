import tkinter as tk
from tkinter import ttk
import winsound
import threading
import time
import sys
import subprocess
import os

from pystray import Icon, Menu, MenuItem
from PIL import Image, ImageDraw, ImageFont


def make_icon_image(value: str, line_color, text_color=(0, 0, 0)) -> Image.Image:
    size = 128
    img = Image.new("RGBA", (size, size), (255, 255, 255, 255))
    d = ImageDraw.Draw(img)

    big_font = None
    for fs in range(100, 20, -4):
        try:
            big_font = ImageFont.truetype("arialbd.ttf", fs)
        except OSError:
            try:
                big_font = ImageFont.truetype("arial.ttf", fs)
            except OSError:
                big_font = ImageFont.load_default()
        bbox = d.textbbox((0, 0), value, font=big_font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        if tw <= size - 12 and th <= size - 20:
            break

    bbox = d.textbbox((0, 0), value, font=big_font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    x = (size - tw) // 2 - bbox[0]
    y = (size - th) // 2 - bbox[1]
    d.text((x, y), value, fill=text_color, font=big_font)

    line_height = 8
    if line_color == "red":
        rgb = (255, 0, 0)
    elif line_color == "green":
        rgb = (0, 255, 0)
    elif line_color == "blue":
        rgb = (0, 0, 255)
    elif line_color == "black":
        rgb = (0, 0, 0)
    else:
        rgb = line_color if isinstance(line_color, tuple) else (0, 0, 0)

    d.rectangle([(0, size - line_height), (size, size)], fill=rgb)
    d.rectangle([(0, 0), (size - 1, size - 1)], outline="black", width=1)
    return img


class TimerApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("HoaxTimer")
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self.remaining = 0
        self.running = False
        self.paused = False
        self.thread = None
        self._stop_thread = False
        self._cycle = 0
        self.components = []
        self.orange_threshold_sec = 10 * 60
        self.red_threshold_sec = 5 * 60

        # --- UI ---
        frm = ttk.Frame(self.root, padding=12)
        frm.grid()

        ttk.Label(frm, text="Часы").grid(row=0, column=0, padx=4)
        ttk.Label(frm, text="Мин").grid(row=0, column=1, padx=4)
        ttk.Label(frm, text="Сек").grid(row=0, column=2, padx=4)

        self.e_h = ttk.Entry(frm, width=5, justify="center")
        self.e_h.insert(0, "0")
        self.e_h.grid(row=1, column=0, padx=4)

        self.e_m = ttk.Entry(frm, width=5, justify="center")
        self.e_m.insert(0, "5")
        self.e_m.grid(row=1, column=1, padx=4)

        self.e_s = ttk.Entry(frm, width=5, justify="center")
        self.e_s.insert(0, "0")
        self.e_s.grid(row=1, column=2, padx=4)

        self.line_h = tk.Frame(frm, bg="red", height=6, width=1)
        self.line_h.grid(row=2, column=0, padx=4, pady=(2, 0), sticky="ew")
        self.line_h.grid_propagate(False)

        self.line_m = tk.Frame(frm, bg="green", height=6, width=1)
        self.line_m.grid(row=2, column=1, padx=4, pady=(2, 0), sticky="ew")
        self.line_m.grid_propagate(False)

        self.line_s = tk.Frame(frm, bg="blue", height=6, width=1)
        self.line_s.grid(row=2, column=2, padx=4, pady=(2, 0), sticky="ew")
        self.line_s.grid_propagate(False)

        self.display = ttk.Label(frm, text="00:00:00", font=("Segoe UI", 20, "bold"))
        self.display.grid(row=3, column=0, columnspan=3, pady=10)

        self.btn_start = ttk.Button(frm, text="Старт", command=self.start)
        self.btn_start.grid(row=4, column=0, padx=4, pady=4)

        self.btn_pause = ttk.Button(frm, text="Пауза", command=self.pause)
        self.btn_pause.grid(row=4, column=1, padx=4, pady=4)

        self.btn_stop = ttk.Button(frm, text="Стоп", command=self.stop)
        self.btn_stop.grid(row=4, column=2, padx=4, pady=4)

        self.btn_reset = ttk.Button(frm, text="Сброс", command=self.reset)
        self.btn_reset.grid(row=5, column=0, padx=4, pady=4)

        threshold_frame = ttk.Frame(frm)
        threshold_frame.grid(row=5, column=1, columnspan=2, padx=4, pady=4, sticky="w")

        ttk.Label(threshold_frame, text="Порог(мин):").pack(side=tk.LEFT, padx=(0, 4))

        self.e_orange = ttk.Entry(threshold_frame, width=5, justify="center", foreground="orange")
        self.e_orange.insert(0, "10")
        self.e_orange.pack(side=tk.LEFT, padx=(0, 2))

        ttk.Label(threshold_frame, text=">").pack(side=tk.LEFT, padx=(0, 2))

        self.e_red = ttk.Entry(threshold_frame, width=5, justify="center", foreground="red")
        self.e_red.insert(0, "5")
        self.e_red.pack(side=tk.LEFT)

        # --- Tray ---
        self._make_tray_icon()
        self._tray_thread = threading.Thread(target=self.tray_icon.run, daemon=True)
        self._tray_thread.start()

        # НЕМЕДЛЕННО отправляем уведомление, чтобы "разбудить" иконку
        # Задержка нужна, чтобы поток трея успел запуститься
        self.root.after(500, self._notify_start)

        # Позиционирование окна
        self.root.update_idletasks()
        w = self.root.winfo_width()
        h = self.root.winfo_height()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        self.root.geometry(f"+{sw - w - 20}+{sh - h - 100}")

        self.root.mainloop()

    def _notify_start(self):
        """Отправляет уведомление при запуске, чтобы иконка появилась в трее."""
        try:
            self.tray_icon.notify("Иконка добавлена в системный трей.\n"
                                  "Если она скрыта, перетащите её в основную панель.",
                                  "HoaxTimer")
        except Exception:
            pass

    def _make_tray_icon(self):
        img = make_icon_image("00", "black", (0, 0, 0))
        menu = Menu(
            MenuItem("Показать", self._show_window, default=True),
            MenuItem("Настройки области уведомлений", self._open_tray_settings),
            MenuItem("Выход", self._quit_from_tray),
        )
        self.tray_icon = Icon("HoaxTimer", img, "HoaxTimer", menu)

    def _open_tray_settings(self, *_):
        try:
            os.startfile("ms-settings:taskbar")
        except Exception:
            try:
                subprocess.Popen("control.exe /name Microsoft.Taskbar", shell=True)
            except Exception:
                self.tray_icon.notify(
                    "Не удалось открыть настройки.\n"
                    "Настройте отображение значков вручную:\n"
                    "ПКМ по панели задач → Параметры панели задач",
                    "HoaxTimer"
                )

    def _show_window(self, *_):
        self.root.after(0, lambda: self.root.deiconify())

    def _quit_from_tray(self, *_):
        self._stop_thread = True
        self.tray_icon.stop()
        self.root.after(0, self.root.destroy)

    def _on_close(self):
        self.root.withdraw()

    def reset(self):
        self.stop()
        self.e_h.delete(0, tk.END)
        self.e_h.insert(0, "0")
        self.e_m.delete(0, tk.END)
        self.e_m.insert(0, "5")
        self.e_s.delete(0, tk.END)
        self.e_s.insert(0, "0")
        self.display.config(text="00:05:00")
        self.tray_icon.icon = make_icon_image("00", "black", (0, 0, 0))
        self.tray_icon.title = "00:05:00"

    def start(self):
        if self.paused:
            self.paused = False
            return
        if self.running:
            return

        try:
            h = int(self.e_h.get() or 0)
            m = int(self.e_m.get() or 0)
            s = int(self.e_s.get() or 0)
        except ValueError:
            self.display.config(text="Ошибка ввода")
            return

        self.remaining = h * 3600 + m * 60 + s
        if self.remaining <= 0:
            self.display.config(text="Задайте время")
            return

        try:
            orange = int(self.e_orange.get() or 10)
            red = int(self.e_red.get() or 5)
        except ValueError:
            orange, red = 10, 5

        if red > orange:
            red = orange
            self.e_red.delete(0, tk.END)
            self.e_red.insert(0, str(red))

        self.orange_threshold_sec = orange * 60
        self.red_threshold_sec = red * 60

        self.components = []
        if h > 0:
            self.components = [('h', 'red'), ('m', 'green'), ('s', 'blue')]
        elif m > 0:
            self.components = [('m', 'green'), ('s', 'blue')]
        else:
            self.components = [('s', 'blue')]

        self._cycle = 0
        self.running = True
        self.paused = False
        self._stop_thread = False
        self.thread = threading.Thread(target=self._tick, daemon=True)
        self.thread.start()

    def pause(self):
        if self.running:
            self.paused = not self.paused

    def stop(self):
        self._stop_thread = True
        self.running = False
        self.paused = False
        self.remaining = 0
        self._update_display(0)

    def _tick(self):
        while not self._stop_thread:
            if not self.paused:
                self.remaining -= 1
                if self.remaining <= 0:
                    self.running = False
                    self.remaining = 0
                    self.root.after(0, self._update_display, 0)
                    self.root.after(0, self._alarm)
                    return
                self.root.after(0, self._update_display, self.remaining)
            time.sleep(1)

    def _update_display(self, secs):
        h = secs // 3600
        m = (secs % 3600) // 60
        s = secs % 60
        full = f"{h:02}:{m:02}:{s:02}"
        self.display.config(text=full)
        self.tray_icon.title = full

        if secs == 0:
            text_color = (0, 0, 0)
            value = "00"
            line_color = "black"
        else:
            if self.components:
                comp_type, line_color = self.components[self._cycle % len(self.components)]
                if comp_type == 'h':
                    value = f"{h:02}"
                elif comp_type == 'm':
                    value = f"{m:02}"
                else:
                    value = f"{s:02}"
                self._cycle = (self._cycle + 1) % len(self.components)
            else:
                value = "00"
                line_color = "black"

            if secs < self.red_threshold_sec:
                text_color = (255, 0, 0)
            elif secs < self.orange_threshold_sec:
                text_color = (255, 165, 0)
            else:
                text_color = (0, 0, 0)

        self.tray_icon.icon = make_icon_image(value, line_color, text_color)

    def _alarm(self):
        for _ in range(5):
            winsound.Beep(750, 500)
            time.sleep(0.2)
        self.tray_icon.notify("Время вышло!", "HoaxTimer")


if __name__ == "__main__":
    TimerApp()