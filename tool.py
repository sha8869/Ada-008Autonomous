import os
from pathlib import Path
from langchain_core.tools import tool

PLAYGROUNDS_ROOT = Path(os.getenv("PLAYGROUND_ROOT", "./playgrounds")).resolve()
PLAYGROUNDS_ROOT.mkdir(parents=True, exist_ok=True)


def get_playground_dir(session_id: str) -> Path:
    safe_sid = "".join(c for c in session_id if c.isalnum() or c in ("-", "_")) or "default"
    pg = (PLAYGROUNDS_ROOT / safe_sid).resolve()
    pg.mkdir(parents=True, exist_ok=True)
    return pg


def secure_path(requested_path: str, playground_dir: Path) -> Path:
    """Validates that the requested path stays strictly inside the session's PlayGround."""
    safe_request = str(requested_path).lstrip("\\/")
    target_path = (playground_dir / safe_request).resolve()

    if not target_path.is_relative_to(playground_dir):
        raise ValueError(f"[SECURITY BLOCK] Sandbox escape attempt denied: {requested_path}")

    return target_path


def make_tools(session_id: str) -> list:
    """Creates the 5 PlayGround tools scoped to a specific user session."""
    pg_dir = get_playground_dir(session_id)

    @tool
    def list_directory(directory_path: str = "") -> str:
        """Lists all files and folders inside a specified directory within the PlayGround."""
        try:
            target = secure_path(directory_path, pg_dir)
            if not target.exists():
                return f"Directory does not exist: {directory_path}"
            items = sorted(os.listdir(target))
            return f"Contents of '{directory_path or '.'}': " + ", ".join(items) if items else "Directory is empty."
        except Exception as e:
            return str(e)

    @tool
    def read_file(file_path: str) -> str:
        """Reads and returns the exact contents of a file inside the PlayGround."""
        try:
            target = secure_path(file_path, pg_dir)
            if not target.is_file():
                return f"File not found: {file_path}"
            return target.read_text(encoding="utf-8")
        except Exception as e:
            return str(e)

    @tool
    def write_file(file_path: str, content: str) -> str:
        """Writes content to a file. Creates folders automatically if they don't exist."""
        try:
            target = secure_path(file_path, pg_dir)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
            return f"Successfully written to {file_path}"
        except Exception as e:
            return str(e)

    @tool
    def create_directory(directory_path: str) -> str:
        """Creates a new empty folder inside the PlayGround."""
        try:
            target = secure_path(directory_path, pg_dir)
            target.mkdir(parents=True, exist_ok=True)
            return f"Directory created: {directory_path}"
        except Exception as e:
            return str(e)

    @tool
    def delete_file(file_path: str) -> str:
        """
        Marks a file for deletion. You MUST use this tool to delete files.
        It will return a system flag requesting human authorization.
        """
        try:
            target = secure_path(file_path, pg_dir)
            if not target.is_file():
                return f"File not found: {file_path}"
            return f"[SYSTEM_FLAG_DELETE_REQUESTED: {target}]"
        except Exception as e:
            return str(e)

    return [list_directory, read_file, write_file, create_directory, delete_file]
