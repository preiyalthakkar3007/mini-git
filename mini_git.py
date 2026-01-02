import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, Optional

# Name of the repository directory (similar to .git)
MINI_DIR = Path(".mini-git")

# Core directories and files used by Mini-Git
OBJECTS_DIR = MINI_DIR / "objects"
COMMITS_DIR = MINI_DIR / "commits"
INDEX_FILE = MINI_DIR / "index"
HEAD_FILE = MINI_DIR / "HEAD"
CONFIG_FILE = MINI_DIR / "config.json"


def ensure_repo_exists() -> None:
    """
    Stop the program with a clear message if the current folder
    is not a Mini-Git repository.
    """
    if not MINI_DIR.exists():
        raise SystemExit("No Mini-Git repository found here. Run: python mini_git.py init")


def sha1_bytes(data: bytes) -> str:
    """
    Compute a SHA-1 hex digest for the given bytes.
    """
    return hashlib.sha1(data).hexdigest()


def write_object(object_hash: str, content: bytes) -> Path:
    """
    Store an object in .mini-git/objects/<hash> if it doesn't already exist.
    Returns the path to the stored object.
    """
    OBJECTS_DIR.mkdir(parents=True, exist_ok=True)

    object_path = OBJECTS_DIR / object_hash
    if not object_path.exists():
        object_path.write_bytes(content)
    return object_path


def load_index() -> Dict[str, str]:
    """
    Load the staging index (file_path -> object_hash).
    """
    if not INDEX_FILE.exists():
        raise SystemExit("Index file is missing. Your repo may be corrupted (.mini-git/index).")

    raw = INDEX_FILE.read_text(encoding="utf-8").strip()
    if not raw:
        return {}

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        raise SystemExit("Index file is not valid JSON. Your repo may be corrupted (.mini-git/index).")

    if not isinstance(data, dict):
        raise SystemExit("Index file format invalid. Expected a JSON object.")

    cleaned: Dict[str, str] = {}
    for k, v in data.items():
        if isinstance(k, str) and isinstance(v, str):
            cleaned[k] = v
    return cleaned


def save_index(index: Dict[str, str]) -> None:
    """
    Save the staging index as pretty JSON for readability.
    """
    INDEX_FILE.write_text(json.dumps(index, indent=2, sort_keys=True), encoding="utf-8")


def normalize_repo_path(file_path: Path) -> str:
    """
    Convert a filesystem path to a repo-relative, stable string key.
    """
    try:
        rel = file_path.resolve().relative_to(Path.cwd().resolve())
    except ValueError:
        rel = file_path

    return rel.as_posix()


def read_head() -> str:
    """
    Read the current HEAD commit hash (empty string if none).
    """
    if not HEAD_FILE.exists():
        return ""
    return HEAD_FILE.read_text(encoding="utf-8").strip()


def write_head(commit_hash: str) -> None:
    """
    Update HEAD to point to the given commit hash.
    """
    HEAD_FILE.write_text(commit_hash.strip(), encoding="utf-8")


