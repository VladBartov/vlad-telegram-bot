import os
import sys
import subprocess
import threading
import queue
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox

APP_NAME = "VLAD CONTROL"
ENV_KEYS = [
    ("TG_API_ID", "Telegram API ID", False),
    ("TG_API_HASH", "Telegram API Hash", True),
    ("GEMINI_API_KEY", "Gemini API Key", True),
    ("PROXY_HOST", "Прокси — адрес", False),
    ("PROXY_PORT", "Прокси — порт", False),
]
DEFAULTS = {
    "PROXY_HOST": "127.0.0.1",
    "PROXY_PORT": "10808",
    "MODEL": "gemini-2.5-flash",
    "ANALYZER_MODEL": "gemini-2.5-flash",
}

def app_dir():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent

ROOT = app_dir()
ENV_FILE = ROOT / ".env"
BOT_EXE = ROOT / "VladBot.exe"
MAIN_PY_CANDIDATES = (ROOT / "main_reworked 4.3.py", ROOT / "main.py")

def read_env():
    values = dict(DEFAULTS)
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip('"').strip("'")
    return values

def write_env(values):
    current = read_env()
    current.update(values)
    lines = []
    for key in sorted(current):
        value = str(current[key]).replace("\r", "").replace("\n", "")
        lines.append(f'{key}="{value}"')
    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")

