import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import subprocess
import threading
import os
import sys
from pathlib import Path
from datetime import datetime, timedelta
from dataclasses import dataclass
from abc import ABC, abstractmethod

# ============= АДАПТЕРЫ =============
@dataclass
class DatabaseConfig:
    host: str
    port: int
    user: str
    password: str
    database: str
    backup_dir: str = "./backup_scripts"

@dataclass
class BackupResult:
    success: bool
    backup_path: str = ""
    error_message: str = ""

@dataclass
class RestoreResult:
    success: bool
    error_message: str = ""

class BaseAdapter(ABC):
    @abstractmethod
    def backup(self, db_config: DatabaseConfig, target_path: Path) -> BackupResult:
        pass
    
    @abstractmethod
    def restore(self, backup_path: Path, db_config: DatabaseConfig) -> RestoreResult:
        pass

class DockerPostgresAdapter(BaseAdapter):
    CONTAINER_NAME = "postgres_backup"
    
    def backup(self, db_config: DatabaseConfig, target_path: Path) -> BackupResult:
        try:
            target_path.parent.mkdir(parents=True, exist_ok=True)
            cmd = ["docker", "exec", self.CONTAINER_NAME, 
                   "pg_dump", "-Fc", "-U", db_config.user, "-d", db_config.database]
            with open(target_path, 'wb') as f:
                result = subprocess.run(cmd, stdout=f, stderr=subprocess.PIPE)
            if result.returncode == 0:
                return BackupResult(success=True, backup_path=str(target_path))
            else:
                error = result.stderr.decode('utf-8', errors='replace')
                return BackupResult(success=False, error_message=error)
        except FileNotFoundError:
            return BackupResult(success=False, error_message="Docker не найден")
        except Exception as e:
            return BackupResult(success=False, error_message=str(e))
    
    def restore(self, backup_path: Path, db_config: DatabaseConfig) -> RestoreResult:
        try:
            cmd = ["docker", "exec", "-i", self.CONTAINER_NAME,
                   "pg_restore", "-U", db_config.user, "-d", db_config.database, "--clean"]
            with open(backup_path, 'rb') as f:
                result = subprocess.run(cmd, stdin=f, capture_output=True)
            if result.returncode == 0:
                return RestoreResult(success=True)
            else:
                error = result.stderr.decode('utf-8', errors='replace')
                return RestoreResult(success=False, error_message=error)
        except Exception as e:
            return RestoreResult(success=False, error_message=str(e))

# ============= УПРАВЛЕНИЕ БЭКАПАМИ =============
class RetentionManager:
    def __init__(self, backup_dir: str, max_backups: int = 3):
        self.backup_dir = Path(backup_dir)
        self.max_backups = max_backups
        self.backup_dir.mkdir(parents=True, exist_ok=True)
    
    def clean_old_backups(self):
        backups = list(self.backup_dir.glob("*.dump"))
        if len(backups) <= self.max_backups:
            return []
        backups.sort(key=lambda f: f.stat().st_mtime)
        to_delete = backups[:-(self.max_backups)]
        deleted = []
        for f in to_delete:
            f.unlink()
            deleted.append(f.name)
        return deleted
    
    def get_backups(self):
        backups = list(self.backup_dir.glob("*.dump"))
        backups.sort(key=lambda f: f.stat().st_mtime, reverse=True)
        result = []
        for f in backups:
            result.append({
                "name": f.name,
                "size": f.stat().st_size,
                "created": datetime.fromtimestamp(f.stat().st_mtime).strftime("%d.%m.%Y %H:%M:%S")
            })
        return result

# ============= ЛОГИ =============
def log_message(msg):
    timestamp = datetime.now().strftime("%H:%M:%S")
    print(f"[{timestamp}] {msg}")

