"""Queue for the one GPU, first come first served. Usage: uv run python gpu.py -- <command ...>

Each waiting job holds a locked, numbered ticket; a ticket nobody holds is a dead job and is removed.
The byte lock on gpu.lock is what really guarantees one job at a time.
"""
import msvcrt, os, subprocess, sys, time
from pathlib import Path

BUILD = Path(__file__).parent / "build"
QUEUE = BUILD / "gpu-queue"


def try_lock(f) -> bool:
    try:
        f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1); return True
    except OSError:
        return False


def unlock(f) -> None:
    f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def first_in_line(mine: Path) -> bool:
    for t in sorted(QUEUE.glob("*.ticket")):
        if t.name >= mine.name:
            return True
        try:
            with open(t, "r+") as f:
                if not try_lock(f):
                    return False  # someone alive is ahead
                unlock(f)
            t.unlink()
        except OSError:
            return False  # just being taken or removed: look again
    return True


def main() -> int:
    cmd = sys.argv[sys.argv.index("--") + 1:]
    QUEUE.mkdir(parents=True, exist_ok=True)
    mine = QUEUE / f"{time.time_ns():020d}-{os.getpid()}.ticket"
    t0 = time.time()
    with open(mine, "w+") as ticket, open(BUILD / "gpu.lock", "a+") as gpu:
        ticket.write(" "); ticket.flush()
        while not try_lock(ticket):  # another job may be peeking at it
            time.sleep(0.02)
        while not (first_in_line(mine) and try_lock(gpu)):
            time.sleep(0.25)
        unlock(ticket); ticket.close()
        for _ in range(20):
            try:
                mine.unlink(missing_ok=True); break
            except OSError:  # being peeked at; if it stays behind, the next job removes it
                time.sleep(0.05)
        if time.time() - t0 > 1:
            print(f"[gpu] waited {time.time() - t0:.0f}s", flush=True)
        try:
            return subprocess.call(cmd)
        finally:
            unlock(gpu)


if __name__ == "__main__":
    sys.exit(main())
