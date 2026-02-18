# Backup Manager Py – Herramienta de Backups Incremental y Cross-Platform

[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

**Backup Manager Py** es una herramienta en Python inspirada en `rsync-time-backup` (Laurent22), pero con enfoque **sysadmin/devops old-school**, cross-platform (Linux, Windows via Cygwin/WSL, macOS) y extensible mediante OOP.

Características principales:
- Backups incrementales con **hard-links** (estilo Time Machine) → mínimo espacio usado
- Rotación automática de backups según estrategia personalizable (ej: 1:1 30:7 365:30)
- Soporte nativo para **rsync** (Linux/macOS/Cygwin/WSL) y **robocopy** (Windows nativo)
- Detección automática de OS y filesystem (NTFS, FAT, ext4, etc.) con ajustes de permisos
- Modo compresión opcional: zip, tar, tar.gz (para backups puntuales, no time-machine)
- Soporte para **destinos remotos via SSH** (rsync + ssh)
- Excludes via archivo, logging detallado, lock para evitar ejecuciones concurrentes
- Chequeo de espacio disponible + expiración automática si low space
- Marker de seguridad + symlink "latest" para acceso rápido

Ideal para sysadmins, data hoarders, homelabs y entornos mixtos Windows/Linux.

## Instalación

1. Clona el repositorio:
   ```bash
   git clone https://github.com/tu-usuario/backup-manager-py.git
   cd backup-manager-py

   python -m venv venv
source venv/bin/activate    # Linux/macOS
# o en Windows: venv\Scripts\activate

from backup_manager import BackupManager, TimeMachineRsyncTool

tool = TimeMachineRsyncTool(
    exclude_file="exclude.txt",           # Opcional
    strategy="1:1 30:7 365:30",           # Mantener: 1 por hora (1 día), 1 por día (30 días), 1 por mes (365 días)
    log_to_destination=True
)

manager = BackupManager(
    tool=tool,
    filesystem_type="ext4"                # o "ntfs", "fat", etc.
)

manager.perform_backup(
    source="/home/usuario/datos/",
    dest="/mnt/backup-nas/"
)

manager = BackupManager(
    tool=TimeMachineRsyncTool(),
    filesystem_type="ntfs"
)
manager.perform_backup("C:\\Datos\\", "D:\\Backup\\")

manager = BackupManager(
    filesystem_type="fat",
    compression="zip"                     # o "tar", "tar.gz"
)
manager.perform_backup("/tmp/source/", "/media/usb/")
# → Crea backup_YYYYMMDD_HHMMSS.zip

tool = TimeMachineRsyncTool(ssh_port=2222, ssh_key="~/.ssh/id_ed25519")
manager = BackupManager(tool=tool)
manager.perform_backup("/var/www/", "backup@servidor-remoto:/backups/www/")

backup_manager.py       # Archivo principal con todas las clases
exclude.txt             # Ejemplo de excludes (formato rsync)
README.md
examples/
  ├── basic.py
  ├── remote_ssh.py
  └── compression.py

  Estrategia,Descripción
1:1 7:1,"1 por hora (1 día), 1 por día (7 días) – ideal para pruebas rápidas"
1:1 30:7 365:30,Estrategia por defecto: hourly → daily → monthly
1:1 90:1,Mantener todo el primer día + 1 backup cada 90 días
no_auto_expire,Desactiva borrado automático por espacio bajo (útil para NAS grandes)

TimeMachineRsyncTool(rsync_flags="-aH --info=progress2 --partial --dry-run")

Contribuciones y limitaciones conocidas

Actualmente la rotación por buckets está simplificada (borra oldest primero). PRs bienvenidos para implementar grouping exacto como el script bash original.
Hard-links y symlinks requieren filesystem que los soporte (NTFS ok en Windows 10+, ext4 ok, FAT no).
Logging remoto via SSH aún básico (logs locales por default).

¡Pull requests, issues y forks son bienvenidos!
Licencia
MIT License – haz lo que quieras, pero mantén el crédito si lo usas como base.
Hecho con ❤️ por un sysadmin que odia perder datos desde 1998.