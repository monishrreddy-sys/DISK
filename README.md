# Disk Space Analyzer & Cleanup Advisor

**Subject:** Operating Systems (mini project)
**Language:** Python 3.6+ (standard library only, nothing to install)

## 1. What is this project?

A command-line tool that **scans a folder, shows where your disk space is going, and then advises what you can clean up**.

It answers questions such as:

- How full is my disk?
- Which file types, folders and files take the most space?
- Which files are safe to delete (temp files, caches)?
- Which files are duplicates, and how much space would removing the extra copies free?
- Which huge files have not been touched for months?

> The tool is **read-only**. It only reports and advises. It never deletes or modifies anything, so it is safe to run on any folder.

## 2. Files in this project

| File | Purpose |
|------|---------|
| `disk_analyzer.py` | The main program |
| `make_demo.py` | Creates a messy `demo_folder` so you can demonstrate the tool safely |
| `README.md` | This document |

## 3. How to run

**Step 1 - check Python is installed**

```
python --version        (Windows)
python3 --version       (Linux / macOS)
```

You need version 3.6 or newer. Get it from https://www.python.org if missing.

**Step 2 - open a terminal in the project folder** (the folder that contains `disk_analyzer.py`).

**Step 3 - try the demo (recommended for your presentation)**

```
python make_demo.py
python disk_analyzer.py demo_folder
```

(Use `python3` instead of `python` on Linux / macOS.)

**Step 4 - analyze a real folder**

```
python disk_analyzer.py "C:\Users\YourName\Downloads"     (Windows)
python3 disk_analyzer.py ~/Downloads                      (Linux / macOS)
```

Start with a small folder such as Downloads or Documents. Scanning a whole drive works too but can take a while.

### Options

| Option | Meaning | Default |
|--------|---------|---------|
| `path` | Folder to analyze | current folder |
| `--top N` | How many rows to show in the "largest" lists | 10 |
| `--large-mb N` | Files this big (in MB) count as "large" | 100 |
| `--old-days N` | Files not modified for this many days count as "old" | 180 |

Example: `python disk_analyzer.py ~/Downloads --large-mb 50 --old-days 90 --top 15`

## 4. What the output looks like

The report has five sections:

1. **Disk overview** - total / used / free space of the partition, with a bar and a warning when it is nearly full.
2. **Space by file type** - Images, Videos, Audio, Documents, Archives, Code, Other.
3. **Largest folders**
4. **Largest files**
5. **Cleanup advisor** - recommendations with a risk label:
   - `SAFE` - low risk (cache folders, temp/backup/log files, empty files)
   - `REVIEW` - check it yourself first (duplicate files, large old files)

Sample (from the demo folder):

```
5. CLEANUP ADVISOR

  [SAFE] Cache / build folders
      Found: 2   Can free: 3.2 MB
      Why:   Tools (Python, Node, browsers) recreate these automatically.
      -    3.0 MB  project/node_modules
      -  200.0 KB  project/__pycache__

  [REVIEW] Duplicate files (>= 1 MB)
      Found: 1   Can free: 4.0 MB
      Why:   Same content (same SHA-256 hash). Keep one copy, remove the rest.
      -    4.0 MB  3 identical copies:
                       = downloads/holiday_copy.jpg
                       = backup/holiday (1).jpg
                       = photos/holiday.jpg

  [REVIEW] Large files (>= 100 MB) not modified for 180+ days
      Found: 1   Can free: 110.0 MB
      -  110.0 MB  videos/old_lecture.mp4

  Potentially reclaimable space: 118.8 MB
```

## 5. How it works (algorithm)

1. **Scan** - `os.walk()` visits every directory. For each file, `os.lstat()` reads its metadata (size, last-modified time, inode).
2. **Aggregate** - each file's size is added to its own folder and to all parent folders, giving the total size of every folder.
3. **Classify** - files are grouped by extension into types.
4. **Advise** - each file is put into at most one cleanup category (so the totals never overlap):
   cache folders -> empty files -> temp/backup/log files -> duplicates -> large old files.
5. **Find duplicates** in two stages: group files by size first (cheap), then compute a SHA-256 hash only for files that share a size (expensive). Same hash = same content.

## 6. Operating System concepts demonstrated

| Concept | Where it appears in the project |
|---------|----------------------------------|
| **File system & directory tree** | `os.walk()` traverses the hierarchy of directories |
| **File metadata / inode** | `os.lstat()` gives size, modification time, inode number and device |
| **Hard links** | Two names can share one inode (same data on disk). The program tracks `(device, inode)` so shared data is counted only once |
| **Symbolic links** | Symlinks are not followed (`lstat`, `follow_links` off), which avoids infinite loops such as a link that points to its own parent |
| **Disk partition usage** | `shutil.disk_usage()` asks the OS for total / used / free space of the partition |
| **Permissions & error handling** | Folders that the OS denies access to are skipped and counted instead of crashing the program |
| **Buffered I/O** | Files are hashed in 1 MB chunks, so a multi-GB file does not need multi-GB of RAM |
| **Timestamps** | "Old" files are detected with the modification time (`mtime`). Access time is not used because many systems turn it off or update it lazily to save disk writes |
| **Empty files & inodes** | A 0-byte file frees no space when deleted but still occupies a file-system entry |

## 7. Limitations

- Sizes are the **logical file size**. The real space used on disk is a bit larger because file systems allocate whole blocks (for example 4 KB). Even a 1-byte file uses one block.
- Duplicate detection only checks files of 1 MB or more, to stay fast.
- Rules are based on file names and extensions, so they are a **guide**, not a guarantee. That is why risky categories are marked `REVIEW`.
- The tool does not delete anything. Deleting is left to the user on purpose.