import argparse
import hashlib
import os
import shutil
import stat
import sys
import time
from collections import defaultdict

# ----------------------------------------------------------------------
# Rules used by the cleanup advisor (easy to edit)
# ----------------------------------------------------------------------
CATEGORIES = {
    "Images": {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".svg", ".webp"},
    "Videos": {".mp4", ".mkv", ".avi", ".mov", ".wmv"},
    "Audio": {".mp3", ".wav", ".flac", ".aac", ".m4a"},
    "Documents": {".pdf", ".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx", ".txt"},
    "Archives": {".zip", ".rar", ".7z", ".tar", ".gz", ".iso"},
    "Code": {".py", ".java", ".c", ".cpp", ".h", ".js", ".html", ".css"},
}

TEMP_EXTENSIONS = {".tmp", ".temp", ".bak", ".old", ".log", ".swp", ".dmp"}
TEMP_NAMES = {"thumbs.db", ".ds_store", "desktop.ini"}
JUNK_FOLDERS = {"__pycache__", "node_modules", ".cache", ".pytest_cache", ".gradle"}
MIN_DUPLICATE_SIZE = 1 * 1024 * 1024  # only look for duplicates of files >= 1 MB


# ----------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------
def human(size):
    """Turn a byte count into a readable string, e.g. 1536 -> '1.5 KB'."""
    units = ["B", "KB", "MB", "GB", "TB"]
    i = 0
    size = float(size)
    while size >= 1024 and i < len(units) - 1:
        size /= 1024
        i += 1
    return f"{size:.0f} {units[i]}" if i == 0 else f"{size:.1f} {units[i]}"


def category_of(path):
    ext = os.path.splitext(path)[1].lower()
    for category, extensions in CATEGORIES.items():
        if ext in extensions:
            return category
    return "Other"


def junk_folder_of(path, root):
    """If the file sits inside a cache-like folder, return that folder's path."""
    rel = os.path.relpath(os.path.dirname(path), root)
    if rel == ".":
        return None
    parts = rel.split(os.sep)
    for i, part in enumerate(parts):
        if part in JUNK_FOLDERS:
            return os.path.join(root, *parts[: i + 1])
    return None


def banner(title):
    print()
    print("=" * 64)
    print(title)
    print("=" * 64)


# ----------------------------------------------------------------------
# Step 1: scan the directory tree
# ----------------------------------------------------------------------
def add_to_parents(folder_sizes, root, path, size):
    """Add a file's size to its folder and every parent folder up to root."""
    folder = os.path.dirname(path)
    while True:
        folder_sizes[folder] += size
        if folder == root:
            break
        parent = os.path.dirname(folder)
        if parent == folder:  # reached the top of the filesystem
            break
        folder = parent


def scan(root):
    """Walk the tree and collect metadata (size, last-modified) of regular files."""
    files = []
    folder_sizes = defaultdict(int)
    seen_inodes = set()
    errors = []

    # os.walk does not follow symlinks by default, so we cannot loop forever.
    for dirpath, _dirs, filenames in os.walk(root, onerror=errors.append):
        for name in filenames:
            path = os.path.join(dirpath, name)
            try:
                st = os.lstat(path)  # lstat = metadata of the link itself
            except OSError:
                errors.append(path)
                continue

            if not stat.S_ISREG(st.st_mode):  # skip symlinks, sockets, devices
                continue

            # Hard links: two names can point to the same inode (same data on
            # disk). Count each inode only once, otherwise we would overcount.
            if st.st_ino:
                key = (st.st_dev, st.st_ino)
                if key in seen_inodes:
                    continue
                seen_inodes.add(key)

            files.append({"path": path, "size": st.st_size, "mtime": st.st_mtime})
            add_to_parents(folder_sizes, root, path, st.st_size)

    return files, folder_sizes, len(errors)


# ----------------------------------------------------------------------
# Step 2: reports
# ----------------------------------------------------------------------
def show_disk_overview(root):
    usage = shutil.disk_usage(root)  # asks the OS about the whole partition
    pct = usage.used / usage.total * 100
    filled = int(pct / 5)
    bar = "#" * filled + "-" * (20 - filled)
    banner("1. DISK OVERVIEW (partition that holds this folder)")
    print(f"  Total: {human(usage.total)}   Used: {human(usage.used)}   Free: {human(usage.free)}")
    print(f"  [{bar}] {pct:.1f}% used")
    if pct >= 90:
        print("  WARNING: the disk is almost full - cleanup is recommended!")
    elif pct >= 75:
        print("  Note: the disk is getting full. Consider cleaning up soon.")
    else:
        print("  The disk has plenty of free space.")


