# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""spans.py: how long something takes or took, in everyday words: under a minute in seconds, then minutes, hours and minutes, days, weeks. The same rules as KSTime in web/sizes.js. Exact times belong into logs."""


def _n(n, word): return "%d %s%s" % (n, word, "" if n == 1 else "s")


def said(s):
    s = max(0.0, float(s or 0))
    if s < 1: return "less than a second"
    if s < 59.5: return _n(round(s), "second")
    m = int(s / 60 + .5)
    if m < 60: return _n(m, "minute")
    if m < 600:
        m = int(m / 5 + .5) * 5
        return _n(m // 60, "hour") + (" and %d minutes" % (m % 60) if m % 60 else "")
    h = int(s / 3600 + .5)
    if h < 48: return _n(h, "hour")
    d = int(s / 86400 + .5)
    return _n(d, "day") if d < 21 else _n(int(d / 7 + .5), "week")


def about(s): return said(s) if float(s or 0) < 59.5 else "about " + said(s)


def ago(s): return "just now" if float(s or 0) < 59.5 else said(s) + " ago"
