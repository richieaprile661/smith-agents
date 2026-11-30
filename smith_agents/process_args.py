"""A process's command line, read through psutil.

psutil 7.2.2 (the newest release) has a fault on macOS: when a process exits
while its arguments are being read, the C reader records "permission denied"
but still returns a result, and Python raises that as SystemError, which no
psutil.Error handler catches. Read arguments through here so the caller gets
the error psutil meant to raise.
"""


def cmdline(process):
    import psutil
    try:
        return process.cmdline()
    except SystemError as error:
        if isinstance(error.__cause__, PermissionError):
            raise psutil.AccessDenied(process.pid) from error
        raise
