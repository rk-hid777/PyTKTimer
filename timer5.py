# ═══════════════════════════════════════════════════════════════════
#  HoaxTimer – полная история версий
# ═══════════════════════════════════════════════════════════════════
#  1.01 – Убрано стартовое уведомление о добавлении иконки в трей
#  1.02 – Исправлена минимизация (кнопка «–» теперь скрывает в трей)
#  1.03 – Single-instance (мьютекс), иконка H для неактивного состояния
#  1.04 – Исправлено отображение иконки H (стабильная)
#  1.05 – При окончании таймера показывается смайлик 🙂
#  1.06 – Смайлик анимирован (улыбка растягивается)
#  1.07 – Исправлена логика: при 00 сразу смайлик, анимация после звука
#  1.08 – Устранено мерцание при запуске, исправлена минимизация
#  1.09 – Окно позиционируется над треем, не уезжает за экран
#  1.10 – Размер окна 320×240 (всё помещается)
#  1.11 – Начальные значения: 0:25:0, пороги 10/5, иконка окна H
#  1.12 – Часы и минуты жирным, секунды обычным в иконке (изменён вывод)
#  1.13 – Исправлено: часы/минуты жирные, секунды обычные (работает)
#  1.14 – Динамическая ротация: часы (≥1ч), минуты (≥1м), иначе секунды
#  1.15 – Добавлена статусная строка с версией
#  1.16 – Кнопка «Сброс» перенесена ниже, пороги сдвинуты влево
#  1.17 – Автоопределение языка (русский/английский), окно 290px
#  1.18 – Элементы увеличены, ширина 320 (убрана пустота)
#  1.19 – Уменьшены отступы, окно 300×265, компактно
#  1.20 – Добавлена полная история изменений в комментариях
# ═══════════════════════════════════════════════════════════════════

import tkinter as tk
from tkinter import ttk
import winsound
import threading
import time
import sys
import subprocess
import os
import ctypes
import ctypes.wintypes
import locale

from pystray import Icon, Menu, MenuItem
from PIL import Image, ImageDraw, ImageFont, ImageTk


# ---------- Определение языка ----------
def get_system_language():
    try:
        lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        if lang_id == 1049:
            return 'ru'
    except:
        pass
    return 'en'

LANG = get_system_language()

# ---------- Тексты ----------
TEXTS = {
    'ru': {
        'title': 'HoaxTimer',
        'hours': 'Часы',
        'minutes': 'Мин',
        'seconds': 'Сек',
        'start': 'Старт',
        'pause': 'Пауза',
        'stop': 'Стоп',
        'reset': 'Сброс',
        'threshold': 'Порог(мин):',
        'status': 'HoaxTimer v1.20',
        'tray_title': 'HoaxTimer',
        'tray_show': 'Показать',
        'tray_settings': 'Настройки области уведомлений',
        'tray_exit': 'Выход',
        'notify_timeout': 'Время вышло!',
        'notify_settings_error': 'Не удалось открыть настройки.\n'
                                 'Настройте отображение значков вручную:\n'
                                 'ПКМ по панели задач → Параметры панели задач',
        'error_input': 'Ошибка ввода',
        'set_time': 'Задайте время',
    },
    'en': {
        'title': 'HoaxTimer',
        'hours': 'H',
        'minutes': 'M',
        'seconds': 'S',
        'start': 'Start',
        'pause': 'Pause',
        'stop': 'Stop',
        'reset': 'Reset',
        'threshold': 'Threshold(m):',
        'status': 'HoaxTimer v1.20',
        'tray_title': 'HoaxTimer',
        'tray_show': 'Show',
        'tray_settings': 'Tray settings',
        'tray_exit': 'Exit',
        'notify_timeout': "Time's up!",
        'notify_settings_error': 'Could not open settings.\n'
                                 'Configure icon display manually:\n'
                                 'Right-click taskbar → Taskbar settings',
        'error_input': 'Input error',
        'set_time': 'Set time',
    }
}

T = TEXTS[LANG]

# ---------- Single-instance ----------
mutex_handle = None

def acquire_lock():
    global mutex_handle
    mutex_handle = ctypes.windll.kernel32.CreateMutexW(None, False, "HoaxTimerMutex")
    if ctypes.windll.kernel32.GetLastError() == 183:
        return False
    return True

def release_lock():
    global mutex_handle
    if mutex_handle:
        ctypes.windll.kernel32.CloseHandle(mutex_handle)
        mutex_handle = None
# --------------------------------------------------

