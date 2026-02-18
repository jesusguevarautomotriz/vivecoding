Para usar esta documentación en VS Code, crea un archivo llamado README.md y pega el siguiente contenido:

Backup Tool Pro

Una herramienta de respaldo profesional, multiplataforma y extensible escrita en Python. Utiliza una arquitectura orientada a objetos para alternar entre diferentes motores de copia como rsync (Linux/macOS) y robocopy (Windows), ofreciendo un modo avanzado de copias incrementales similar a Time Machine.

Características Principales

Multiplataforma: Detección automática de SO para usar la mejor herramienta disponible.

Modo Time Machine: Respaldos incrementales basados en hard-links mediante rsync, permitiendo múltiples versiones sin duplicar el espacio de almacenamiento.

Soporte SSH: Capacidad de realizar respaldos en servidores remotos.

Estrategia de Rotación: Configuración flexible para expirar respaldos antiguos (ej. mantener diarios, semanales y mensuales).

Seguridad: Uso de archivos marcadores (.rsync-time-backup-destination) para evitar respaldos en destinos incorrectos o discos no montados.

Exclusiones: Soporte nativo para ignorar archivos o directorios específicos mediante el CLI.

Requisitos

Python 3.7+

Sistemas Unix (Linux/macOS): rsync y ssh instalados.

Windows: robocopy (nativo). Para usar el modo time-machine en Windows, se requiere un entorno compatible con rsync (como WSL o Cygwin).

Instalación

Simplemente descarga el archivo backup_tool.py en tu carpeta de proyecto:

# Crear carpeta de proyecto
mkdir my-backup-project
cd my-backup-project
# (Copia el archivo backup_tool.py aquí)


Uso

1. Respaldo Estándar

Copia simple de origen a destino. Detecta automáticamente si usar rsync o robocopy.

python backup_tool.py /ruta/origen /ruta/destino


2. Modo Time Machine (Incrementales)

Crea una carpeta con la fecha actual y vincula archivos no modificados al respaldo anterior mediante hard-links.

python backup_tool.py /ruta/origen /ruta/destino --mode time-machine


3. Respaldo Remoto vía SSH

Utiliza el formato usuario@host:/ruta para el destino.

python backup_tool.py /home/usuario/datos usuario@servidor:/backups --mode time-machine --ssh-port 22


4. Simulación (Dry Run)

Prueba el comando sin realizar cambios reales en el disco.

python backup_tool.py /origen /destino --dry-run


Argumentos del CLI

Argumento

Descripción

source

Ruta de la carpeta origen.

destination

Ruta destino (soporta user@host:/path).

--mode

standard (default) o time-machine.

--dry-run

Simula la ejecución (modo lectura).

--exclude-files

Lista de archivos a ignorar (espacio entre nombres).

--exclude-dirs

Lista de carpetas a ignorar.

--strategy

Configuración de rotación (ej. "1:1 30:7 365:30").

--ssh-port

Puerto SSH para conexiones remotas.

--ssh-key

Ruta a la llave privada SSH.

--force

Fuerza el uso de rsync o robocopy.

Estructura del Código

El código implementa el patrón de diseño Strategy:

BackupStrategy: Interfaz abstracta para definir el comportamiento de respaldo.

RsyncStrategy / RobocopyStrategy: Implementaciones concretas según la herramienta.

TimeMachineStrategy: Lógica de versionado, hard-links y rotación basada en rsync.

BackupContext: Orquestador que inicializa la estrategia correcta según el entorno y comandos.

Desarrollado para la gestión eficiente y segura de datos.