def show_type_breakdown(files, total):
    stats = defaultdict(lambda: [0, 0])  # category -> [count, bytes]
    for f in files:
        entry = stats[category_of(f["path"])]
        entry[0] += 1
        entry[1] += f["size"]

    banner("2. SPACE BY FILE TYPE")
    for category, (count, size) in sorted(stats.items(), key=lambda x: x[1][1], reverse=True):
        pct = size / total * 100 if total else 0
        bar = "#" * int(pct / 5)
        print(f"  {category:<10} {count:>6} files  {human(size):>10}  {pct:5.1f}%  {bar}")


def show_top_folders(folder_sizes, root, total, top):
    banner(f"3. TOP {top} LARGEST FOLDERS")
    folders = [(p, s) for p, s in folder_sizes.items() if p != root]
    folders.sort(key=lambda x: x[1], reverse=True)
    if not folders:
        print("  (no sub-folders)")
    for path, size in folders[:top]:
        pct = size / total * 100 if total else 0
        print(f"  {human(size):>10}  {pct:5.1f}%  {os.path.relpath(path, root)}")


def show_top_files(files, root, top):
    banner(f"4. TOP {top} LARGEST FILES")
    for f in sorted(files, key=lambda f: f["size"], reverse=True)[:top]:
        print(f"  {human(f['size']):>10}  {os.path.relpath(f['path'], root)}")


# ----------------------------------------------------------------------
# Step 3: the cleanup advisor
# ----------------------------------------------------------------------
def file_hash(path, chunk=1024 * 1024):
    """SHA-256 of a file, read in 1 MB pieces so big files don't fill RAM."""
    h = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            while True:
                block = f.read(chunk)
                if not block:
                    break
                h.update(block)
    except OSError:
        return None
    return h.hexdigest()


def find_duplicates(files):
    """Two-stage search: group by size (cheap), then compare hashes (costly)."""
    by_size = defaultdict(list)
    for f in files:
        if f["size"] >= MIN_DUPLICATE_SIZE:
            by_size[f["size"]].append(f["path"])

    groups = []
    for size, paths in by_size.items():
        if len(paths) < 2:  # a unique size can't have a duplicate -> no hashing
            continue
        by_hash = defaultdict(list)
        for p in paths:
            digest = file_hash(p)
            if digest:
                by_hash[digest].append(p)
        for same in by_hash.values():
            if len(same) > 1:
                groups.append((size, same))
    return groups


