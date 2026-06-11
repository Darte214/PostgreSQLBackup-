import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import threading
import subprocess
import os
from pathlib import Path
from datetime import datetime

# Импорты нашей системы
from docker_adapter import DockerPostgresAdapter, DatabaseConfig
from retention import RetentionManager
from logger_notify import log_message

class BackupGUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("🔄 PostgreSQL Backup System")
        self.root.geometry("950x750")
        self.root.minsize(850, 650)
        
        # Тема: True = тёмная, False = розово-белая
        self.dark_theme = True
        
        # Цветовые схемы
        self.themes = {
            "dark": {
                "bg": "#1e1e1e",
                "fg": "#ffffff",
                "frame_bg": "#2d2d2d",
                "entry_bg": "#3d3d3d",
                "button_bg": "#4CAF50",
                "button_fg": "white",
                "accent": "#4CAF50",
                "log_bg": "#1e1e1e",
                "log_fg": "#00ff00",
                "toggle_bg": "#555555",
                "toggle_active_bg": "#f44336"
            },
            "pink": {
                "bg": "#FFF0F5",
                "fg": "#5C3A5C",
                "frame_bg": "#FFE4E8",
                "entry_bg": "#FFFFFF",
                "button_bg": "#FF69B4",
                "button_fg": "white",
                "accent": "#FF1493",
                "log_bg": "#FFFFFF",
                "log_fg": "#FF69B4",
                "toggle_bg": "#FF69B4",
                "toggle_active_bg": "#FF1493"
            }
        }
        
        # Переменные
        self.db_config = None
        self.backup_process = None
        self.is_running = False
        
        # Создаём интерфейс
        self.create_ui()
        
        # Применяем тему
        self.apply_theme()
        
        # Проверяем Docker
        self.check_docker()
        
        self.root.mainloop()
    
    def apply_theme(self):
        """Применяет текущую тему ко всем виджетам"""
        theme = self.themes["dark"] if self.dark_theme else self.themes["pink"]
        
        # Корневое окно
        self.root.configure(bg=theme["bg"])
        
        # Canvas и scrollable_frame
        self.canvas.configure(bg=theme["bg"], highlightthickness=0)
        self.scrollable_frame.configure(bg=theme["bg"])
        
        # Верхняя панель
        self.top_panel.configure(bg=theme["bg"])
        
        # Заголовок
        self.title_label.configure(bg=theme["bg"], fg=theme["fg"])
        
        # Кнопка темы - полностью без рамок и фона
        self.theme_btn.configure(
            bg=theme["button_bg"], 
            fg=theme["button_fg"],
            activebackground=theme["button_bg"],
            activeforeground=theme["button_fg"],
            relief=tk.FLAT,
            bd=0,
            highlightthickness=0,
            highlightcolor=theme["bg"],
            highlightbackground=theme["bg"]
        )
        
        # Панель подключения
        self.conn_frame.configure(bg=theme["frame_bg"], fg=theme["fg"])
        for widget in self.conn_frame.winfo_children():
            if isinstance(widget, tk.Label):
                widget.configure(bg=theme["frame_bg"], fg=theme["fg"])
            elif isinstance(widget, tk.Entry):
                widget.configure(bg=theme["entry_bg"], fg=theme["fg"], insertbackground=theme["fg"])
        
        # Статус подключения
        self.conn_status.configure(bg=theme["frame_bg"], fg=theme["fg"])
        
        # Кнопка подключения
        self.connect_btn.configure(
            bg=theme["button_bg"], 
            fg=theme["button_fg"],
            activebackground=theme["button_bg"],
            relief=tk.FLAT,
            bd=0,
            highlightthickness=0
        )
        
        # Панель управления (если видна)
        if hasattr(self, 'control_frame') and self.control_frame.winfo_ismapped():
            self.control_frame.configure(bg=theme["frame_bg"], fg=theme["fg"])
            for widget in self.control_frame.winfo_children():
                if isinstance(widget, tk.Label):
                    widget.configure(bg=theme["frame_bg"], fg=theme["fg"])
                elif isinstance(widget, tk.Frame):
                    widget.configure(bg=theme["frame_bg"])
                    for child in widget.winfo_children():
                        if isinstance(child, tk.Radiobutton):
                            child.configure(
                                bg=theme["frame_bg"], 
                                fg=theme["fg"], 
                                selectcolor=theme["frame_bg"], 
                                activebackground=theme["frame_bg"]
                            )
                        elif isinstance(child, tk.Button):
                            child.configure(
                                bg=theme["button_bg"], 
                                fg=theme["button_fg"],
                                activebackground=theme["button_bg"],
                                relief=tk.FLAT,
                                bd=0,
                                highlightthickness=0
                            )
        
        # Тумблер
        toggle_bg = theme["toggle_bg"] if not self.is_running else theme["toggle_active_bg"]
        self.toggle_btn.configure(
            bg=toggle_bg,
            fg=theme["button_fg"],
            activebackground=toggle_bg,
            relief=tk.FLAT,
            bd=0,
            highlightthickness=0
        )
        
        # Лог
        self.log_frame.configure(bg=theme["frame_bg"], fg=theme["fg"])
        self.log_text.configure(bg=theme["log_bg"], fg=theme["log_fg"])
    
    def toggle_theme(self):
        """Переключает тему между тёмной и розово-белой"""
        self.dark_theme = not self.dark_theme
        self.apply_theme()
    
    def create_ui(self):
        """Создаёт весь интерфейс"""
        
        # === ОСНОВНОЙ КОНТЕЙНЕР С ПРОКРУТКОЙ ===
        main_frame = tk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Создаём Canvas и Scrollbar
        self.canvas = tk.Canvas(main_frame, highlightthickness=0)
        self.scrollbar = tk.Scrollbar(main_frame, orient="vertical", command=self.canvas.yview)
        
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        
        # Размещаем Canvas и Scrollbar
        self.scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # Внутренний фрейм
        self.scrollable_frame = tk.Frame(self.canvas)
        self.canvas_window = self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        
        # Привязываем события
        self.scrollable_frame.bind("<Configure>", self._on_frame_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.bind("<MouseWheel>", self._on_mousewheel)
        
        # === СОЗДАЁМ ВСЕ ВИДЖЕТЫ ===
        self.create_widgets()
    
    def _on_frame_configure(self, event):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
    
    def _on_canvas_configure(self, event):
        self.canvas.itemconfig(self.canvas_window, width=event.width)
    
    def _on_mousewheel(self, event):
        self.canvas.yview_scroll(int(-1*(event.delta/120)), "units")
    
    def create_widgets(self):
        frame = self.scrollable_frame
        
        # Верхняя панель с заголовком и кнопкой темы (без фоновой рамки)
        self.top_panel = tk.Frame(frame)
        self.top_panel.pack(fill=tk.X, pady=15, padx=20)
        
        self.title_label = tk.Label(self.top_panel, text="🔄 PostgreSQL Backup System", 
                                    font=("Arial", 20, "bold"))
        self.title_label.pack(side=tk.LEFT)
        
        # Кнопка переключения темы - ПОЛНОСТЬЮ БЕЗ РАМОК
        self.theme_btn = tk.Button(
            self.top_panel, 
            text="Сменить тему", 
            command=self.toggle_theme,
            font=("Arial", 9, "bold"), 
            padx=10, 
            pady=5, 
            cursor="hand2",
            relief=tk.FLAT,
            bd=0,
            highlightthickness=0
        )
        self.theme_btn.pack(side=tk.RIGHT)
        
        # ========== ПАНЕЛЬ ПОДКЛЮЧЕНИЯ ==========
        self.conn_frame = tk.LabelFrame(frame, text="Подключение к PostgreSQL", font=("Arial", 11, "bold"))
        self.conn_frame.pack(fill=tk.X, padx=20, pady=10)
        
        # Настройка grid для адаптивности
        self.conn_frame.columnconfigure(1, weight=1)
        self.conn_frame.columnconfigure(3, weight=1)
        
        # Строка 0
        tk.Label(self.conn_frame, text="Хост:").grid(row=0, column=0, padx=10, pady=8, sticky="w")
        self.host_entry = tk.Entry(self.conn_frame)
        self.host_entry.insert(0, "localhost")
        self.host_entry.grid(row=0, column=1, padx=10, pady=8, sticky="ew")
        
        tk.Label(self.conn_frame, text="Порт:").grid(row=0, column=2, padx=10, pady=8, sticky="w")
        self.port_entry = tk.Entry(self.conn_frame, width=10)
        self.port_entry.insert(0, "5432")
        self.port_entry.grid(row=0, column=3, padx=10, pady=8, sticky="w")
        
        # Строка 1
        tk.Label(self.conn_frame, text="Пользователь:").grid(row=1, column=0, padx=10, pady=8, sticky="w")
        self.user_entry = tk.Entry(self.conn_frame)
        self.user_entry.insert(0, "postgres")
        self.user_entry.grid(row=1, column=1, padx=10, pady=8, sticky="ew")
        
        tk.Label(self.conn_frame, text="Пароль:").grid(row=1, column=2, padx=10, pady=8, sticky="w")
        self.pass_entry = tk.Entry(self.conn_frame, width=15, show="*")
        self.pass_entry.insert(0, "12345")
        self.pass_entry.grid(row=1, column=3, padx=10, pady=8, sticky="w")
        
        # Строка 2
        tk.Label(self.conn_frame, text="База данных:").grid(row=2, column=0, padx=10, pady=8, sticky="w")
        self.db_entry = tk.Entry(self.conn_frame)
        self.db_entry.insert(0, "postgres")
        self.db_entry.grid(row=2, column=1, padx=10, pady=8, sticky="ew")
        
        self.connect_btn = tk.Button(
            self.conn_frame, 
            text="🔌 ПОДКЛЮЧИТЬСЯ", 
            command=self.connect_db,
            font=("Arial", 10, "bold"), 
            padx=15, 
            pady=5, 
            cursor="hand2",
            relief=tk.FLAT,
            bd=0
        )
        self.connect_btn.grid(row=2, column=3, padx=10, pady=8)
        
        # Строка 3 - статус
        self.conn_status = tk.Label(self.conn_frame, text="⚪ Не подключено")
        self.conn_status.grid(row=3, column=0, columnspan=4, pady=5)
        
        # ========== ПАНЕЛЬ УПРАВЛЕНИЯ (скрыта до подключения) ==========
        self.control_frame = tk.LabelFrame(frame, text="Управление бэкапами", font=("Arial", 11, "bold"))
        
        # Тумблер
        self.toggle_btn = tk.Button(
            self.control_frame, 
            text="▶️ ВКЛЮЧИТЬ СИСТЕМУ", 
            command=self.toggle_system,
            font=("Arial", 12, "bold"), 
            padx=30, 
            pady=10, 
            cursor="hand2",
            relief=tk.FLAT,
            bd=0
        )
        self.toggle_btn.pack(pady=15)
        
        # Правила
        tk.Label(self.control_frame, text="Выберите интервал бэкапов:", 
                font=("Arial", 10, "bold")).pack(pady=5)
        
        tk.Label(self.control_frame, text="(первый бэкап сразу, затем через выбранный интервал)", 
                font=("Arial", 8)).pack()
        
        self.rule_var = tk.StringVar(value="3600")
        
        # Фрейм для радиокнопок (2 колонки)
        rules_frame = tk.Frame(self.control_frame)
        rules_frame.pack(pady=10, padx=20, fill=tk.X)
        
        rules = [
            ("🕐 Каждый час", "3600"),
            ("📅 Каждый день", "86400"),
            ("📆 Каждую неделю", "604800"),
            ("🗓️ Каждый месяц", "2592000")
        ]
        
        for i, (text, val) in enumerate(rules):
            rb = tk.Radiobutton(rules_frame, text=text, variable=self.rule_var, value=val,
                                font=("Arial", 10))
            rb.grid(row=i//2, column=i%2, padx=20, pady=5, sticky="w")
        
        # Разделитель
        separator = ttk.Separator(self.control_frame, orient='horizontal')
        separator.pack(fill=tk.X, padx=20, pady=15)
        
        # КНОПКИ ДЕЙСТВИЙ
        tk.Label(self.control_frame, text="Ручные операции:", 
                font=("Arial", 10, "bold")).pack(pady=5)
        
        btn_frame = tk.Frame(self.control_frame)
        btn_frame.pack(pady=10, padx=20, fill=tk.X)
        
        btn_frame.columnconfigure(0, weight=1)
        btn_frame.columnconfigure(1, weight=1)
        btn_frame.columnconfigure(2, weight=1)
        
        self.backup_btn = tk.Button(
            btn_frame, 
            text="💾 СОЗДАТЬ БЭКАП", 
            command=self.create_backup,
            font=("Arial", 10, "bold"), 
            padx=15, 
            pady=8, 
            cursor="hand2",
            relief=tk.FLAT,
            bd=0
        )
        self.backup_btn.grid(row=0, column=0, padx=5, sticky="ew")
        
        self.restore_btn = tk.Button(
            btn_frame, 
            text="🔄 ВОССТАНОВИТЬ", 
            command=self.restore_backup,
            font=("Arial", 10, "bold"), 
            padx=15, 
            pady=8, 
            cursor="hand2",
            relief=tk.FLAT,
            bd=0
        )
        self.restore_btn.grid(row=0, column=1, padx=5, sticky="ew")
        
        self.view_btn = tk.Button(
            btn_frame, 
            text="📁 ПОКАЗАТЬ БЭКАПЫ", 
            command=self.show_backups,
            font=("Arial", 10, "bold"), 
            padx=15, 
            pady=8, 
            cursor="hand2",
            relief=tk.FLAT,
            bd=0
        )
        self.view_btn.grid(row=0, column=2, padx=5, sticky="ew")
        
        # ========== ЛОГИ ==========
        self.log_frame = tk.LabelFrame(frame, text="📝 Лог событий", font=("Arial", 11, "bold"))
        self.log_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
        
        log_container = tk.Frame(self.log_frame)
        log_container.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        self.log_text = tk.Text(log_container, height=12, font=("Consolas", 9), wrap=tk.WORD)
        
        log_scrollbar = tk.Scrollbar(log_container, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=log_scrollbar.set)
        
        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        log_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Панель управления пока скрыта
        self.control_frame.pack_forget()
    
    def check_docker(self):
        try:
            result = subprocess.run(["docker", "ps"], capture_output=True)
            if result.returncode == 0:
                self.add_log("✅ Docker доступен")
                return True
            else:
                self.add_log("⚠️ Docker не отвечает")
                return False
        except FileNotFoundError:
            self.add_log("❌ Docker не установлен!")
            return False
    
    def connect_db(self):
        self.connect_btn.config(state="disabled", text="⏳ ПРОВЕРКА...")
        self.conn_status.config(text="🔄 Проверка подключения...", fg="orange")
        self.add_log("🔍 Проверка подключения к PostgreSQL...")
        
        def test():
            try:
                cmd = ["docker", "exec", "postgres_backup", "psql", "-U", self.user_entry.get(), 
                       "-d", self.db_entry.get(), "-c", "SELECT 1"]
                result = subprocess.run(cmd, capture_output=True)
                
                if result.returncode == 0:
                    self.db_config = DatabaseConfig(
                        host=self.host_entry.get(),
                        port=int(self.port_entry.get()),
                        user=self.user_entry.get(),
                        password=self.pass_entry.get(),
                        database=self.db_entry.get()
                    )
                    self.root.after(0, self.connection_success)
                else:
                    error = result.stderr.decode('utf-8', errors='replace')[:100]
                    self.root.after(0, lambda: self.connection_failed(error))
            except Exception as e:
                self.root.after(0, lambda: self.connection_failed(str(e)))
        
        threading.Thread(target=test, daemon=True).start()
    
    def connection_success(self):
        self.conn_status.config(text="✅ Подключено!", fg="green")
        self.connect_btn.config(state="normal", text="🔌 ПОДКЛЮЧИТЬСЯ")
        self.add_log("✅ Подключение к PostgreSQL успешно!")
        self.control_frame.pack(fill=tk.X, padx=20, pady=10)
        self._on_frame_configure(None)
        self.apply_theme()
    
    def connection_failed(self, error):
        self.conn_status.config(text="❌ Ошибка", fg="red")
        self.connect_btn.config(state="normal", text="🔌 ПОДКЛЮЧИТЬСЯ")
        self.add_log(f"❌ Ошибка подключения: {error}")
        messagebox.showerror("Ошибка", f"Не удалось подключиться:\n\n{error}\n\nПроверьте:\n1. Запущен ли Docker\n2. Запущен ли контейнер postgres_backup")
    
    def toggle_system(self):
        if not self.db_config:
            messagebox.showwarning("Нет подключения", "Сначала подключитесь к базе данных")
            return
        
        if self.is_running:
            if self.backup_process:
                self.backup_process.terminate()
            self.is_running = False
            self.toggle_btn.config(text="▶️ ВКЛЮЧИТЬ СИСТЕМУ")
            self.add_log("⏹️ Система бэкапов остановлена")
        else:
            interval_seconds = int(self.rule_var.get())
            interval_text = self.get_interval_text(interval_seconds)
            
            self.save_interval_to_env(interval_seconds)
            
            self.backup_process = subprocess.Popen(
                ["python", "main.py", str(interval_seconds)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0
            )
            self.is_running = True
            self.toggle_btn.config(text="⏸️ ВЫКЛЮЧИТЬ СИСТЕМУ")
            self.add_log(f"🚀 Система бэкапов запущена (интервал: {interval_text})")
            self.read_output()
        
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
    
    def save_interval_to_env(self, interval):
        try:
            with open(".env", "r", encoding="utf-8") as f:
                lines = f.readlines()
            with open(".env", "w", encoding="utf-8") as f:
                for line in lines:
                    if line.startswith("BACKUP_INTERVAL="):
                        f.write(f"BACKUP_INTERVAL={interval}\n")
                    elif not line.startswith("BACKUP_RULE="):
                        f.write(line)
                f.write(f"BACKUP_INTERVAL={interval}\n")
        except:
            pass
    
    def read_output(self):
        if self.backup_process and self.backup_process.poll() is None:
            try:
                line = self.backup_process.stdout.readline()
                if line:
                    self.add_log(line.strip())
            except:
                pass
            self.root.after(500, self.read_output)
    
    def create_backup(self):
        if not self.db_config:
            messagebox.showwarning("Нет подключения", "Сначала подключитесь к базе данных")
            return
        
        self.add_log("🔄 Создание бэкапа...")
        self.backup_btn.config(state="disabled", text="⏳ ...")
        
        def do_backup():
            try:
                adapter = DockerPostgresAdapter()
                retention = RetentionManager("./backup_scripts", max_backups=3)
                
                timestamp = datetime.now().strftime("%d.%m.%Y-%H.%M.%S")
                backup_file = Path("./backup_scripts") / f"{timestamp}.dump"
                
                result = adapter.backup(self.db_config, backup_file)
                
                if result.success:
                    size = backup_file.stat().st_size
                    self.root.after(0, lambda: self.add_log(f"✅ Бэкап создан: {backup_file.name} ({size/1024:.2f} KB)"))
                    
                    deleted = retention.clean_old_backups()
                    if deleted:
                        self.root.after(0, lambda: self.add_log(f"🗑️ Удалены старые бэкапы: {', '.join(deleted)}"))
                else:
                    self.root.after(0, lambda: self.add_log(f"❌ Ошибка: {result.error_message}"))
            except Exception as e:
                self.root.after(0, lambda: self.add_log(f"❌ Ошибка: {e}"))
            finally:
                self.root.after(0, lambda: self.backup_btn.config(state="normal", text="💾 СОЗДАТЬ БЭКАП"))
        
        threading.Thread(target=do_backup, daemon=True).start()
    
    def restore_backup(self):
        if not self.db_config:
            messagebox.showwarning("Нет подключения", "Сначала подключитесь к базе данных")
            return
        
        file = filedialog.askopenfilename(title="Выберите файл бэкапа", 
                                           filetypes=[("Dump files", "*.dump")],
                                           initialdir="./backup_scripts")
        if not file:
            return
        
        if not messagebox.askyesno("Подтверждение", f"Восстановить из {Path(file).name}?\n\n⚠️ Это перезапишет базу данных!"):
            return
        
        self.add_log(f"🔄 Восстановление из {Path(file).name}...")
        self.restore_btn.config(state="disabled", text="⏳ ...")
        
        def do_restore():
            try:
                adapter = DockerPostgresAdapter()
                result = adapter.restore(Path(file), self.db_config)
                
                if result.success:
                    self.root.after(0, lambda: self.add_log("✅ Восстановление успешно!"))
                    self.root.after(0, lambda: messagebox.showinfo("Успех", "База данных восстановлена!"))
                else:
                    self.root.after(0, lambda: self.add_log(f"❌ Ошибка: {result.error_message}"))
            except Exception as e:
                self.root.after(0, lambda: self.add_log(f"❌ Ошибка: {e}"))
            finally:
                self.root.after(0, lambda: self.restore_btn.config(state="normal", text="🔄 ВОССТАНОВИТЬ"))
        
        threading.Thread(target=do_restore, daemon=True).start()
    
    def show_backups(self):
        retention = RetentionManager("./backup_scripts", max_backups=3)
        backups = retention.get_backups()
        
        if not backups:
            messagebox.showinfo("Бэкапы", "Нет сохранённых бэкапов")
            return
        
        win = tk.Toplevel(self.root)
        win.title("📁 Список бэкапов")
        win.geometry("700x450")
        win.minsize(500, 300)
        
        theme = self.themes["dark"] if self.dark_theme else self.themes["pink"]
        win.configure(bg=theme["bg"])
        
        win.grid_rowconfigure(0, weight=1)
        win.grid_columnconfigure(0, weight=1)
        
        list_frame = tk.Frame(win, bg=theme["bg"])
        list_frame.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        list_frame.grid_rowconfigure(0, weight=1)
        list_frame.grid_columnconfigure(0, weight=1)
        
        scrollbar = tk.Scrollbar(list_frame)
        scrollbar.grid(row=0, column=1, sticky="ns")
        
        listbox = tk.Listbox(list_frame, font=("Consolas", 10),
                             yscrollcommand=scrollbar.set)
        listbox.grid(row=0, column=0, sticky="nsew")
        scrollbar.config(command=listbox.yview)
        
        if self.dark_theme:
            listbox.configure(bg="#2d2d2d", fg="#00ff00")
        else:
            listbox.configure(bg="#FFE4E8", fg="#5C3A5C")
        
        for b in backups:
            listbox.insert(tk.END, f"{b['name']}  |  {b['created']}  |  {b['size']/1024:.2f} KB")
        
        close_btn = tk.Button(win, text="Закрыть", command=win.destroy, 
                              bg=theme["button_bg"], fg=theme["button_fg"], 
                              padx=20, pady=5, cursor="hand2",
                              relief=tk.FLAT, bd=0)
        close_btn.grid(row=1, column=0, pady=10)
    
    def add_log(self, message):
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
        self.log_text.see(tk.END)
        log_message(message)

if __name__ == "__main__":
    app = BackupGUI()