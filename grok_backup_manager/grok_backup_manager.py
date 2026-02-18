import os
import sys
import platform
import subprocess
import argparse
import logging
import shlex
import datetime
from pathlib import Path
from abc import ABC, abstractmethod
from typing import List, Optional, Tuple
from shutil import which

# Logging configuration
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - [%(levelname)s] - %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)


class BackupStrategy(ABC):
    """
    Abstract base class for backup strategies.
    """
    def __init__(self, dry_run: bool = False, mirror: bool = True,
                 exclude_files: List[str] = None, exclude_dirs: List[str] = None):
        self.dry_run = dry_run
        self.mirror = mirror
        self.exclude_files = exclude_files or []
        self.exclude_dirs = exclude_dirs or []

    @abstractmethod
    def build_command(self, source: str, destination: str) -> List[str]:
        pass

    @abstractmethod
    def validate_dependency(self) -> bool:
        pass

    def execute(self, source: str, destination: str) -> bool:
        # Normalize paths (important for rsync)
        source = str(Path(source).rstrip('/')) + '/'
        destination = str(Path(destination).rstrip('/'))

        if not os.path.exists(source) and ':' not in source:
            logger.error(f"Source directory does not exist: {source}")
            return False

        if not self.validate_dependency():
            logger.error("Required dependency not found")
            return False

        command = self.build_command(source, destination)
        cmd_str = ' '.join(shlex.quote(arg) for arg in command)
        logger.info(f"Executing command: {cmd_str}")

        try:
            return self._run_subprocess(command)
        except subprocess.CalledProcessError as e:
            self._handle_error(e)
            return False
        except Exception as e:
            logger.error(f"Unexpected error: {str(e)}")
            return False

    def _run_subprocess(self, command: List[str]) -> bool:
        result = subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True
        )
        if result.stdout.strip():
            logger.debug(f"Output:\n{result.stdout}")
        return True

    def _handle_error(self, error: subprocess.CalledProcessError):
        logger.error(f"Failed with exit code {error.returncode}")
        if error.stderr:
            logger.error(f"Details:\n{error.stderr}")
        if error.stdout:
            logger.debug(f"Stdout:\n{error.stdout}")


class RsyncStrategy(BackupStrategy):
    """Standard rsync implementation."""
    def validate_dependency(self) -> bool:
        return which('rsync') is not None

    def build_command(self, source: str, destination: str) -> List[str]:
        cmd = ['rsync', '-avh', '--numeric-ids']
        if self.mirror:
            cmd.append('--delete')
        if self.dry_run:
            cmd.append('--dry-run')
        for pattern in self.exclude_files + self.exclude_dirs:
            cmd.extend(['--exclude', pattern])
        cmd.extend([source, destination])
        return cmd


