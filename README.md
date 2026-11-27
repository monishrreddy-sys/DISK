# Disk Space Analyzer and Cleanup Advisor

A Python-based Operating Systems project that analyzes disk usage, identifies storage consumption patterns, detects duplicate files, and provides recommendations for freeing up disk space.

## 1. Project Overview

Disk Space Analyzer is a utility designed to help users understand how storage is being consumed within a directory.

It recursively scans directories, collects file metadata, categorizes files, identifies large and duplicate files, and suggests potential cleanup opportunities.

The project focuses on applying Operating Systems concepts such as file systems, file metadata, inodes, directory traversal, and disk space management.

## 2. Features

- **Directory Scanning:** Recursively scans directories and their subdirectories.
- **Disk Usage Report:** Displays total, used, and available disk space.
- **File Categorization:** Groups files into Images, Videos, Documents, Code, and Other.
- **Largest Files:** Identifies and displays the five largest files.
- **Duplicate Detection:** Uses SHA-256 hashing to identify files with identical contents.
- **Temporary File Detection:** Identifies temporary files and commonly recreated cache directories.
- **Old File Detection:** Identifies large files that have not been modified for more than 180 days.
- **Cleanup Recommendations:** Estimates the amount of storage that could potentially be recovered.

## 3. Technologies Used

| Technology | Purpose |
|---|---|
| Python 3 | Core programming language |
| os | Directory traversal and file system interaction |
| shutil | Disk usage information |
| stat | File type identification |
| hashlib | SHA-256 file hashing |
| time | File modification time analysis |
| collections | Efficient grouping using defaultdict |

No external Python packages are required.

## 4. Project Structure

```text
Disk-Space-Analyzer/
│
├── test1.py          # Main disk analyzer
├── make_demo.py      # Generates sample files for testing
├── demo_folder/      # Generated demo directory
└── README.md
```

## 5. How It Works

The analyzer operates in three main stages:

### Stage 1: Scan

- Traverses the selected directory using `os.walk()`.
- Collects file metadata using `os.lstat()`.
- Identifies regular files.
- Uses device IDs and inode numbers to avoid counting hard-linked files multiple times.

### Stage 2: Report

- Retrieves disk usage information.
- Calculates storage consumption by file category.
- Displays the five largest files.

### Stage 3: Cleanup Advice

- Identifies temporary files and cache directories.
- Detects duplicate files using SHA-256 hashes.
- Identifies large files that have not been modified for 180 days.
- Calculates the estimated recoverable storage.

**Note:** The application provides recommendations only. It does not automatically delete files.

## 6. How to Run

### Prerequisites

- Python 3 installed.
- Git (optional, for cloning the repository).

### Step 1: Clone the repository

```bash
git clone <repository-url>
cd Disk-Space-Analyzer
```

### Step 2: Generate demo data

```bash
python make_demo.py
```

This creates a `demo_folder` containing sample files, duplicate images, temporary files, cache directories, and a large old video.

### Step 3: Run the analyzer

```bash
python test1.py demo_folder
```

To analyze another directory:

```bash
python test1.py "path/to/your/folder"
```

If no directory is specified, the program scans the current working directory.

## 7. Sample Testing Scenarios

The demo generator creates different scenarios to test the analyzer:

| Test scenario | Expected behaviour |
|---|---|
| Identical photographs | Detects duplicate files |
| Large old video | Recommends reviewing the file |
| `.tmp` and `.log` files | Identifies potential temporary files |
| `__pycache__` directory | Identifies cache files |
| `node_modules` directory | Identifies potentially removable dependencies |
| Normal documents | Includes them in storage reports |

## 8. Operating Systems Concepts Applied

This project demonstrates the practical application of:

1. **File Systems:** Understanding directory structures and file organization.
2. **Directory Traversal:** Recursively accessing files and subdirectories.
3. **File Metadata:** Retrieving file size, modification time, and other attributes.
4. **Inodes:** Identifying files at the filesystem level and handling hard links.
5. **Disk Space Management:** Understanding total, used, and available storage.
6. **File Handling:** Reading files in binary mode and processing their contents.
7. **File Timestamps:** Using modification times to identify older files.

## 9. Limitations

- File categories are based on predefined extensions.
- Only regular files are included in the scan.
- Duplicate detection uses SHA-256 hashing and considers files of at least 1 MB.
- Cleanup recommendations are rule-based.
- Actual recoverable disk space may differ from the estimated value due to filesystem allocation, sparse files, and hard links.
- The analyzer does not automatically delete files.

## 10. Future Enhancements

- Graphical user interface for better visualization.
- Interactive storage usage charts.
- Configurable cleanup rules.
- More comprehensive file type classification.
- Safe cleanup functionality with user confirmation.
- Improved scanning performance for large directories.

## 11. Project Objective

The primary objective is to demonstrate how Operating Systems interact with files, directories, metadata, and storage resources through a practical Python application.

---

**Academic Project:** Operating Systems  
**Project Title:** Disk Space Analyzer and Cleanup Advisor  
**Language:** Python 3