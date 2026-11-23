"""
Creates a 'demo_folder' full of messy files (duplicates, temp files, cache
folders, one huge old video) so you can demo disk_analyzer.py safely.

Run:  python make_demo.py
Then: python disk_analyzer.py demo_folder
"""

import os
import time

BASE = "demo_folder"
MB = 1024 * 1024


def make(path, data=None, size=0, days_old=0):
    """Create a file with given bytes (data) or a given size (sparse where supported)."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        if data is not None:
            f.write(data)
        else:
            f.seek(size - 1)
            f.write(b"\0")
    if days_old:  # fake an old "last modified" date
        t = time.time() - days_old * 86400
        os.utime(path, (t, t))


photo = os.urandom(2 * MB)  # the same bytes saved in 3 places -> duplicates
make(f"{BASE}/photos/holiday.jpg", data=photo)
make(f"{BASE}/downloads/holiday_copy.jpg", data=photo)
make(f"{BASE}/backup/holiday (1).jpg", data=photo)

make(f"{BASE}/videos/old_lecture.mp4", size=90 * MB, days_old=400)  # big + old

make(f"{BASE}/docs/report.pdf", data=os.urandom(300 * 1024))
make(f"{BASE}/docs/report.bak", data=os.urandom(300 * 1024))
make(f"{BASE}/docs/notes.txt", data=b"Operating Systems notes\n")
make(f"{BASE}/docs/empty.txt", data=b"")

make(f"{BASE}/temp/setup.tmp", data=os.urandom(500 * 1024))
make(f"{BASE}/temp/app.log", data=os.urandom(800 * 1024))

make(f"{BASE}/project/main.py", data=b"print('hello')\n")
make(f"{BASE}/project/__pycache__/main.cpython-311.pyc", data=os.urandom(200 * 1024))
make(f"{BASE}/project/node_modules/lib/index.js", data=os.urandom(3 * MB))

print(f"Demo data created in '{BASE}'. Now run: python disk_analyzer.py {BASE}")