class TimeMachineStrategy(RsyncStrategy):
    """
    Incremental backup similar to macOS Time Machine using hard-links and basic rotation.
    Note: --link-dest currently has limitations with remote destinations.
    """
    def __init__(self, strategy_str: str = "1:1 30:7 365:30", ssh_port: int = None,
                 ssh_key: str = None, **kwargs):
        super().__init__(
            dry_run=kwargs.get('dry_run', False),
            mirror=kwargs.get('mirror', True),
            exclude_files=kwargs.get('exclude_files', []),
            exclude_dirs=kwargs.get('exclude_dirs', [])
        )
        self.strategy = self._parse_strategy(strategy_str)
        self.ssh_port = ssh_port
        self.ssh_key = ssh_key
        self.marker_file = ".rsync-time-machine-marker"

    def _parse_strategy(self, s: str) -> List[Tuple[int, int]]:
        """Example: '1:1 7:7 30:4 365:12' → [(1,1), (7,7), (30,4), (365,12)]"""
        result = []
        for part in s.split():
            try:
                days, keep = map(int, part.split(':'))
                result.append((days, keep))
            except:
                logger.warning(f"Ignoring invalid strategy part: {part}")
        return sorted(result)  # from shortest to longest period

    def _is_remote(self, path: str) -> bool:
        return ':' in path and '@' in path.split(':', 1)[0]

    def _remote_exec(self, cmd: str, remote_path: str, check=True) -> str:
        if not self._is_remote(remote_path):
            res = subprocess.run(cmd, shell=True, capture_output=True, text=True)
            if check and res.returncode != 0:
                raise subprocess.CalledProcessError(res.returncode, cmd, res.stdout, res.stderr)
            return res.stdout.strip()

        host, _ = remote_path.split(':', 1)
        ssh_cmd = ['ssh']
        if self.ssh_port:
            ssh_cmd.extend(['-p', str(self.ssh_port)])
        if self.ssh_key:
            ssh_cmd.extend(['-i', self.ssh_key])
        ssh_cmd.append(host)
        ssh_cmd.append(cmd)

        res = subprocess.run(ssh_cmd, capture_output=True, text=True)
        if check and res.returncode != 0:
            raise subprocess.CalledProcessError(res.returncode, ssh_cmd, res.stdout, res.stderr)
        return res.stdout.strip()

    def _get_backups(self, dest: str) -> List[str]:
        cmd = r"ls -1d -- */ 2>/dev/null | grep -E '^[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{6}/$' | sed 's|/$||' | sort"
        try:
            output = self._remote_exec(cmd, dest)
            return output.splitlines()
        except:
            return []

    def _verify_destination_marker(self, destination: str):
        marker_path = f"{destination}/{self.marker_file}"
        cmd = f"touch '{marker_path}' 2>/dev/null || exit 1"
        try:
            self._remote_exec(cmd, destination)
        except subprocess.CalledProcessError:
            raise RuntimeError(
                f"Could not create/access marker file in {destination}\n"
                "Check permissions or if this is a valid backup destination."
            )

    def execute(self, source: str, destination: str) -> bool:
        source = str(Path(source).rstrip('/')) + '/'
        destination = str(Path(destination).rstrip('/'))

        try:
            self._verify_destination_marker(destination)
        except RuntimeError as e:
            logger.error(str(e))
            return False

        timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S")
        new_backup = f"{destination}/{timestamp}"

        cmd = ['rsync', '-ah', '--numeric-ids', '--info=progress2']
        if self.dry_run:
            cmd.append('--dry-run')

        backups = self._get_backups(destination)
        if backups:
            latest = backups[-1]
            # IMPORTANT: --link-dest usually fails with remote destinations
            # Consider --compare-dest as fallback or use mounted remote FS
            cmd.append(f"--link-dest={destination}/{latest}")

        for p in self.exclude_files + self.exclude_dirs:
            cmd.extend(['--exclude', p])

        cmd.extend([source, f"{new_backup}/"])

        logger.info(f"Time Machine style backup → {timestamp}")

        try:
            self._remote_exec(f"mkdir -p '{new_backup}'", destination)
            result = subprocess.run(
                cmd, check=False, capture_output=True, text=True
            )

            # rsync exit codes: 0=ok, 23=partial, 24=vanished ok
            if result.returncode not in (0, 23, 24):
                logger.error(f"rsync failed (code {result.returncode})")
                if result.stderr:
                    logger.error(result.stderr)
                return False

            if result.stdout.strip():
                logger.info("rsync output:\n" + result.stdout)

            if not self.dry_run:
                self._basic_rotation(destination, backups + [timestamp])
                self._update_latest_symlink(destination, timestamp)

            return True

        except Exception as e:
            logger.exception("Error during Time Machine backup")
            return False

    def _basic_rotation(self, dest: str, backups: List[str]):
        # Very basic rotation — improve this later
        if len(backups) <= 10:
            return
        to_delete = backups[:-8]  # keep last 8 for now
        for old in to_delete:
            logger.info(f"Deleting old backup: {old}")
            self._remote_exec(f"rm -rf '{dest}/{old}'", dest, check=False)

    def _update_latest_symlink(self, dest: str, timestamp: str):
        cmd = f"rm -f '{dest}/latest' && ln -s '{timestamp}' '{dest}/latest'"
        self._remote_exec(cmd, dest, check=False)


