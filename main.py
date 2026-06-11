import os
import sys
import time
import threading
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv
from docker_adapter import DockerPostgresAdapter, DatabaseConfig
from retention import RetentionManager
from logger_notify import log_message, notify_error

load_dotenv()

BACKUP_DIR = os.getenv("BACKUP_DIR", "./backup_scripts")
MAX_BACKUPS = 3

class BackupScheduler:
    def __init__(self, interval_seconds: int):
        self.backup_dir = Path(BACKUP_DIR)
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self.interval_seconds = interval_seconds
        self.running = True
        
        self.adapter = DockerPostgresAdapter()
        self.retention = RetentionManager(str(self.backup_dir), max_backups=MAX_BACKUPS)
        
        self.db_config = DatabaseConfig(
            host=os.getenv("PG_HOST", "localhost"),
            port=int(os.getenv("PG_PORT", 5432)),
            user=os.getenv("PG_USER", "postgres"),
            password=os.getenv("PG_PASSWORD", "12345"),
            database=os.getenv("PG_DATABASE", "postgres")
        )
        
        interval_text = self.get_interval_text(interval_seconds)
        log_message(f"Планировщик запущен. Интервал: {interval_text}")
    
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
    
    def run_backup(self):
        now = datetime.now()
        timestamp = now.strftime("%d.%m.%Y-%H.%M.%S")
        backup_file = self.backup_dir / f"{timestamp}.dump"
        
        log_message(f"Запуск бэкапа (интервал: {self.get_interval_text(self.interval_seconds)})")
        print(f"🔄 Бэкап: {backup_file.name}")
        
        result = self.adapter.backup(self.db_config, backup_file)
        
        if result.success:
            size = backup_file.stat().st_size
            log_message(f"✅ Бэкап создан: {backup_file.name} ({size} байт)")
            print(f"✅ Создан: {backup_file.name} ({size/1024:.2f} KB)")
            
            deleted = self.retention.clean_old_backups()
            if deleted:
                log_message(f"Удалены старые бэкапы: {', '.join(deleted)}")
        else:
            log_message(f"❌ Ошибка бэкапа: {result.error_message}", "ERROR")
            notify_error(result.error_message)
    
    def start(self):
        print("\n" + "="*50)
        print("🚀 ЗАПУСК ПЛАНИРОВЩИКА БЭКАПОВ")
        print(f"📁 Папка: {self.backup_dir.absolute()}")
        print(f"⏱️ Интервал: {self.get_interval_text(self.interval_seconds)}")
        print("="*50 + "\n")
        
        # Первый бэкап сразу
        self.run_backup()
        
        # Цикл с интервалом
        while self.running:
            time.sleep(self.interval_seconds)
            if self.running:
                self.run_backup()
    
    def stop(self):
        self.running = False

if __name__ == "__main__":
    # Получаем интервал из аргумента командной строки
    interval = 3600  # по умолчанию час
    if len(sys.argv) > 1:
        try:
            interval = int(sys.argv[1])
        except:
            pass
    
    scheduler = BackupScheduler(interval)
    try:
        scheduler.start()
    except KeyboardInterrupt:
        scheduler.stop()
        log_message("Планировщик остановлен")
        print("\n👋 Остановка")