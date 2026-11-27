import hashlib                       # fingerprint of file contents (finds duplicates)
import os                            # OS interface: walk folders, read file metadata
import shutil                        # disk_usage(): total / used / free space of the disk
import stat                          # tells what kind of file it is (regular, link, ...)
import sys                           # command-line arguments
import time                          # current time (to find old files)
from collections import defaultdict  # dict that creates missing entries by itself

# SETTINGS - the rules used by the advisor (we can edit freely)
MB = 1024 * 1024
LARGE_MB = 100                                          # a file this big is "large"
OLD_DAYS = 180                                          # "old" = not modified for this long
TEMP_EXT = {".tmp", ".bak", ".log", ".old", ".swp"}     # leftover files
JUNK_DIRS = {"__pycache__", "node_modules", ".cache"}   # folders programs recreate
TYPES = {                                               # file type -> extensions
    "Images":    {".jpg", ".jpeg", ".png", ".gif"},
    "Videos":    {".mp4", ".mkv", ".avi"},
    "Documents": {".pdf", ".doc", ".docx", ".ppt", ".pptx", ".txt"},
    "Code":      {".py", ".java", ".c", ".cpp", ".js", ".html"},
}


def human(n):
    """Turn bytes into readable text, e.g. 1536 -> '1.5 KB'."""
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


# STEP 1: SCAN - walk the folder tree and collect file metadata

def scan(root):
    """Return a list of (path, size, last_modified) for every regular file."""
    files = []
    seen = set()                                  # inodes already counted

    for folder, _, names in os.walk(root):        # visits every sub-folder
        for name in names:
            path = os.path.join(folder, name)
            try:
                info = os.lstat(path)             # metadata: size, time, inode
            except OSError:                       # OS denied access -> skip it
                continue

            if not stat.S_ISREG(info.st_mode):    # only regular files (skip links, devices)
                continue

            # Hard links = two names for the SAME data. Count each inode once.
            if info.st_ino:                       # (inode 0 means "not supported")
                key = (info.st_dev, info.st_ino)  # unique ID of the file's data
                if key in seen:
                    continue
                seen.add(key)

            files.append((path, info.st_size, info.st_mtime))
    return files


# STEP 2: REPORT - where is the space going?

def show_disk(root):
    """Ask the OS how full the whole disk (partition) is."""
    d = shutil.disk_usage(root)
    print(f"Disk : {human(d.used)} used of {human(d.total)} ({d.used / d.total:.0%}), "
          f"{human(d.free)} free")
    if d.used / d.total > 0.9:
        print("       WARNING: disk is almost full!")


def show_types(files, total):
    """Add up the size of each file type."""
    sizes = defaultdict(int)
    for path, size, _ in files:
        ext = os.path.splitext(path)[1].lower()
        kind = next((k for k, exts in TYPES.items() if ext in exts), "Other")
        sizes[kind] += size

    print("\n== SPACE BY FILE TYPE ==")
    for kind, size in sorted(sizes.items(), key=lambda x: -x[1]):
        print(f"  {kind:<10} {human(size):>10}  {size / (total or 1):5.1%}")


def list_files(items, root, n=5):
    """Print the n biggest (path, size) items, then '... and X more'."""
    for path, size in items[:n]:
        print(f"    {human(size):>10}  {os.path.relpath(path, root)}")
    if len(items) > n:
        print(f"    ... and {len(items) - n} more")


# STEP 3: ADVISE - what can be cleaned up?

def file_hash(path):
    """SHA-256 fingerprint of a file. Same fingerprint = same content."""
    h = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            for block in iter(lambda: f.read(MB), b""):   # read 1 MB at a time (saves RAM)
                h.update(block)
    except OSError:
        return None
    return h.hexdigest()


def advise(files, root):
    rel = lambda p: os.path.relpath(p, root)


    junk, rest = [], []
    for path, size, mtime in files:
        in_junk_dir = any(p in JUNK_DIRS for p in rel(path).split(os.sep)[:-1])
        if in_junk_dir or os.path.splitext(path)[1].lower() in TEMP_EXT:
            junk.append((path, size))
        else:
            rest.append((path, size, mtime))

    by_size = defaultdict(list)
    for path, size, _ in rest:
        if size >= MB:                            # ignore small files
            by_size[size].append(path)

    dupes = []                                    # list of (size, [identical paths])
    for size, paths in by_size.items():
        if len(paths) < 2:                        # unique size -> cannot be a duplicate
            continue
        by_hash = defaultdict(list)
        for p in paths:
            digest = file_hash(p)
            if digest:
                by_hash[digest].append(p)
        dupes += [(size, group) for group in by_hash.values() if len(group) > 1]

    # (c) Large files nobody has touched for a long time
    in_dupes = {p for _, group in dupes for p in group}
    old_limit = time.time() - OLD_DAYS * 86400
    big_old = [(p, s) for p, s, m in rest
               if s >= LARGE_MB * MB and m < old_limit and p not in in_dupes]

    # ---- print the advice ----
    print("\n== CLEANUP ADVICE ==")
    if not (junk or dupes or big_old):
        print("  Nothing to clean - this folder looks tidy!")
        return

    freed = 0
    if junk:
        size = sum(s for _, s in junk)
        freed += size
        print(f"\n  [SAFE] Temp / cache files: {len(junk)} files, frees {human(size)}")
        list_files(sorted(junk, key=lambda x: -x[1]), root)

    if dupes:
        size = sum(s * (len(g) - 1) for s, g in dupes)    # keep 1 copy, delete the rest
        freed += size
        print(f"\n  [REVIEW] Duplicate files: {len(dupes)} set(s), frees {human(size)}")
        for s, group in sorted(dupes, reverse=True)[:5]:
            print(f"    {len(group)} copies of {human(s)}:")
            for p in group:
                print(f"        {rel(p)}")

    if big_old:
        size = sum(s for _, s in big_old)
        freed += size
        print(f"\n  [REVIEW] Large files (>{LARGE_MB} MB) unused for {OLD_DAYS}+ days: "
              f"{len(big_old)} file(s), frees {human(size)}")
        list_files(sorted(big_old, key=lambda x: -x[1]), root)

    print(f"\n  Total that could be freed: {human(freed)}")
    print("  SAFE = low risk.  REVIEW = check it yourself first.")


# MAIN - run the three steps in order

def main():
    root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
    if not os.path.isdir(root):
        sys.exit(f"Error: '{root}' is not a folder.")

    files = scan(root)                            # step 1
    total = sum(size for _, size, _ in files)

    print(f"Folder: {root}")
    print(f"Files : {len(files)}   Total size: {human(total)}")
    show_disk(root)                               # step 2
    show_types(files, total)

    print("\n== TOP 5 LARGEST FILES ==")
    biggest = sorted([(p, s) for p, s, _ in files], key=lambda x: -x[1])[:5]
    list_files(biggest, root)

    advise(files, root)                           # step 3


if __name__ == "__main__":
    main()
    