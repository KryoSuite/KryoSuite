# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# sizes.py - the one way KryoSuite counts memory and files, as Windows does: 1 GB = 1,024 x 1,024 x 1,024 bytes. So a number here is the number in File Explorer and Task Manager.
# Every text with GB or MB comes from here (pages: web/sizes.js, the same rules). Limits and comparisons stay in bytes. cycle test: sizes_test.py fails when new code divides by itself.
KB, MB, GB, TB = 1024, 1024 ** 2, 1024 ** 3, 1024 ** 4


def said(n):
    """Bytes as a person reads them: 1.04 GB, 12.6 GB, 811 MB, 23 KB."""
    n = max(0, n or 0)
    if n >= 999.95 * GB:
        return "%.2f TB" % (n / TB)
    if n >= 1023.5 * MB:
        return ("%.2f GB" if n < 9.995 * GB else "%.1f GB") % (n / GB)
    if n >= 1023.5 * KB:
        return "%d MB" % max(1, int(n / MB + .5))
    return "%d KB" % max(1, int(n / KB + .5)) if n else "0 KB"


def said_mb(mb):
    """The same for a number of MB (graphics cards and normal memory are measured in those)."""
    return said((mb or 0) * MB)


def whole(mb):
    """How big a card or the PC's memory is, as it stands on the box: 16 GB."""
    return "%d GB" % int((mb or 0) / 1024 + .5)


def gb(n):
    """Bytes as a plain number of GB, for lists the pages write themselves."""
    return round((n or 0) / GB, 2)


def pace(n):
    """Bytes a second."""
    return "%.1f MB/s" % (n / MB) if n < 9.95 * MB else "%d MB/s" % int(n / MB + .5)