class RobocopyStrategy(BackupStrategy):
    """Windows Robocopy implementation."""
    def validate_dependency(self) -> bool:
        return which('robocopy') is not None

    def build_command(self, source: str, destination: str) -> List[str]:
        cmd = ['robocopy', source.rstrip('\\'), destination.rstrip('\\')]
        if self.mirror:
            cmd.append('/MIR')
        else:
            cmd.append('/E')
        if self.dry_run:
            cmd.append('/L')
        if self.exclude_files:
            cmd.extend(['/XF'] + self.exclude_files)
        if self.exclude_dirs:
            cmd.extend(['/XD'] + self.exclude_dirs)
        cmd.extend(['/NP', '/R:3', '/W:5', '/MT:16', '/NDL'])
        return cmd

    def _run_subprocess(self, command: List[str]) -> bool:
        result = subprocess.run(command, capture_output=True, text=True)
        # Robocopy: <8 = success (with possible warnings), >=8 = real error
        if result.returncode >= 8:
            logger.error(f"Robocopy failed (code {result.returncode})")
            if result.stderr:
                logger.error(result.stderr)
            if result.stdout:
                logger.debug(result.stdout)
            return False
        logger.info(f"Robocopy finished with code {result.returncode}")
        if result.stdout.strip():
            logger.debug("Robocopy output:\n" + result.stdout)
        return True


class BackupContext:
    def __init__(self, args):
        self.source = args.source
        self.destination = args.destination
        system = platform.system().lower()

        common = {
            'dry_run': args.dry_run,
            'exclude_files': args.exclude_files,
            'exclude_dirs': args.exclude_dirs,
        }

        if args.mode == 'time-machine':
            if system == 'windows' and args.force != 'rsync':
                raise ValueError("Time Machine mode requires rsync (use WSL or Cygwin on Windows)")
            self.strategy = TimeMachineStrategy(
                strategy_str=args.strategy,
                ssh_port=args.ssh_port,
                ssh_key=args.ssh_key,
                **common
            )
        elif args.force == 'robocopy' or (system == 'windows' and not args.force):
            self.strategy = RobocopyStrategy(**common)
        else:
            self.strategy = RsyncStrategy(**common)

    def run(self):
        logger.info("=" * 70)
        logger.info(f"BACKUP STARTED   |  Strategy: {type(self.strategy).__name__}")
        logger.info(f"Source : {self.source}")
        logger.info(f"Destination: {self.destination}")
        logger.info("-" * 70)
        success = self.strategy.execute(self.source, self.destination)
        logger.info("-" * 70)
        logger.info(f"BACKUP FINISHED → {'SUCCESS' if success else 'FAILED'}")
        logger.info("=" * 70)
        return success


def main():
    parser = argparse.ArgumentParser(
        description="Cross-platform backup tool (rsync / time-machine / robocopy)"
    )
    parser.add_argument('source', help="Source path")
    parser.add_argument('destination', help="Destination path (can be remote: user@host:/path)")
    parser.add_argument('--mode', choices=['standard', 'time-machine'], default='standard',
                        help="standard or time-machine (incremental with hard-links)")
    parser.add_argument('--dry-run', action='store_true', help="Simulation - no changes made")
    parser.add_argument('--exclude-files', nargs='+', default=[], help="Files to exclude")
    parser.add_argument('--exclude-dirs', nargs='+', default=[], help="Directories to exclude")
    parser.add_argument('--strategy', default="1:1 30:7 365:12",
                        help="Rotation strategy (example: 1:1 7:7 30:4 365:12)")
    parser.add_argument('--ssh-port', type=int, help="Custom SSH port")
    parser.add_argument('--ssh-key', help="Path to SSH private key")
    parser.add_argument('--force', choices=['rsync', 'robocopy'],
                        help="Force backup engine (useful on Windows)")
    args = parser.parse_args()

    try:
        context = BackupContext(args)
        context.run()
    except Exception as e:
        logger.exception("Critical error initializing backup")
        sys.exit(1)


if __name__ == "__main__":
    main()