def commit_hash_from_dict(commit_obj: Dict[str, Any]) -> str:
    """
    Compute a stable commit hash from the commit object.
    We use canonical JSON (sorted keys, compact separators) for stability.
    """
    canonical = json.dumps(commit_obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return sha1_bytes(canonical.encode("utf-8"))


def commit_path(commit_hash: str) -> Path:
    return COMMITS_DIR / f"{commit_hash}.json"


def save_commit(commit_hash: str, commit_obj: Dict[str, Any]) -> None:
    COMMITS_DIR.mkdir(parents=True, exist_ok=True)
    commit_path(commit_hash).write_text(json.dumps(commit_obj, indent=2, sort_keys=True), encoding="utf-8")


def load_commit(commit_hash: str) -> Dict[str, Any]:
    path = commit_path(commit_hash)
    if not path.exists():
        raise SystemExit(f"Commit not found: {commit_hash}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        raise SystemExit(f"Commit file is corrupted: {path}")


def cmd_init(args):
    """
    Initialize a new Mini-Git repository.
    Creates the internal directory structure and metadata files.
    """
    if MINI_DIR.exists():
        print("Repository already initialized (.mini-git exists).")
        return

    MINI_DIR.mkdir()
    OBJECTS_DIR.mkdir()
    COMMITS_DIR.mkdir()

    # The index is our staging area. We'll store a JSON map of file_path -> object_hash.
    INDEX_FILE.write_text("{}", encoding="utf-8")

    # HEAD points to the latest commit hash (empty initially).
    HEAD_FILE.write_text("", encoding="utf-8")

    config = {
        "repo_format_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "mini_git_version": "v3"
    }
    CONFIG_FILE.write_text(json.dumps(config, indent=2), encoding="utf-8")

    print("Initialized empty Mini-Git repository in .mini-git/")


def cmd_hash_object(args):
    """
    Hash a file and store it in objects.
    """
    ensure_repo_exists()

    file_path = Path(args.file)
    if not file_path.exists():
        raise SystemExit(f"File not found: {file_path}")
    if file_path.is_dir():
        raise SystemExit(f"Expected a file but got a directory: {file_path}")

    content = file_path.read_bytes()
    object_hash = sha1_bytes(content)
    write_object(object_hash, content)

    print(object_hash)


def cmd_add(args):
    """
    Stage one or more files:
    - store file content as objects
    - record file_path -> object_hash in the index
    """
    ensure_repo_exists()

    index = load_index()

    for raw_path in args.files:
        file_path = Path(raw_path)

        if not file_path.exists():
            raise SystemExit(f"File not found: {file_path}")
        if file_path.is_dir():
            raise SystemExit(f"Expected a file but got a directory: {file_path}")

        content = file_path.read_bytes()
        object_hash = sha1_bytes(content)
        write_object(object_hash, content)

        key = normalize_repo_path(file_path)
        index[key] = object_hash

    save_index(index)
    print("Files staged.")


def cmd_commit(args):
    """
    Create a commit from the current staging index and move HEAD to it.
    """
    ensure_repo_exists()

    message = (args.message or "").strip()
    if not message:
        raise SystemExit("Commit message is required. Use: python mini_git.py commit -m \"message\"")

    index = load_index()
    if not index:
        raise SystemExit("Nothing to commit. Stage files first using: python mini_git.py add <file>")

    parent = read_head()

    commit_obj: Dict[str, Any] = {
        "message": message,
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "parent": parent,
        "tree": index  # snapshot of staged files at commit time
    }

    chash = commit_hash_from_dict(commit_obj)

    # Save commit only if it doesn't already exist (idempotent)
    path = commit_path(chash)
    if not path.exists():
        save_commit(chash, commit_obj)

    write_head(chash)

    # Clear the staging area after a successful commit
    save_index({})

    print(chash)



def format_commit_line(commit_hash: str, commit_obj: Dict[str, Any]) -> str:
    msg = commit_obj.get("message", "")
    ts = commit_obj.get("timestamp", "")
    return f"{commit_hash}\n  Date: {ts}\n  Message: {msg}\n"


def cmd_log(args):
    """
    Print commit history by walking parent pointers from HEAD.
    """
    ensure_repo_exists()

    head = read_head()
    if not head:
        print("No commits yet.")
        return

    current = head
    visited = set()

    while current:
        if current in visited:
            raise SystemExit("History loop detected. Repo may be corrupted.")
        visited.add(current)

        obj = load_commit(current)
        print(format_commit_line(current, obj))
        current = obj.get("parent", "").strip()

def cmd_checkout(args):
    """
    Restore the working directory to match the snapshot of a given commit.
    This places the repo in a detached HEAD state.
    """
    ensure_repo_exists()

    commit_hash = args.commit.strip()
    if not commit_hash:
        raise SystemExit("Commit hash is required.")

    commit_obj = load_commit(commit_hash)
    tree = commit_obj.get("tree", {})

    if not isinstance(tree, dict):
        raise SystemExit("Invalid commit tree. Repo may be corrupted.")

    # Restore each file from the commit snapshot
    for path_key, obj_hash in tree.items():
        obj_path = OBJECTS_DIR / obj_hash
        if not obj_path.exists():
            raise SystemExit(f"Missing object for {path_key}: {obj_hash}")

        file_path = Path(path_key)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_bytes(obj_path.read_bytes())

    # Move HEAD to the checked-out commit
    write_head(commit_hash)

    # Clear staging area (detached HEAD, clean index)
    save_index({})

    print(f"Checked out commit {commit_hash}")

def cmd_cat_object(args):
    """
    Print the raw contents of an object stored in .mini-git/objects/<hash>.
    """
    ensure_repo_exists()

    object_hash = args.hash.strip()
    if not object_hash:
        raise SystemExit("Object hash is required.")

    obj_path = OBJECTS_DIR / object_hash
    if not obj_path.exists():
        raise SystemExit(f"Object not found: {object_hash}")

    try:
        data = obj_path.read_bytes()
        # Print as text if possible; otherwise print raw bytes repr
        try:
            print(data.decode("utf-8"))
        except UnicodeDecodeError:
            print(data)
    except OSError as e:
        raise SystemExit(f"Failed to read object {object_hash}: {e}")

def cmd_status(args):
    """
    Display repository health and staged (indexed) files.
    """
    if not MINI_DIR.exists():
        print("No Mini-Git repository found in this directory.")
        print("Run 'python mini_git.py init' to initialize one.")
        return

    print("Mini-Git repository status:\n")

    checks = {
        "objects directory": OBJECTS_DIR.exists(),
        "commits directory": COMMITS_DIR.exists(),
        "index file": INDEX_FILE.exists(),
        "HEAD file": HEAD_FILE.exists(),
        "config file": CONFIG_FILE.exists(),
    }

    for name, exists in checks.items():
        status = "present" if exists else "missing"
        print(f"  {name}: {status}")

    head = read_head()
    print(f"\nHEAD: {head if head else '(no commits)'}")

    print("\nStaging area (index):")
    if not INDEX_FILE.exists():
        print("  index missing")
        return

    index = load_index()
    if not index:
        print("  no files staged")
        return

    for path_key, obj_hash in index.items():
        obj_path = OBJECTS_DIR / obj_hash
        obj_status = "stored" if obj_path.exists() else "missing object"
        print(f"  {path_key} -> {obj_hash} ({obj_status})")


def main():
    parser = argparse.ArgumentParser(
        description="Mini-Git: a minimal version control system for learning."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init", help="Initialize a new Mini-Git repository")
    init_parser.set_defaults(func=cmd_init)

    status_parser = subparsers.add_parser("status", help="Show repository status")
    status_parser.set_defaults(func=cmd_status)

    hash_parser = subparsers.add_parser("hash-object", help="Hash a file and store it in objects")
    hash_parser.add_argument("file", help="Path to the file to hash")
    hash_parser.set_defaults(func=cmd_hash_object)

    add_parser = subparsers.add_parser("add", help="Stage files (write entries into the index)")
    add_parser.add_argument("files", nargs="+", help="One or more files to stage")
    add_parser.set_defaults(func=cmd_add)

    commit_parser = subparsers.add_parser("commit", help="Create a commit from the staging area")
    commit_parser.add_argument("-m", "--message", required=True, help="Commit message")
    commit_parser.set_defaults(func=cmd_commit)

    log_parser = subparsers.add_parser("log", help="Show commit history")
    log_parser.set_defaults(func=cmd_log)

    checkout_parser = subparsers.add_parser(
    "checkout",
    help="Restore working directory to a specific commit (detached HEAD)"
    )   
    checkout_parser.add_argument("commit", help="Commit hash to check out")
    checkout_parser.set_defaults(func=cmd_checkout)

    cat_parser = subparsers.add_parser(
    "cat-object",
    help="Print the contents of an object by its hash"
    )
    cat_parser.add_argument("hash", help="Object hash to display")
    cat_parser.set_defaults(func=cmd_cat_object)


    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
