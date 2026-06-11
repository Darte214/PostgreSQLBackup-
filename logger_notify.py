import os
from datetime import datetime
from pathlib import Path

LOG_DIR = "./logs"
Path(LOG_DIR).mkdir(exist_ok=True)

def log_message(msg: str, level="INFO"):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_file = Path(LOG_DIR) / "backup.log"
    
    line = f"{timestamp} | {level:8} | {msg}"
    
    # Вывод в консоль
    if level == "ERROR":
        print(f"❌ {msg}")
    elif level == "WARNING":
        print(f"⚠️ {msg}")
    else:
        print(f"✅ {msg}")
    
    # Запись в файл
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(line + "\n")
    
    # Отдельный файл для ошибок
    if level == "ERROR":
        with open(Path(LOG_DIR) / "errors.log", "a", encoding="utf-8") as f:
            f.write(line + "\n")

def notify_error(error_msg: str):
    """Уведомление об ошибке (заглушка, можно добавить Telegram)"""
    log_message(f"УВЕДОМЛЕНИЕ: {error_msg}", "ERROR")