import tkinter as tk
from tkinter import ttk
import winsound
import threading
import time
import sys

from pystray import Icon, Menu, MenuItem
from PIL import Image, ImageDraw, ImageFont


def make_icon_image(value: str, unit: str) -> Image.Image:
    """Рисует иконку: крупное значение + маленькая подпись единицы.
    Фон белый, текст чёрный, по краям тонкая чёрная рамка.
    """
    size = 128
    # Белый фон
    img = Image.new("RGBA", (size, size), (255, 255, 255, 255))
    d = ImageDraw.Draw(img)

    # Крупный шрифт для значения
    big_font = None
    for fs in range(80, 20, -4):
        try:
            big_font = ImageFont.truetype("arialbd.ttf", fs)
        except OSError:
            try:
                big_font = ImageFont.truetype("arial.ttf", fs)
            except OSError:
                big_font = ImageFont.load_default()
        bbox = d.textbbox((0, 0), value, font=big_font)
        if (bbox[2] - bbox[0]) <= size - 16:
            break

    # Маленький шрифт для подписи
    try:
        small_font = ImageFont.truetype("arial.ttf", 16)
    except OSError:
        small_font = ImageFont.load_default()

    # Центрируем крупное значение чуть выше центра
    bbox = d.textbbox((0, 0), value, font=big_font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    x = (size - tw) // 2 - bbox[0]
    y = (size - th) // 2 - bbox[1] - 12
    d.text((x, y), value, fill=(0, 0, 0), font=big_font)   # чёрный текст

    # Подпись единицы внизу (чёрная)
    label = unit
    bbox2 = d.textbbox((0, 0), label, font=small_font)
    lw = bbox2[2] - bbox2[0]
    lx = (size - lw) // 2 - bbox2[0]
    ly = size - 28
    d.text((lx, ly), label, fill=(0, 0, 0), font=small_font)

    # Тонкая чёрная рамка по краям
    d.rectangle([(0, 0), (size - 1, size - 1)], outline="black", width=1)

    return img


class TimerApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Таймер")
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self.remaining = 0
        self.running = False
        self.paused = False
        self.thread = None
        self._stop_thread = False
        self._cycle = 0  # 0=часы, 1=минуты, 2=секунды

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

        self.display = ttk.Label(frm, text="00:00:00", font=("Segoe UI", 20, "bold"))
        self.display.grid(row=2, column=0, columnspan=3, pady=10)

        self.btn_start = ttk.Button(frm, text="Старт", command=self.start)
        self.btn_start.grid(row=3, column=0, padx=4, pady=4)

        self.btn_pause = ttk.Button(frm, text="Пауза", command=self.pause)
        self.btn_pause.grid(row=3, column=1, padx=4, pady=4)

        self.btn_stop = ttk.Button(frm, text="Стоп", command=self.stop)
        self.btn_stop.grid(row=3, column=2, padx=4, pady=4)

        # --- Tray ---
        self._make_tray_icon()

        self._tray_thread = threading.Thread(target=self.tray_icon.run, daemon=True)
        self._tray_thread.start()

        self.root.mainloop()

    def _make_tray_icon(self):
        img = make_icon_image("00", "ч")

        menu = Menu(
            MenuItem("Показать", self._show_window, default=True),
            MenuItem("Выход", self._quit_from_tray),
        )
        self.tray_icon = Icon("timer", img, "Таймер", menu)

    def _show_window(self, *_):
        self.root.after(0, lambda: self.root.deiconify())

    def _quit_from_tray(self, *_):
        self._stop_thread = True
        self.tray_icon.stop()
        self.root.after(0, self.root.destroy)

    def _on_close(self):
        self.root.withdraw()

    # --- Логика ---
    def start(self):
        if self.paused:
            self.paused = False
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

        self.running = True
        self.paused = False
        self._stop_thread = False
        self._cycle = 0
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
        self.tray_icon.title = full  # tooltip с полным временем

        # Чередуем: часы → минуты → секунды
        if secs > 0:
            if self._cycle == 0:
                value, unit = f"{h:02}", "ч"
            elif self._cycle == 1:
                value, unit = f"{m:02}", "м"
            else:
                value, unit = f"{s:02}", "с"
            self._cycle = (self._cycle + 1) % 3
        else:
            value, unit = "00", "ч"

        self.tray_icon.icon = make_icon_image(value, unit)

    def _alarm(self):
        for _ in range(3):
            winsound.Beep(750, 500)
            time.sleep(0.2)
        self.tray_icon.notify("Время вышло!", "Таймер")


if __name__ == "__main__":
    TimerApp()