def create_h_icon(size=128):
    img = Image.new("RGBA", (size, size), (26, 26, 46, 255))
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arialbd.ttf", int(size * 0.65))
    except:
        font = ImageFont.load_default()
    bbox = d.textbbox((0, 0), "H", font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    x = (size - tw) // 2 - bbox[0]
    y = (size - th) // 2 - bbox[1] + 4
    d.text((x, y), "H", fill=(230, 230, 230, 255), font=font)
    d.rectangle([(0, 0), (size-1, size-1)], outline=(200, 200, 200, 128), width=2)
    return img


def create_window_icon(size=32):
    img = Image.new("RGBA", (size, size), (26, 26, 46, 255))
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arialbd.ttf", int(size * 0.7))
    except:
        font = ImageFont.load_default()
    bbox = d.textbbox((0, 0), "H", font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    x = (size - tw) // 2 - bbox[0]
    y = (size - th) // 2 - bbox[1] + 2
    d.text((x, y), "H", fill=(230, 230, 230, 255), font=font)
    d.rectangle([(0, 0), (size-1, size-1)], outline=(200, 200, 200, 128), width=1)
    return img


def create_smile_icon(wide=False, size=128):
    img = Image.new("RGBA", (size, size), (255, 255, 255, 255))
    d = ImageDraw.Draw(img)

    eye_radius = int(size * 0.12)
    eye_y = int(size * 0.35)
    eye_offset = int(size * 0.22)
    d.ellipse((size//2 - eye_offset - eye_radius, eye_y - eye_radius,
               size//2 - eye_offset + eye_radius, eye_y + eye_radius), fill=(0,0,0))
    d.ellipse((size//2 + eye_offset - eye_radius, eye_y - eye_radius,
               size//2 + eye_offset + eye_radius, eye_y + eye_radius), fill=(0,0,0))

    if wide:
        smile_rect = (int(size*0.15), int(size*0.35), int(size*0.85), int(size*0.9))
        line_width = int(size*0.1)
    else:
        smile_rect = (int(size*0.2), int(size*0.4), int(size*0.8), int(size*0.9))
        line_width = int(size*0.08)
    d.arc(smile_rect, start=0, end=180, fill=(255, 0, 0), width=line_width)

    d.rectangle([(0, 0), (size-1, size-1)], outline=(0, 0, 0, 128), width=2)
    return img


def make_icon_image(value: str, line_color, text_color=(0, 0, 0), bold=False) -> Image.Image:
    size = 128
    img = Image.new("RGBA", (size, size), (255, 255, 255, 255))
    d = ImageDraw.Draw(img)

    font = None
    if bold:
        font_names = ["arialbd.ttf", "arial.ttf"]
    else:
        font_names = ["arial.ttf", "arialbd.ttf"]
    for fs in range(100, 20, -4):
        for name in font_names:
            try:
                font = ImageFont.truetype(name, fs)
            except:
                continue
            if font is not None:
                break
        if font is None:
            font = ImageFont.load_default()
        bbox = d.textbbox((0, 0), value, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        if tw <= size - 12 and th <= size - 20:
            break

    if font is None:
        font = ImageFont.load_default()

    bbox = d.textbbox((0, 0), value, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    x = (size - tw) // 2 - bbox[0]
    y = (size - th) // 2 - bbox[1]
    d.text((x, y), value, fill=text_color, font=font)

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
        if not acquire_lock():
            self._show_existing_window()
            sys.exit(0)

        self.root = tk.Tk()
        self.root.title(T['title'])
        self.root.resizable(False, False)

        icon_img = create_window_icon()
        photo = ImageTk.PhotoImage(icon_img)
        self.root.iconphoto(True, photo)

        self.default_h = 0
        self.default_m = 25
        self.default_s = 0
        self.default_orange = 10
        self.default_red = 5

        self.root.withdraw()

        WIDTH = 300
        HEIGHT = 265
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = sw - WIDTH - 20
        y = sh - HEIGHT - 80
        if x < 0:
            x = 0
        if y < 0:
            y = 0
        self.root.geometry(f"{WIDTH}x{HEIGHT}+{x}+{y}")

        self.root.iconify = self._custom_iconify
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self.remaining = 0
        self.running = False
        self.paused = False
        self.finished_naturally = False
        self.animation_active = False
        self.thread = None
        self._stop_thread = False
        self._cycle = 0
        self.current_components = []
        self.orange_threshold_sec = self.default_orange * 60
        self.red_threshold_sec = self.default_red * 60

        # --- UI ---
        frm = ttk.Frame(self.root, padding=10)
        frm.grid()

        ttk.Label(frm, text=T['hours']).grid(row=0, column=0, padx=3)
        ttk.Label(frm, text=T['minutes']).grid(row=0, column=1, padx=3)
        ttk.Label(frm, text=T['seconds']).grid(row=0, column=2, padx=3)

        self.e_h = ttk.Entry(frm, width=5, justify="center")
        self.e_h.insert(0, str(self.default_h))
        self.e_h.grid(row=1, column=0, padx=3)

        self.e_m = ttk.Entry(frm, width=5, justify="center")
        self.e_m.insert(0, str(self.default_m))
        self.e_m.grid(row=1, column=1, padx=3)

        self.e_s = ttk.Entry(frm, width=5, justify="center")
        self.e_s.insert(0, str(self.default_s))
        self.e_s.grid(row=1, column=2, padx=3)

        self.line_h = tk.Frame(frm, bg="red", height=6, width=1)
        self.line_h.grid(row=2, column=0, padx=3, pady=(2, 0), sticky="ew")
        self.line_h.grid_propagate(False)

        self.line_m = tk.Frame(frm, bg="green", height=6, width=1)
        self.line_m.grid(row=2, column=1, padx=3, pady=(2, 0), sticky="ew")
        self.line_m.grid_propagate(False)

        self.line_s = tk.Frame(frm, bg="blue", height=6, width=1)
        self.line_s.grid(row=2, column=2, padx=3, pady=(2, 0), sticky="ew")
        self.line_s.grid_propagate(False)

        self.display = ttk.Label(frm, text="00:25:00", font=("Segoe UI", 20, "bold"))
        self.display.grid(row=3, column=0, columnspan=3, pady=8)

        self.btn_start = ttk.Button(frm, text=T['start'], command=self.start)
        self.btn_start.grid(row=4, column=0, padx=3, pady=3)

        self.btn_pause = ttk.Button(frm, text=T['pause'], command=self.pause)
        self.btn_pause.grid(row=4, column=1, padx=3, pady=3)

        self.btn_stop = ttk.Button(frm, text=T['stop'], command=self.stop)
        self.btn_stop.grid(row=4, column=2, padx=3, pady=3)

        threshold_frame = ttk.Frame(frm)
        threshold_frame.grid(row=5, column=0, columnspan=3, padx=3, pady=3, sticky="w")

        ttk.Label(threshold_frame, text=T['threshold']).pack(side=tk.LEFT, padx=(0, 3))

        self.e_orange = ttk.Entry(threshold_frame, width=5, justify="center", foreground="orange")
        self.e_orange.insert(0, str(self.default_orange))
        self.e_orange.pack(side=tk.LEFT, padx=(0, 2))

        ttk.Label(threshold_frame, text=">").pack(side=tk.LEFT, padx=(0, 2))

        self.e_red = ttk.Entry(threshold_frame, width=5, justify="center", foreground="red")
        self.e_red.insert(0, str(self.default_red))
        self.e_red.pack(side=tk.LEFT)

        self.btn_reset = ttk.Button(frm, text=T['reset'], command=self.reset)
        self.btn_reset.grid(row=6, column=0, padx=3, pady=(0, 3), sticky="w")

        status = ttk.Label(frm, text=T['status'], font=("Segoe UI", 8, "italic"), foreground="gray")
        status.grid(row=7, column=0, columnspan=3, padx=3, pady=(3, 0), sticky="e")

        # --- Tray ---
        self._make_tray_icon()
        self._tray_thread = threading.Thread(target=self.tray_icon.run, daemon=True)
        self._tray_thread.start()

        self.root.deiconify()

        self.root.mainloop()

    def _show_existing_window(self):
        try:
            import win32gui
            win32gui.EnumWindows(
                lambda hwnd, _: (
                    win32gui.ShowWindow(hwnd, 5),
                    win32gui.SetForegroundWindow(hwnd)
                ) if win32gui.GetWindowText(hwnd) == "HoaxTimer" else None,
                None
            )
        except:
            pass

    def _custom_iconify(self):
        self.root.withdraw()

    def _make_tray_icon(self):
        img = create_h_icon()
        menu = Menu(
            MenuItem(T['tray_show'], self._show_window, default=True),
            MenuItem(T['tray_settings'], self._open_tray_settings),
            MenuItem(T['tray_exit'], self._quit_from_tray),
        )
        self.tray_icon = Icon("HoaxTimer", img, T['tray_title'], menu)

    def _open_tray_settings(self, *_):
        try:
            os.startfile("ms-settings:taskbar")
        except Exception:
            try:
                subprocess.Popen("control.exe /name Microsoft.Taskbar", shell=True)
            except Exception:
                self.tray_icon.notify(T['notify_settings_error'], T['tray_title'])

    def _show_window(self, *_):
        self.root.after(0, lambda: self.root.deiconify())

    def _quit_from_tray(self, *_):
        self._stop_thread = True
        self.stop_animation()
        self.tray_icon.stop()
        self.root.after(0, self.root.destroy)
        release_lock()

    def _on_close(self):
        self.root.withdraw()

    def reset(self):
        self.stop()
        self.e_h.delete(0, tk.END); self.e_h.insert(0, str(self.default_h))
        self.e_m.delete(0, tk.END); self.e_m.insert(0, str(self.default_m))
        self.e_s.delete(0, tk.END); self.e_s.insert(0, str(self.default_s))
        self.e_orange.delete(0, tk.END); self.e_orange.insert(0, str(self.default_orange))
        self.e_red.delete(0, tk.END); self.e_red.insert(0, str(self.default_red))
        self.display.config(text="00:25:00")
        self.finished_naturally = False
        self.stop_animation()
        self.tray_icon.icon = create_h_icon()
        self.tray_icon.title = "HoaxTimer"

    def start(self):
        if self.paused:
            self.paused = False
            return
        if self.running:
            return

        self.stop_animation()
        self.finished_naturally = False

        try:
            h = int(self.e_h.get() or 0)
            m = int(self.e_m.get() or 0)
            s = int(self.e_s.get() or 0)
        except ValueError:
            self.display.config(text=T['error_input'])
            return

        total = h * 3600 + m * 60 + s
        if total <= 0:
            self.display.config(text=T['set_time'])
            return

        self.remaining = total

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

        self._cycle = 0
        self.current_components = []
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
        self.finished_naturally = False
        self.stop_animation()
        self._update_display(0)
        self.tray_icon.icon = create_h_icon()
        self.tray_icon.title = "HoaxTimer"

    def _tick(self):
        while not self._stop_thread:
            if not self.paused:
                self.remaining -= 1
                if self.remaining <= 0:
                    self.running = False
                    self.remaining = 0
                    self.finished_naturally = True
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

        if self.finished_naturally and secs == 0:
            self.tray_icon.icon = create_smile_icon(wide=False)
            return

        if secs == 0:
            self.tray_icon.icon = create_h_icon()
            return

        if secs >= 3600:
            new_components = [('h', 'red'), ('m', 'green'), ('s', 'blue')]
        elif secs >= 60:
            new_components = [('m', 'green'), ('s', 'blue')]
        else:
            new_components = [('s', 'blue')]

        if new_components != self.current_components:
            self.current_components = new_components
            self._cycle = 0

        if self.current_components:
            comp_type, line_color = self.current_components[self._cycle % len(self.current_components)]
            if comp_type == 'h':
                value = f"{h:02}"
                bold = True
            elif comp_type == 'm':
                value = f"{m:02}"
                bold = True
            else:
                value = f"{s:02}"
                bold = False
            self._cycle = (self._cycle + 1) % len(self.current_components)
        else:
            value = "00"
            line_color = "black"
            bold = False

        if secs < self.red_threshold_sec:
            text_color = (255, 0, 0)
        elif secs < self.orange_threshold_sec:
            text_color = (255, 165, 0)
        else:
            text_color = (0, 0, 0)

        self.tray_icon.icon = make_icon_image(value, line_color, text_color, bold)

    def _alarm(self):
        for _ in range(5):
            winsound.Beep(750, 500)
            time.sleep(0.2)
        self.tray_icon.notify(T['notify_timeout'], T['tray_title'])
        self.start_animation()

    # ---------- Анимация смайлика ----------
    def start_animation(self):
        if self.animation_active:
            return
        self.animation_active = True
        threading.Thread(target=self._animate_smile, daemon=True).start()

    def stop_animation(self):
        self.animation_active = False

    def _animate_smile(self):
        wide = False
        while self.animation_active:
            if wide:
                img = create_smile_icon(wide=True)
            else:
                img = create_smile_icon(wide=False)
            self.tray_icon.icon = img
            wide = not wide
            time.sleep(0.5)
    # -----------------------------------------

if __name__ == "__main__":
    try:
        app = TimerApp()
    finally:
        release_lock()