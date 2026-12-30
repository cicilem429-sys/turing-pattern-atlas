"""Submit independent sessions concurrently. No parameters or optimization routines here."""

import sys
from concurrent.futures import ProcessPoolExecutor

from phase3.live import send

if __name__ == "__main__":
    mode, *names = sys.argv[1:]
    with ProcessPoolExecutor(max_workers=4) as pool:
        tasks = [pool.submit(send, name, mode) for name in names]
        for task in tasks:
            task.result()
