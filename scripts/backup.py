"""Backup i databazës me pg_dump. Lexon DATABASE_URL nga .env; fjalëkalimi nuk shfaqet."""

import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote, urlsplit

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent


def find_pg_dump() -> str:
    found = shutil.which("pg_dump")
    if found:
        return found
    program_files = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
    versions = sorted(
        program_files.glob("PostgreSQL/*/bin/pg_dump.exe"),
        key=lambda path: int(path.parts[-3]) if path.parts[-3].isdigit() else 0,
    )
    if not versions:
        sys.exit("pg_dump nuk u gjet. Instalo PostgreSQL ose shtoje dosjen bin në PATH.")
    return str(versions[-1])


def main() -> int:
    load_dotenv(ROOT / ".env")
    url = urlsplit(os.environ.get("DATABASE_URL", ""))
    if not url.scheme.startswith("postgresql"):
        sys.exit("DATABASE_URL mungon ose nuk është PostgreSQL.")

    folder = ROOT / "backups"
    folder.mkdir(exist_ok=True)
    target = folder / f"{url.path.lstrip('/')}_{datetime.now():%Y%m%d_%H%M%S}.dump"
    command = [
        find_pg_dump(), "-h", url.hostname or "localhost", "-p", str(url.port or 5432),
        "-U", unquote(url.username or ""), "-F", "c", "-f", str(target), url.path.lstrip("/"),
    ]
    environment = {**os.environ, "PGPASSWORD": unquote(url.password or "")}
    if subprocess.run(command, env=environment).returncode != 0:
        target.unlink(missing_ok=True)
        print("BACKUP DËSHTOI")
        return 1
    print(f"OK: {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
