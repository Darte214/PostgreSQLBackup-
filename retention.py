from pathlib import Path
from datetime import datetime

class RetentionManager:
    def __init__(self, backup_dir: str, max_backups: int = 3):
        self.backup_dir = Path(backup_dir)
        self.max_backups = max_backups
        self.backup_dir.mkdir(parents=True, exist_ok=True)
    
    def clean_old_backups(self):
        backups = list(self.backup_dir.glob("*.dump"))
        
        if len(backups) <= self.max_backups:
            return
        
        backups.sort(key=lambda f: f.stat().st_mtime)
        to_delete = backups[:-(self.max_backups)]
        
        for f in to_delete:
            f.unlink()
        
        return [str(f.name) for f in to_delete]
    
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