def build_advice(files, root, large_mb, old_days):
    old_limit = time.time() - old_days * 86400
    large_bytes = large_mb * 1024 * 1024
    rel = lambda p: os.path.relpath(p, root)

    junk_folders = defaultdict(int)
    temp, empty, remaining = [], [], []

    # Each file is placed in at most ONE category, so totals never overlap.
    for f in files:
        name = os.path.basename(f["path"]).lower()
        ext = os.path.splitext(name)[1]
        junk = junk_folder_of(f["path"], root)
        if junk:
            junk_folders[junk] += f["size"]
        elif f["size"] == 0:
            empty.append(f)
        elif ext in TEMP_EXTENSIONS or name in TEMP_NAMES or name.endswith("~"):
            temp.append(f)
        else:
            remaining.append(f)

    dup_groups = find_duplicates(remaining)
    in_dups = {p for _size, paths in dup_groups for p in paths}
    large_old = [f for f in remaining
                 if f["path"] not in in_dups
                 and f["size"] >= large_bytes and f["mtime"] < old_limit]

    entries = []

    if junk_folders:
        items = sorted(junk_folders.items(), key=lambda x: x[1], reverse=True)
        entries.append({
            "risk": "SAFE", "title": "Cache / build folders",
            "why": "Tools (Python, Node, browsers) recreate these automatically.",
            "count": len(items), "reclaim": sum(s for _, s in items),
            "examples": [(s, rel(p)) for p, s in items],
        })

    if temp:
        temp.sort(key=lambda f: f["size"], reverse=True)
        entries.append({
            "risk": "SAFE", "title": "Temporary, backup and log files",
            "why": "Extensions like .tmp .bak .log are normally leftovers.",
            "count": len(temp), "reclaim": sum(f["size"] for f in temp),
            "examples": [(f["size"], rel(f["path"])) for f in temp],
        })

    if empty:
        entries.append({
            "risk": "SAFE", "title": "Empty (0-byte) files",
            "why": "They free no space but still use a file-system entry (inode).",
            "count": len(empty), "reclaim": 0,
            "examples": [(0, rel(f["path"])) for f in empty],
        })

    if dup_groups:
        dup_groups.sort(key=lambda g: g[0] * (len(g[1]) - 1), reverse=True)
        examples = []
        for size, paths in dup_groups:
            wasted = size * (len(paths) - 1)
            text = f"{len(paths)} identical copies:"
            for p in paths:
                text += "\n                       = " + rel(p)
            examples.append((wasted, text))
        entries.append({
            "risk": "REVIEW", "title": "Duplicate files (>= 1 MB)",
            "why": "Same content (same SHA-256 hash). Keep one copy, remove the rest.",
            "count": len(dup_groups),
            "reclaim": sum(s * (len(p) - 1) for s, p in dup_groups),
            "examples": examples,
        })

    if large_old:
        large_old.sort(key=lambda f: f["size"], reverse=True)
        entries.append({
            "risk": "REVIEW",
            "title": f"Large files (>= {large_mb} MB) not modified for {old_days}+ days",
            "why": "Big and untouched for a long time: archive or move to external storage.",
            "count": len(large_old), "reclaim": sum(f["size"] for f in large_old),
            "examples": [(f["size"], rel(f["path"])) for f in large_old],
        })

    return entries


def show_advice(entries, limit=5):
    banner("5. CLEANUP ADVISOR")
    if not entries:
        print("  Nothing to clean up - this folder looks tidy!")
        return
    total = 0
    for e in entries:
        print(f"\n  [{e['risk']}] {e['title']}")
        print(f"      Found: {e['count']}   Can free: {human(e['reclaim'])}")
        print(f"      Why:   {e['why']}")
        for size, text in e["examples"][:limit]:
            print(f"      - {human(size):>9}  {text}")
        if len(e["examples"]) > limit:
            print(f"      ... and {len(e['examples']) - limit} more")
        total += e["reclaim"]
    print()
    print(f"  Potentially reclaimable space: {human(total)}")
    print("  SAFE = low risk, REVIEW = check it yourself first.")
    print("  This tool only gives advice - it never deletes anything.")


# ----------------------------------------------------------------------
# Main program
# ----------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Disk Space Analyzer & Cleanup Advisor")
    parser.add_argument("path", nargs="?", default=".", help="folder to analyze (default: current folder)")
    parser.add_argument("--top", type=int, default=10, help="rows in the 'largest' lists (default 10)")
    parser.add_argument("--large-mb", type=int, default=100, help="size that counts as a large file (default 100)")
    parser.add_argument("--old-days", type=int, default=180, help="days without modification that count as old (default 180)")
    args = parser.parse_args()

    root = os.path.abspath(args.path)
    if not os.path.isdir(root):
        print(f"Error: '{args.path}' is not a folder.")
        sys.exit(1)

    print(f"Scanning {root} ... (big folders can take a while)")
    start = time.time()
    files, folder_sizes, errors = scan(root)
    elapsed = time.time() - start
    total = sum(f["size"] for f in files)

    banner("DISK SPACE ANALYZER & CLEANUP ADVISOR")
    print(f"  Folder scanned : {root}")
    print(f"  Files found    : {len(files)}")
    print(f"  Total size     : {human(total)}")
    print(f"  Scan time      : {elapsed:.2f} s")
    if errors:
        print(f"  Skipped        : {errors} item(s) (permission denied / unreadable)")

    show_disk_overview(root)
    show_type_breakdown(files, total)
    show_top_folders(folder_sizes, root, total, args.top)
    show_top_files(files, root, args.top)
    show_advice(build_advice(files, root, args.large_mb, args.old_days))


if __name__ == "__main__":
    main()