class ControlApp:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_NAME)
        self.root.geometry("760x700")
        self.root.minsize(680, 620)
        self.root.configure(bg="#111827")
        self.proc = None
        self.log_queue = queue.Queue()
        self.vars = {}
        self.secret_visible = {}
        self._style()
        self._build()
        self.load_values()
        self.root.after(150, self._drain_logs)
        self.root.after(700, self._refresh_status)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def _style(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame", background="#111827")
        style.configure("Panel.TFrame", background="#1f2937")
        style.configure("TLabel", background="#111827", foreground="#e5e7eb", font=("Segoe UI", 10))
        style.configure("Title.TLabel", font=("Segoe UI", 19, "bold"), foreground="#f9fafb")
        style.configure("Muted.TLabel", foreground="#9ca3af")
        style.configure("TButton", font=("Segoe UI", 10, "bold"), padding=9)
        style.configure("TEntry", padding=8)
        style.configure("Status.TLabel", font=("Segoe UI", 10, "bold"))

    def _build(self):
        outer = ttk.Frame(self.root, padding=18)
        outer.pack(fill="both", expand=True)
        header = ttk.Frame(outer)
        header.pack(fill="x", pady=(0, 14))
        ttk.Label(header, text="VLAD CONTROL", style="Title.TLabel").pack(side="left")
        self.status = ttk.Label(header, text="● Остановлен", style="Status.TLabel", foreground="#f87171")
        self.status.pack(side="right", pady=6)
        control = ttk.Frame(outer, style="Panel.TFrame", padding=14)
        control.pack(fill="x", pady=(0, 12))
        self.start_btn = ttk.Button(control, text="▶  ЗАПУСТИТЬ", command=self.start_bot)
        self.start_btn.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.stop_btn = ttk.Button(control, text="■  ОСТАНОВИТЬ", command=self.stop_bot, state="disabled")
        self.stop_btn.pack(side="left", fill="x", expand=True, padx=(6, 0))
        settings = ttk.Frame(outer, style="Panel.TFrame", padding=14)
        settings.pack(fill="x", pady=(0, 12))
        ttk.Label(settings, text="ПОДКЛЮЧЕНИЯ И КЛЮЧИ", background="#1f2937",
                  foreground="#f9fafb", font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 10))
        for key, label, secret in ENV_KEYS:
            row = ttk.Frame(settings, style="Panel.TFrame")
            row.pack(fill="x", pady=4)
            ttk.Label(row, text=label, width=22, background="#1f2937").pack(side="left")
            var = tk.StringVar()
            self.vars[key] = var
            entry = ttk.Entry(row, textvariable=var, show="•" if secret else "")
            entry.pack(side="left", fill="x", expand=True, padx=8)
            if secret:
                btn = ttk.Button(row, text="Показать", width=10,
                                 command=lambda k=key, e=entry: self.toggle_secret(k, e))
                btn.pack(side="right")
        actions = ttk.Frame(settings, style="Panel.TFrame")
        actions.pack(fill="x", pady=(10, 0))
        ttk.Button(actions, text="💾  Сохранить настройки", command=self.save_values).pack(side="left")
        ttk.Label(actions, text="Изменения применяются при следующем запуске",
                  background="#1f2937", foreground="#9ca3af").pack(side="right")
        log_frame = ttk.Frame(outer)
        log_frame.pack(fill="both", expand=True)
        ttk.Label(log_frame, text="ЖУРНАЛ РАБОТЫ", font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(2, 8))
        self.log_text = tk.Text(log_frame, bg="#030712", fg="#d1d5db",
                                insertbackground="white", relief="flat",
                                font=("Consolas", 9), wrap="word", height=14)
        self.log_text.pack(fill="both", expand=True)
        self.log_text.insert("end", "Готово. Заполни ключи и нажми «Сохранить настройки».\n")
        self.log_text.configure(state="disabled")
        ttk.Label(outer, text=f"Папка приложения: {ROOT}", style="Muted.TLabel").pack(anchor="w", pady=(8, 0))

    def toggle_secret(self, key, entry):
        visible = self.secret_visible.get(key, False)
        self.secret_visible[key] = not visible
        entry.configure(show="" if not visible else "•")
        for child in entry.master.winfo_children():
            if isinstance(child, ttk.Button):
                child.configure(text="Скрыть" if not visible else "Показать")

    def load_values(self):
        values = read_env()
        for key, var in self.vars.items():
            var.set(values.get(key, ""))

    def save_values(self):
        values = {key: var.get().strip() for key, var in self.vars.items()}
        if values["TG_API_ID"] and not values["TG_API_ID"].isdigit():
            messagebox.showerror("Ошибка", "Telegram API ID должен быть числом.")
            return
        if values["PROXY_PORT"] and not values["PROXY_PORT"].isdigit():
            messagebox.showerror("Ошибка", "Порт прокси должен быть числом.")
            return
        if not values["TG_API_ID"] or not values["TG_API_HASH"] or not values["GEMINI_API_KEY"]:
            if not messagebox.askyesno("Не все ключи заполнены",
                                       "Некоторые ключи пустые. Всё равно сохранить?"):
                return
        write_env(values)
        self.log("Настройки сохранены в .env. Ключи не выводятся в журнал.")
        messagebox.showinfo("Сохранено", "Настройки сохранены. Для применения перезапусти бота.")

    def log(self, message):
        self.log_queue.put(message)

    def _append_log(self, message):
        self.log_text.configure(state="normal")
        self.log_text.insert("end", message.rstrip() + "\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def start_bot(self):
        if self.proc and self.proc.poll() is None:
            return
        if not ENV_FILE.exists():
            self.save_values()
        if BOT_EXE.exists():
            command = [str(BOT_EXE)]
        else:
            source_file = next((p for p in MAIN_PY_CANDIDATES if p.exists()), None)
            if source_file is None:
                messagebox.showerror("Не найден бот",
                                     "Положи main_reworked 4.3.py или main.py рядом с приложением.")
                return
            command = [sys.executable, str(source_file)]
        try:
            child_env = os.environ.copy()
            child_env["PYTHONIOENCODING"] = "utf-8"
            child_env["PYTHONUTF8"] = "1"
            self.proc = subprocess.Popen(
                command, cwd=str(ROOT), env=child_env,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL, text=False, bufsize=0,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
            )
            threading.Thread(target=self._read_output, args=(self.proc,), daemon=True).start()
            self.log("Запуск процесса Влада...")
        except Exception as exc:
            messagebox.showerror("Ошибка запуска", str(exc))

    def _read_output(self, proc):
        try:
            for raw_line in iter(proc.stdout.readline, b""):
                try:
                    line = raw_line.decode("utf-8-sig")
                except UnicodeDecodeError:
                    try:
                        line = raw_line.decode("cp1251")
                    except UnicodeDecodeError:
                        line = raw_line.decode("utf-8", errors="replace")
                self.log_queue.put(line.rstrip("\r\n"))
        except Exception as exc:
            self.log_queue.put(f"Ошибка чтения журнала: {exc}")

    def stop_bot(self):
        if not self.proc or self.proc.poll() is not None:
            return
        self.log("Останавливаю Влада...")
        self.proc.terminate()
        try:
            self.proc.wait(timeout=12)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait(timeout=5)
        self.log("Процесс остановлен.")

    def _refresh_status(self):
        running = bool(self.proc and self.proc.poll() is None)
        self.status.configure(
            text="● Работает" if running else "● Остановлен",
            foreground="#4ade80" if running else "#f87171"
        )
        self.start_btn.configure(state="disabled" if running else "normal")
        self.stop_btn.configure(state="normal" if running else "disabled")
        self.root.after(700, self._refresh_status)

    def _drain_logs(self):
        try:
            while True:
                self._append_log(self.log_queue.get_nowait())
        except queue.Empty:
            pass
        self.root.after(150, self._drain_logs)

    def close(self):
        if self.proc and self.proc.poll() is None:
            if messagebox.askyesno("Влад работает", "Остановить бота перед закрытием приложения?"):
                self.stop_bot()
            else:
                messagebox.showwarning("Приложение закрывается",
                                       "Бот продолжит работать в фоне.")
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = ControlApp(root)
    root.mainloop()
