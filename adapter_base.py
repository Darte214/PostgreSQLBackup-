from abc import ABC, abstractmethod
from pathlib import Path
from dataclasses import dataclass

@dataclass
class DatabaseConfig:
    host: str
    port: int
    user: str
    password: str
    database: str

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
    
    @abstractmethod
    def validate(self, backup_path: Path) -> bool:
        pass