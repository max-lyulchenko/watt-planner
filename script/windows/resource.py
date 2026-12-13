"""Stand-in for the Unix-only resource module, so the tests import on Windows."""

RLIMIT_NOFILE = 7
RLIM_INFINITY = -1


def getrlimit(resource: int) -> tuple[int, int]:
    """Return no limit."""
    return (RLIM_INFINITY, RLIM_INFINITY)


def setrlimit(resource: int, limits: tuple[int, int]) -> None:
    """Do nothing."""
