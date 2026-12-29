"""Use private permissions for newly created local data on POSIX systems."""
import os
from pathlib import Path


def private_database(path: Path):
    path = Path(path)
    path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    if path.is_symlink():
        raise ValueError("Refusing to open a database through a symbolic link")
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        if not path.is_file() or path.is_symlink():
            raise ValueError("Database path is not a regular file")
    else:
        os.close(fd)
    # SQLite journal files inherit the database's permissions.
    if os.name == "posix":
        os.chmod(path, 0o600)
