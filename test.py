import hashlib
import os
import shutil
import stat
import sys
import tempfile
import time
from collections import defaultdict

# Rules for grouping files and spotting easy cleanup targets
EXT_MAP = {
    ".jpg": "Images", ".jpeg": "Images", ".png": "Images", ".gif": "Images",
    ".mp4": "Videos", ".mkv": "Videos", ".mov": "Videos",
    ".mp3": "Audio", ".wav": "Audio",
    ".pdf": "Docs", ".docx": "Docs", ".txt": "Docs",
    ".zip": "Archives", ".tar": "Archives", ".gz": "Archives",
    ".py": "Code", ".js": "Code", ".c": "Code", ".html": "Code",
}
TEMP_EXTS = {".tmp", ".bak", ".log"}
JUNK_DIRS = {"__pycache__", "node_modules", ".cache"}


def fmt_size(b):
    """Convert bytes into a readable string (KB, MB, GB, etc.)."""
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if b < 1024:
            return f"{b:.0f} B" if unit == "B" else f"{b:.1f} {unit}"
        b /= 1024
    return f"{b:.1f} PB"


def scan_folder(root):
    """Walk the directory tree and collect regular file sizes and folder totals."""
    files = []
    folder_sizes = defaultdict(int)
    seen_inodes = set()

    # Traverse directory tree without following symlinks
    for dirpath, _, filenames in os.walk(root, followlinks=False):
        for name in filenames:
            path = os.path.join(dirpath, name)
            try:
                st = os.lstat(path)  # Read metadata without following symlinks
            except OSError:
                continue  # Skip unreadable or broken entries

            if not stat.S_ISREG(st.st_mode):  # Only count regular files
                continue

            # Avoid double-counting hard links pointing to the same inode
            if st.st_ino:
                inode_key = (st.st_dev, st.st_ino)
                if inode_key in seen_inodes:
                    continue
                seen_inodes.add(inode_key)

            files.append({"path": path, "size": st.st_size, "mtime": st.st_mtime})

            # Add file size to its parent folders up to root
            cur = os.path.dirname(path)
            while True:
                folder_sizes[cur] += st.st_size
                if cur == root or os.path.dirname(cur) == cur:
                    break
                cur = os.path.dirname(cur)

    return files, folder_sizes


def file_sha256(path):
    """Hash a file in chunks so large files don't overload memory."""
    h = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            while chunk := f.read(65536):
                h.update(chunk)
    except OSError:
        return None
    return h.hexdigest()


def show_report(root, files, folder_sizes, top_n=5):
    """Print only the essential disk stats, top items, and cleanup tips."""
    total_bytes = sum(f["size"] for f in files)
    usage = shutil.disk_usage(root)  # Query OS partition space
    used_pct = (usage.used / usage.total * 100) if usage.total else 0

    print(f"\n=== DISK ANALYZER: {root} ===")
    print(f"Partition : {fmt_size(usage.used)} / {fmt_size(usage.total)} used ({used_pct:.1f}%) | Free: {fmt_size(usage.free)}")
    print(f"Scanned   : {len(files)} files | {fmt_size(total_bytes)}")

    # 1. Space by file type
    by_type = defaultdict(int)
    for f in files:
        ext = os.path.splitext(f["path"])[1].lower()
        by_type[EXT_MAP.get(ext, "Other")] += f["size"]
    print("\n--- Space by Type ---")
    for cat, sz in sorted(by_type.items(), key=lambda x: x[1], reverse=True):
        print(f"  {cat:<10} {fmt_size(sz):>10}")

    # 2. Largest folders and files
    print(f"\n--- Top {top_n} Folders ---")
    subfolders = [(p, s) for p, s in folder_sizes.items() if p != root]
    for p, s in sorted(subfolders, key=lambda x: x[1], reverse=True)[:top_n]:
        print(f"  {fmt_size(s):>10}  {os.path.relpath(p, root)}")

    print(f"\n--- Top {top_n} Files ---")
    for f in sorted(files, key=lambda x: x["size"], reverse=True)[:top_n]:
        print(f"  {fmt_size(f['size']):>10}  {os.path.relpath(f['path'], root)}")

    # 3. Quick cleanup suggestions (temp files, junk folders, duplicates)
    temp_waste = 0
    by_size = defaultdict(list)
    for f in files:
        rel = os.path.relpath(f["path"], root)
        parts = set(rel.split(os.sep))
        ext = os.path.splitext(f["path"])[1].lower()
        if ext in TEMP_EXTS or (parts & JUNK_DIRS):
            temp_waste += f["size"]
        by_size[f["size"]].append(f["path"])

    dup_waste = 0
    for paths in by_size.values():
        if len(paths) > 1:  # Only hash files that share the exact same byte size
            hashes = defaultdict(list)
            for p in paths:
                if digest := file_sha256(p):
                    hashes[digest].append(p)
            for same in hashes.values():
                if len(same) > 1:
                    dup_waste += os.path.getsize(same[0]) * (len(same) - 1)

    print("\n--- Cleanup Tips (Advisory Only) ---")
    print(f"  Temp / cache files : ~{fmt_size(temp_waste)}")
    print(f"  Duplicate files    : ~{fmt_size(dup_waste)}")


def run_demo():
    """Create a temporary sample folder, analyze it, and clean up afterward."""
    with tempfile.TemporaryDirectory(prefix="disk_demo_") as tmp:
        os.makedirs(os.path.join(tmp, "project", "node_modules"))
        os.makedirs(os.path.join(tmp, "media"))

        with open(os.path.join(tmp, "media", "video1.mp4"), "wb") as f:
            f.write(b"A" * (2 * 1024 * 1024))  # 2 MB sample video
        with open(os.path.join(tmp, "media", "video1_copy.mp4"), "wb") as f:
            f.write(b"A" * (2 * 1024 * 1024))  # Exact duplicate
        with open(os.path.join(tmp, "project", "node_modules", "pkg.log"), "wb") as f:
            f.write(b"x" * (512 * 1024))  # 512 KB cache/log file
        with open(os.path.join(tmp, "notes.txt"), "w") as f:
            f.write("Hello disk analyzer!")

        # Backdate notes.txt by 10 days just as sample metadata
        old_time = time.time() - 10 * 86400
        os.utime(os.path.join(tmp, "notes.txt"), (old_time, old_time))

        files, folder_sizes = scan_folder(tmp)
        show_report(tmp, files, folder_sizes)


if __name__ == "__main__":
    # Run with `--demo` (or no args if you prefer) -> python script.py --demo [folder]
    if "--demo" in sys.argv:
        run_demo()
    else:
        target = next((a for a in sys.argv[1:] if not a.startswith("-")), ".")
        if not os.path.isdir(target):
            print(f"Not a folder: {target}")
            sys.exit(1)
        target = os.path.abspath(target)
        files, folder_sizes = scan_folder(target)
        show_report(target, files, folder_sizes)