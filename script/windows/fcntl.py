"""Stand-in for the Unix-only fcntl module, so the tests import on Windows."""

LOCK_EX = 2
LOCK_NB = 4
LOCK_UN = 8


def flock(fd: int, operation: int) -> None:
    """Do nothing."""