# ============= ГЛАВНОЕ ОКНО =============
class BackupApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("PostgreSQL Backup System")
        self.root.geometry("950x850")
        self.root.minsize(850, 750)
        
        # Тема
        self.dark_theme = True
        
        self.themes = {
            "dark": {
                "bg": "#1e1e1e", "fg": "#ffffff", "frame_bg": "#2d2d2d",
                "entry_bg": "#3d3d3d", "button_bg": "#4CAF50", "button_fg": "white",
                "log_bg": "#1e1e1e", "log_fg": "#00ff00", "toggle_bg": "#555555",
                "radio_bg": "#2d2d2d", "radio_fg": "#ffffff", "radio_select": "#4CAF50"
            },
            "pink": {
                "bg": "#FFF0F5", "fg": "#5C3A5C", "frame_bg": "#FFE4E8",
                "entry_bg": "#FFFFFF", "button_bg": "#FF69B4", "button_fg": "white",
                "log_bg": "#FFFFFF", "log_fg": "#FF69B4", "toggle_bg": "#FF69B4",
                "radio_bg": "#FFE4E8", "radio_fg": "#5C3A5C", "radio_select": "#FF69B4"
            }
        }
        
        self.db_config = None
        self.is_running = False
        self.current_backup_dir = "./backup_scripts"
        self.timer_id = None
        self.next_backup_time = None
        
        self.setup_ui()
        self.apply_theme()
        self.root.mainloop()
    
    def apply_theme(self):
        theme = self.themes["dark"] if self.dark_theme else self.themes["pink"]
        
        self.root.configure(bg=theme["bg"])
        self.title_label.configure(bg=theme["bg"], fg=theme["fg"])
        self.top_panel.configure(bg=theme["bg"])
        
        self.theme_btn.configure(
            bg=theme["button_bg"], fg=theme["button_fg"],
            activebackground=theme["button_bg"], activeforeground=theme["button_fg"],
            relief=tk.FLAT, bd=0, highlightthickness=0
        )
        
        self.conn_frame.configure(bg=theme["frame_bg"], fg=theme["fg"])
        for widget in self.conn_frame.winfo_children():
            if isinstance(widget, tk.Label):
                widget.configure(bg=theme["frame_bg"], fg=theme["fg"])
            elif isinstance(widget, tk.Entry):
                widget.configure(bg=theme["entry_bg"], fg=theme["fg"], insertbackground=theme["fg"])
        
        self.conn_status.configure(bg=theme["frame_bg"], fg=theme["fg"])
        self.connect_btn.configure(bg=theme["button_bg"], fg=theme["button_fg"], relief=tk.FLAT, bd=0, highlightthickness=0)
        self.choose_folder_btn.configure(bg=theme["button_bg"], fg=theme["button_fg"], relief=tk.FLAT, bd=0, highlightthickness=0)
        self.backup_dir_label.configure(bg=theme["frame_bg"], fg=theme["fg"])
        
        if hasattr(self, 'control_frame') and self.control_frame.winfo_ismapped():
            self.control_frame.configure(bg=theme["frame_bg"], fg=theme["fg"])
            for widget in self.control_frame.winfo_children():
                if isinstance(widget, tk.Label):
                    widget.configure(bg=theme["frame_bg"], fg=theme["fg"])
                elif isinstance(widget, tk.Radiobutton):
                    widget.configure(
                        bg=theme["radio_bg"], fg=theme["radio_fg"],
                        selectcolor=theme["radio_bg"], activebackground=theme["radio_bg"],
                        highlightthickness=0
                    )
                elif isinstance(widget, tk.Frame):
                    widget.configure(bg=theme["frame_bg"])
                    for child in widget.winfo_children():
                        if isinstance(child, tk.Button):
                            child.configure(bg=theme["button_bg"], fg=theme["button_fg"], 
                                          relief=tk.FLAT, bd=0, highlightthickness=0)
        
        if hasattr(self, 'radio_buttons'):
            for rb in self.radio_buttons:
                rb.configure(bg=theme["radio_bg"], fg=theme["radio_fg"],
                           selectcolor=theme["radio_bg"], activebackground=theme["radio_bg"])
        
        # Обновляем цвет кнопки переключения системы
        self.toggle_btn.configure(bg=theme["toggle_bg"], fg=theme["button_fg"], 
                                 relief=tk.FLAT, bd=0, highlightthickness=0)
        
        # Обновляем цвет кнопок действий
        self.backup_btn.configure(bg=theme["button_bg"], fg=theme["button_fg"],
                                 relief=tk.FLAT, bd=0, highlightthickness=0)
        self.restore_btn.configure(bg=theme["button_bg"], fg=theme["button_fg"],
                                  relief=tk.FLAT, bd=0, highlightthickness=0)
        self.view_btn.configure(bg=theme["button_bg"], fg=theme["button_fg"],
                               relief=tk.FLAT, bd=0, highlightthickness=0)
        
        self.log_frame.configure(bg=theme["frame_bg"], fg=theme["fg"])
        self.log_text.configure(bg=theme["log_bg"], fg=theme["log_fg"])
    
    def toggle_theme(self):
        self.dark_theme = not self.dark_theme
        self.apply_theme()
    
    def setup_ui(self):
        self.top_panel = tk.Frame(self.root)
        self.top_panel.pack(fill=tk.X, pady=15, padx=20)
        
        self.title_label = tk.Label(self.top_panel, text="PostgreSQL Backup System", font=("Arial", 20, "bold"))
        self.title_label.pack(side=tk.LEFT)
        
        self.theme_btn = tk.Button(self.top_panel, text="Сменить тему", command=self.toggle_theme,
            font=("Arial", 9, "bold"), padx=10, pady=5, cursor="hand2",
            relief=tk.FLAT, bd=0, highlightthickness=0)
        self.theme_btn.pack(side=tk.RIGHT)
        
        # ===== ПАНЕЛЬ ПОДКЛЮЧЕНИЯ =====
        self.conn_frame = tk.LabelFrame(self.root, text="Подключение к PostgreSQL", font=("Arial", 11, "bold"))
        self.conn_frame.pack(fill=tk.X, padx=20, pady=10)
        self.conn_frame.columnconfigure(1, weight=1)
        
        tk.Label(self.conn_frame, text="Хост:").grid(row=0, column=0, padx=10, pady=5, sticky="w")
        self.host_entry = tk.Entry(self.conn_frame, width=25)
        self.host_entry.insert(0, "")
        self.host_entry.grid(row=0, column=1, padx=10, pady=5, sticky="ew")
        
        tk.Label(self.conn_frame, text="Порт:").grid(row=0, column=2, padx=10, pady=5, sticky="w")
        self.port_entry = tk.Entry(self.conn_frame, width=10)
        self.port_entry.insert(0, "")
        self.port_entry.grid(row=0, column=3, padx=10, pady=5)
        
        tk.Label(self.conn_frame, text="Пользователь:").grid(row=1, column=0, padx=10, pady=5, sticky="w")
        self.user_entry = tk.Entry(self.conn_frame, width=25)
        self.user_entry.insert(0, "")
        self.user_entry.grid(row=1, column=1, padx=10, pady=5, sticky="ew")
        
        tk.Label(self.conn_frame, text="Пароль:").grid(row=1, column=2, padx=10, pady=5, sticky="w")
        self.pass_entry = tk.Entry(self.conn_frame, width=15, show="*")
        self.pass_entry.insert(0, "")
        self.pass_entry.grid(row=1, column=3, padx=10, pady=5)
        
        tk.Label(self.conn_frame, text="База данных:").grid(row=2, column=0, padx=10, pady=5, sticky="w")
        self.db_entry = tk.Entry(self.conn_frame, width=25)
        self.db_entry.insert(0, "")
        self.db_entry.grid(row=2, column=1, padx=10, pady=5, sticky="ew")
        
        self.choose_folder_btn = tk.Button(self.conn_frame, text="📁 Выбрать папку", 
            command=self.choose_backup_folder, font=("Arial", 9, "bold"), padx=10, pady=4, cursor="hand2",
            relief=tk.FLAT, bd=0, highlightthickness=0)
        self.choose_folder_btn.grid(row=2, column=2, padx=5, pady=5)
        
        self.connect_btn = tk.Button(self.conn_frame, text="ПОДКЛЮЧИТЬСЯ", command=self.connect_db,
            font=("Arial", 10, "bold"), padx=15, pady=5, cursor="hand2", relief=tk.FLAT, bd=0, highlightthickness=0)
        self.connect_btn.grid(row=2, column=3, padx=10, pady=5)
        
        self.backup_dir_label = tk.Label(self.conn_frame, text="📁 Папка не выбрана (будет создана по умолчанию)", 
            font=("Arial", 8), wraplength=300)
        self.backup_dir_label.grid(row=3, column=0, columnspan=4, pady=5)
        
        self.conn_status = tk.Label(self.conn_frame, text="Не подключено")
        self.conn_status.grid(row=4, column=0, columnspan=4, pady=5)
        
        # ===== ПАНЕЛЬ УПРАВЛЕНИЯ (создаем скрытой, но с правильным фоном) =====
        self.control_frame = tk.LabelFrame(self.root, text="Управление бэкапами", font=("Arial", 11, "bold"))
        # Устанавливаем фон сразу при создании
        self.control_frame.configure(bg=self.themes["dark"]["frame_bg"], fg=self.themes["dark"]["fg"])
        
        self.toggle_btn = tk.Button(self.control_frame, text="ВКЛЮЧИТЬ СИСТЕМУ", 
            command=self.toggle_system, font=("Arial", 12, "bold"), padx=20, pady=10, cursor="hand2", 
            relief=tk.FLAT, bd=0, highlightthickness=0,
            bg=self.themes["dark"]["toggle_bg"], fg=self.themes["dark"]["button_fg"])
        self.toggle_btn.pack(pady=10)
        
        self.next_backup_label = tk.Label(self.control_frame, text="", font=("Arial", 9),
            bg=self.themes["dark"]["frame_bg"], fg=self.themes["dark"]["fg"])
        self.next_backup_label.pack(pady=5)
        
        lbl_interval = tk.Label(self.control_frame, text="Интервал бэкапов:", font=("Arial", 10, "bold"),
            bg=self.themes["dark"]["frame_bg"], fg=self.themes["dark"]["fg"])
        lbl_interval.pack(pady=5)
        
        self.rule_var = tk.StringVar(value="3600")
        
        rules_frame = tk.Frame(self.control_frame)
        rules_frame.configure(bg=self.themes["dark"]["frame_bg"])
        rules_frame.pack(pady=5)
        
        rules = [
            ("🕐 Каждый час", "3600"),
            ("📅 Каждый день", "86400"),
            ("📆 Каждую неделю", "604800"),
            ("🗓️ Каждый месяц", "2592000")
        ]
        
        self.radio_buttons = []
        for i, (text, val) in enumerate(rules):
            rb = tk.Radiobutton(rules_frame, text=text, variable=self.rule_var, value=val,
                font=("Arial", 10), cursor="hand2", bg=self.themes["dark"]["radio_bg"],
                fg=self.themes["dark"]["radio_fg"], selectcolor=self.themes["dark"]["radio_bg"],
                activebackground=self.themes["dark"]["radio_bg"], highlightthickness=0, padx=5, pady=2)
            rb.grid(row=i//2, column=i%2, padx=20, pady=5, sticky="w")
            self.radio_buttons.append(rb)
        
        # ===== КНОПКИ ДЕЙСТВИЙ =====
        btn_frame = tk.Frame(self.control_frame)
        btn_frame.configure(bg=self.themes["dark"]["frame_bg"])
        btn_frame.pack(pady=15)
        
        self.backup_btn = tk.Button(btn_frame, text="💾 СОЗДАТЬ БЭКАП", command=self.create_backup,
            font=("Arial", 10, "bold"), cursor="hand2", 
            relief=tk.FLAT, bd=0, highlightthickness=0,
            padx=8, pady=15, bg=self.themes["dark"]["button_bg"], fg=self.themes["dark"]["button_fg"])
        self.backup_btn.pack(side=tk.LEFT, padx=8)
        
        self.restore_btn = tk.Button(btn_frame, text="🔄 ВОССТАНОВИТЬ", command=self.restore_backup,
            font=("Arial", 10, "bold"), cursor="hand2", 
            relief=tk.FLAT, bd=0, highlightthickness=0,
            padx=8, pady=15, bg=self.themes["dark"]["button_bg"], fg=self.themes["dark"]["button_fg"])
        self.restore_btn.pack(side=tk.LEFT, padx=8)
        
        self.view_btn = tk.Button(btn_frame, text="📁 ПОКАЗАТЬ БЭКАПЫ", command=self.show_backups,
            font=("Arial", 10, "bold"), cursor="hand2", 
            relief=tk.FLAT, bd=0, highlightthickness=0,
            padx=8, pady=15, bg=self.themes["dark"]["button_bg"], fg=self.themes["dark"]["button_fg"])
        self.view_btn.pack(side=tk.LEFT, padx=8)
        
        # ===== ЛОГ =====
        self.log_frame = tk.LabelFrame(self.root, text="Лог событий", font=("Arial", 11, "bold"))
        self.log_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
        
        self.log_text = tk.Text(self.log_frame, height=12, font=("Consolas", 9), wrap=tk.WORD)
        self.log_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
    
    def add_log(self, msg):
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert(tk.END, f"[{timestamp}] {msg}\n")
        self.log_text.see(tk.END)
        log_message(msg)
    
    def choose_backup_folder(self):
        folder = filedialog.askdirectory(title="Выберите папку для бэкапов")
        if folder:
            self.current_backup_dir = folder
            self.backup_dir_label.config(text=f"📁 {folder}")
            self.add_log(f"📁 Папка для бэкапов: {folder}")
    
    def connect_db(self):
        database_name = self.db_entry.get().strip()
        if not database_name:
            messagebox.showwarning("Ошибка", "Введите название базы данных")
            return
        
        if self.current_backup_dir == "./backup_scripts" or not self.current_backup_dir:
            backup_dir = f"./backup_scripts/{database_name}"
        else:
            backup_dir = f"{self.current_backup_dir}/{database_name}"
        
        self.db_config = DatabaseConfig(
            host=self.host_entry.get(),
            port=int(self.port_entry.get()),
            user=self.user_entry.get(),
            password=self.pass_entry.get(),
            database=database_name,
            backup_dir=backup_dir
        )
        
        self.connect_btn.config(state="disabled", text="⏳ ПРОВЕРКА...")
        self.conn_status.config(text="Проверка...", fg="orange")
        self.add_log(f"Подключение к {self.db_config.host}:{self.db_config.port}/{self.db_config.database}")
        
        def test():
            try:
                cmd = ["docker", "exec", "postgres_backup", "psql", "-U", self.db_config.user,
                       "-d", self.db_config.database, "-c", "SELECT 1"]
                result = subprocess.run(cmd, capture_output=True)
                if result.returncode == 0:
                    self.root.after(0, self.connection_success)
                else:
                    self.root.after(0, lambda: self.connection_failed("Контейнер postgres_backup не запущен"))
            except Exception as e:
                self.root.after(0, lambda: self.connection_failed(str(e)))
        
        threading.Thread(target=test, daemon=True).start()
    
    def connection_success(self):
        self.conn_status.config(text="✅ ПОДКЛЮЧЕНО!", fg="green")
        self.connect_btn.config(state="normal", text="ПОДКЛЮЧИТЬСЯ")
        self.add_log("✅ Подключение успешно!")
        self.control_frame.pack(fill=tk.X, padx=20, pady=10)
        self.apply_theme()
    
    def connection_failed(self, error):
        self.conn_status.config(text="❌ ОШИБКА", fg="red")
        self.connect_btn.config(state="normal", text="ПОДКЛЮЧИТЬСЯ")
        self.add_log(f"❌ Ошибка: {error}")
        messagebox.showerror("Ошибка", f"Не удалось подключиться:\n{error}")
    
    def schedule_next_backup(self):
        interval = int(self.rule_var.get())
        self.next_backup_time = datetime.now() + timedelta(seconds=interval)
        self.update_next_backup_label()
        if self.timer_id:
            self.root.after_cancel(self.timer_id)
        self.timer_id = self.root.after(interval * 1000, self.run_scheduled_backup)
    
    def update_next_backup_label(self):
        if self.next_backup_time and self.is_running:
            remaining = self.next_backup_time - datetime.now()
            if remaining.total_seconds() > 0:
                hours = int(remaining.total_seconds() // 3600)
                minutes = int((remaining.total_seconds() % 3600) // 60)
                seconds = int(remaining.total_seconds() % 60)
                self.next_backup_label.config(text=f"⏰ Следующий бэкап через: {hours:02d}:{minutes:02d}:{seconds:02d}")
            else:
                self.next_backup_label.config(text="⏰ Следующий бэкап: скоро")
            self.root.after(1000, self.update_next_backup_label)
    
    def run_scheduled_backup(self):
        if self.is_running and self.db_config:
            self.add_log("🔄 Плановый бэкап...")
            self.do_backup()
            self.schedule_next_backup()
    
    def toggle_system(self):
        if not self.db_config:
            messagebox.showwarning("Ошибка", "Сначала подключитесь к БД")
            return
        
        if self.is_running:
            self.is_running = False
            if self.timer_id:
                self.root.after_cancel(self.timer_id)
                self.timer_id = None
            self.toggle_btn.config(text="▶️ ВКЛЮЧИТЬ СИСТЕМУ")
            self.next_backup_label.config(text="")
            self.add_log("⏹️ Система автоматических бэкапов остановлена")
        else:
            self.is_running = True
            interval = int(self.rule_var.get())
            interval_text = self.get_interval_text(interval)
            self.toggle_btn.config(text="⏸️ ВЫКЛЮЧИТЬ СИСТЕМУ")
            self.add_log(f"🚀 Система автоматических бэкапов запущена (интервал: {interval_text})")
            self.add_log("🔄 Создание первого бэкапа...")
            self.do_backup()
            self.schedule_next_backup()
        
        self.apply_theme()
    
    def get_interval_text(self, seconds):
        if seconds == 3600:
            return "каждый час"
        elif seconds == 86400:
            return "каждый день"
        elif seconds == 604800:
            return "каждую неделю"
        elif seconds == 2592000:
            return "каждый месяц"
        else:
            return f"{seconds} секунд"
    
    def do_backup(self):
        if not self.db_config:
            return
        
        self.backup_btn.config(state="disabled", text="⏳ ...")
        
        def backup_work():
            adapter = DockerPostgresAdapter()
            backup_dir = Path(self.db_config.backup_dir)
            backup_dir.mkdir(parents=True, exist_ok=True)
            retention = RetentionManager(str(backup_dir), max_backups=3)
            timestamp = datetime.now().strftime("%d.%m.%Y-%H.%M.%S")
            backup_file = backup_dir / f"{self.db_config.database}_{timestamp}.dump"
            result = adapter.backup(self.db_config, backup_file)
            
            def update_ui():
                if result.success:
                    size = backup_file.stat().st_size
                    self.add_log(f"✅ Бэкап создан: {backup_file.name} ({size/1024:.2f} KB)")
                    deleted = retention.clean_old_backups()
                    if deleted:
                        self.add_log(f"🗑️ Удалены старые бэкапы: {', '.join(deleted)}")
                else:
                    self.add_log(f"❌ Ошибка бэкапа: {result.error_message}")
                self.backup_btn.config(state="normal", text="💾 СОЗДАТЬ БЭКАП")
            
            self.root.after(0, update_ui)
        
        threading.Thread(target=backup_work, daemon=True).start()
    
    def create_backup(self):
        if not self.db_config:
            messagebox.showwarning("Ошибка", "Сначала подключитесь к БД")
            return
        self.add_log("🔄 Ручное создание бэкапа...")
        self.do_backup()
    
    def restore_backup(self):
        if not self.db_config:
            messagebox.showwarning("Ошибка", "Сначала подключитесь к БД")
            return
        
        backup_dir = Path(self.db_config.backup_dir)
        backup_dir.mkdir(parents=True, exist_ok=True)
        
        file = filedialog.askopenfilename(
            title="Выберите файл бэкапа",
            filetypes=[("Dump files", "*.dump")],
            initialdir=str(backup_dir)
        )
        if not file:
            return
        
        if not messagebox.askyesno("Подтверждение", f"Восстановить из {Path(file).name}?\n⚠️ Это перезапишет БД!"):
            return
        
        self.add_log(f"🔄 Восстановление из {Path(file).name}...")
        self.restore_btn.config(state="disabled", text="⏳ ...")
        
        def do_restore():
            adapter = DockerPostgresAdapter()
            result = adapter.restore(Path(file), self.db_config)
            
            def update_ui():
                if result.success:
                    self.add_log("✅ Восстановление успешно!")
                    messagebox.showinfo("Успех", "База данных восстановлена!")
                else:
                    self.add_log(f"❌ Ошибка: {result.error_message}")
                self.restore_btn.config(state="normal", text="🔄 ВОССТАНОВИТЬ")
            
            self.root.after(0, update_ui)
        
        threading.Thread(target=do_restore, daemon=True).start()
    
    def show_backups(self):
        if not self.db_config:
            messagebox.showwarning("Ошибка", "Сначала подключитесь к БД")
            return
        
        backup_dir = Path(self.db_config.backup_dir)
        if not backup_dir.exists():
            messagebox.showinfo("Бэкапы", "Папка бэкапов ещё не создана")
            return
        
        backups = list(backup_dir.glob("*.dump"))
        if not backups:
            messagebox.showinfo("Бэкапы", "Нет сохранённых бэкапов")
            return
        
        win = tk.Toplevel(self.root)
        win.title(f"📁 Бэкапы - {self.db_config.database}")
        win.geometry("700x450")
        win.minsize(500, 350)
        
        theme = self.themes["dark"] if self.dark_theme else self.themes["pink"]
        win.configure(bg=theme["bg"])
        
        path_label = tk.Label(win, text=f"Папка: {backup_dir}", bg=theme["bg"], fg=theme["fg"], font=("Arial", 9))
        path_label.pack(pady=5)
        
        listbox = tk.Listbox(win, bg=theme["frame_bg"], fg=theme["log_fg"], 
            font=("Consolas", 10), selectbackground=theme["button_bg"])
        listbox.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        for b in sorted(backups, key=lambda x: x.stat().st_mtime, reverse=True):
            size = b.stat().st_size
            time_str = datetime.fromtimestamp(b.stat().st_mtime).strftime("%d.%m.%Y %H:%M:%S")
            listbox.insert(tk.END, f"{b.name}  |  {time_str}  |  {size/1024:.2f} KB")
        
        close_btn = tk.Button(win, text="Закрыть", command=win.destroy,
            bg=theme["button_bg"], fg=theme["button_fg"], font=("Arial", 10, "bold"), padx=20, pady=5,
            relief=tk.FLAT, bd=0, highlightthickness=0, cursor="hand2")
        close_btn.pack(pady=10)


if __name__ == "__main__":
    app = BackupApp()