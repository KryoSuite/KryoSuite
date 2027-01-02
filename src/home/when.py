# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Times in ordinary words (0.2.19): "every Monday at 9 look up ...", "remind me every morning at 8 to ...", in English and German -> what, and when.
Only reading and reckoning; nothing in here saves, sends or starts anything. Times are wall-clock times and are worked out anew each time, so summer and winter time need no care elsewhere."""
import calendar, datetime, re, winreg

NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20, "thirty": 30,
       "ein": 1, "eine": 1, "einer": 1, "einem": 1, "eins": 1, "zwei": 2, "drei": 3, "vier": 4, "fünf": 5, "sechs": 6, "sieben": 7, "acht": 8, "neun": 9, "zehn": 10, "elf": 11, "zwölf": 12, "fünfzehn": 15, "zwanzig": 20, "dreißig": 30, "a": 1, "an": 1}
N = r"(?:\d{1,3}|" + "|".join(sorted(NUM, key=len, reverse=True)) + ")"
DAYS = [r"mon(?:day)?|montag|mo", r"tue(?:s(?:day)?)?|dienstag|di", r"wed(?:nesday)?|mittwoch|mi", r"thu(?:r(?:s(?:day)?)?)?|donnerstag|do", r"fri(?:day)?|freitag|fr", r"sat(?:urday)?|samstag|sonnabend|sa", r"sun(?:day)?|sonntag|so"]
LONG = r"(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonnabend|sonntag)"
DAY = r"(?:%s|mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)" % LONG
DLIST = r"%s(?:e|en|s)?(?:(?:\s*,\s*|\s+(?:and|und|&|or|oder)\s+|\s*,\s*(?:and|und)\s+)%s(?:e|en|s)?)*" % (DAY, DAY)
MONTHS = [r"jan(?:uary|uar)?", r"feb(?:ruary|ruar)?", r"mar(?:ch)?|märz", r"apr(?:il)?", r"may|mai", r"june?|juni", r"july?|juli", r"aug(?:ust)?", r"sept?(?:ember)?", r"oct(?:ober)?|okt(?:ober)?", r"nov(?:ember)?", r"dec(?:ember)?|dez(?:ember)?"]
MONTH = "(?:" + "|".join(MONTHS) + ")"
ORD = {"first": 1, "second": 2, "third": 3, "fourth": 4, "last": -1, "ersten": 1, "erste": 1, "erster": 1, "zweiten": 2, "zweite": 2, "dritten": 3, "dritte": 3, "vierten": 4, "letzten": -1, "letzte": -1, "letzter": -1}
ORDW = "(?:" + "|".join(sorted(ORD, key=len, reverse=True)) + ")"
PART = {"morning": "m", "mornings": "m", "morgen": "m", "morgens": "m", "früh": "m", "vormittag": "m", "vormittags": "m", "afternoon": "a", "afternoons": "a", "nachmittag": "a", "nachmittags": "a", "evening": "e", "evenings": "e", "abend": "e", "abends": "e",
        "night": "n", "nights": "n", "nacht": "n", "nachts": "n", "noon": "d", "midday": "d", "lunchtime": "d", "mittag": "d", "mittags": "d"}
USUAL = {"m": "08:00", "d": "12:00", "a": "15:00", "e": "18:00", "n": "21:00"}
PARTW = "(?:" + "|".join(sorted(PART, key=len, reverse=True)) + ")"
OTHER = r"(?:other|second|2nd|zweiten?|zweites|zweiter|2\.)"
JED = r"(?:every|each|jede[nrsm]?)"
UNIT = r"(?:%s)" % "|".join([
    r"%s\s+single\s+day" % JED,
    r"%s\s+%s\s+(?:week|month|day|woche|monat|tag|%s)s?(?:\s+(?:on\s+|am\s+)?%s)?" % (JED, OTHER, DAY, DLIST),
    r"(?:every|alle|each)\s+%s\s+(?:minutes?|mins?|hours?|days?|weeks?|months?|minuten|stunden?|tagen?|wochen|monate)(?:\s+(?:on\s+|am\s+)%s)?" % (N, DLIST),
    r"(?:every|jede)\s+(?:half(?:\s+an)?\s+hour|halbe\s+stunde)", r"(?:every|each|jede)\s+(?:hour|stunde)", r"hourly|stündlich",
    r"%s\s+(?:day|tag)(?:\s+(?:except|außer)\s+(?:on\s+|am\s+)?(?:%s|weekends?|wochenende))?" % (JED, DLIST),
    r"%s\s+%s\s+%s" % (JED, DAY, PARTW), r"%s\s+%s" % (JED, PARTW), r"%s\s+%s(?:%s)" % (JED, LONG, "morgen|mittag|nachmittag|abend|vormittag"),
    r"%s\s+(?:weekday|workday|working\s+day|werktag|wochentag|arbeitstag)s?|(?:on\s+|an\s+|am\s+)?(?:weekdays|workdays|werktags|wochentags|werktagen|wochentagen)" % JED,
    r"%s\s+(?:weekend|wochenende)|(?:on|at|am)\s+(?:the\s+)?(?:weekends|wochenenden)" % JED,
    r"%s\s+%s\s+(?:%s)\s+(?:of|in)\s+(?:the|each|every)\s+month" % (r"(?:on\s+the|on|every|the)", ORDW, DAY), r"(?:am|jeden)\s+%s\s+%s\s+(?:im|des|jeden|eines\s+jeden)\s+monate?s?" % (ORDW, DAY),
    r"%s\s+%s(?:\s+(?:of|in)\s+(?:the|each|every)\s+month)?(?!\s*(?:morgen|abend))" % (JED, DLIST),
    r"(?:on\s+|am\s+|immer\s+)?%s(?:days?)?s(?:\s*(?:,|and|und|&)\s*(?:on\s+)?%ss)*" % (LONG, LONG),
    r"(?:(?:on\s+)?the\s+|on\s+|every\s+|am\s+|jeden\s+)?(?:\d{1,2}(?:st|nd|rd|th|\.)|(?:the\s+)?(?:first|last|ersten|letzten)(?:\s+(?:day|tag))?)(?:\s*(?:,|and|und|&)\s*(?:the\s+|am\s+)?\d{1,2}(?:st|nd|rd|th|\.))*\s+(?:of\s+|in\s+|im\s+|des\s+|jeden\s+|eines\s+)?(?:the\s+|each\s+|every\s+|jeden\s+)?(?:month|monate?s?)",
    r"(?:every|each|jeden)\s+(?:month|monat)(?:\s+(?:on\s+the|am)\s+(?:\d{1,2}(?:st|nd|rd|th|\.)?|last\s+day|first|last|letzten|ersten)(?:\s*(?:,|and|und|&)\s*(?:the\s+|am\s+)?\d{1,2}(?:st|nd|rd|th|\.))*)?",
    r"(?:on\s+the|am|every|jeden)\s+\d{1,2}(?:st|nd|rd|th|\.)(?:\s*(?:,|and|und|&)\s*(?:the\s+|am\s+)?\d{1,2}(?:st|nd|rd|th|\.))*(?!\s*(?:of\s+)?(?:%s(?![^\W\d_])|\d))" % MONTH,
    r"(?:every|each|jedes)\s+(?:year|jahr)\s+(?:on\s+|am\s+)?(?:the\s+)?(?:\d{1,2}(?:st|nd|rd|th|\.)?\s*(?:of\s+)?%s|%s\s+(?:the\s+)?\d{1,2}(?:st|nd|rd|th)?|\d{1,2}(?:\.\s?|/)\d{1,2}(?:\.|(?![\d:.])))" % (MONTH, MONTH),
    r"(?:every|each|jede)\s+(?:week|woche)(?:\s+(?:on\s+|am\s+)%s)?" % DLIST,
    r"daily|weekly|monthly|täglich|wöchentlich|monatlich"])
CLOCK = r"(?:%s)" % "|".join([
    r"(?:half\s+past|quarter\s+past|quarter\s+to|viertel\s+nach|viertel\s+vor|dreiviertel|halb)\s+%s(?:\s*(?:am|pm|a\.m\.|p\.m\.))?" % N,
    r"\d{1,2}[:.]\d{2}(?:\s*(?:am|pm|a\.m\.|p\.m\.|uhr|h))?(?!\d|\.\d|\.\s*(?:$|\S+\s+uhr))", r"\d{1,2}\s*(?:am|pm|a\.m\.|p\.m\.)(?![\w])", r"%s\s*uhr(?:\s+\d{2}\b)?" % N, r"%s\s*o['’]?\s?clock" % N, r"(?:noon|midday|midnight|mitternacht|mittags?)"])
AT = r"(?:(?:at|um|gegen|ab|from|around|by)\s+(?:%s|%s)(?![\w%%€$]|[/-]\d|\.?\s*(?:of\s+)?%s(?![^\W\d_]))|%s)" % (CLOCK, N, MONTH, CLOCK)
AFTER = r"(?:\s*(?:,|and|und|&)\s*(?:at\s+|um\s+)?(?:%s|\d{1,2}(?![\w.%%€$:])))*" % CLOCK      # "at 8 and 6pm"
NAMED = r"(?:\d{1,2}(?:st|nd|rd|th|\.)?\s*(?:of\s+)?%s(?![^\W\d_])\.?|%s\.?\s+(?:the\s+)?\d{1,2}(?:st|nd|rd|th)?(?![\d:]|\s*(?:am|pm|uhr)\b))(?:,?\s+20\d\d(?!\d))?" % (MONTH, MONTH)
ISO, THREE = r"20\d\d(?:-\d{1,2}-|/\d{1,2}/|\.\d{1,2}\.)\d{1,2}", r"\d{1,2}(?:-\d{1,2}-|/\d{1,2}/|\.\s?\d{1,2}\.\s?)20\d\d"
SHORT, ODD = r"\d{1,2}(?:-\d{1,2}-|/\d{1,2}/|\.\s?\d{1,2}\.\s?)\d\d", r"\d{1,4}(?:/\d{1,4}/|-\d{1,4}-|\.\d{1,4}\.)\d{1,4}"
END = r"(?![\w/:-]|\.\d|\s*uhr\b)"
BARE = r"\d{1,2}(?:/\d{1,2}|\.\s?\d{1,2}\.|-\d{1,2})(?=,?\s+(?:at|um)\s)"          # "12/31 at 9"; without a clock time it may be a fraction
FORMS = [r"(?:(?:on|am|by)\s+)?(?:the\s+|den\s+)?" + NAMED, r"(?:(?:on|am|by|den)\s+)?(?:%s|%s)" % (ISO, THREE) + END, r"(?:on|am|by|den)\s+" + SHORT + END, r"den\s+\d{1,2}\.\s?\d{1,2}\." + END, r"am\s+\d{1,2}(?:\.\s?|/)\d{1,2}\.?" + END, r"(?:on|by)\s+(?:\d{1,2}/\d{1,2}|\d{1,2}\.\s?\d{1,2}\.)" + END, r"(?:on\s+)?" + BARE, r"(?:on|am)\s+" + ODD + END]
DATE = re.compile(r"(?<![\w./:-])(?P<on>(?:on|am|by|den|until|till?|bis|from|ab|starting|beginning)\s+(?:zum\s+|the\s+|den\s+|on\s+|am\s+)?)?(?:(?P<name>%s)|(?P<iso>%s)%s|(?P<three>%s|%s)%s|(?P<two>%s)|(?P<odd>%s)%s)" % (
    NAMED, ISO, END, THREE, SHORT, END, "|".join([r"(?<=\b(?:on|am|by)\s)\d{1,2}(?:\.\s?|/)\d{1,2}\.?" + END, r"(?<!\bat )(?<!\bum )\d{1,2}\.\s?\d{1,2}\." + END, r"(?<=\b(?:til|bis)\s)\d{1,2}/\d{1,2}" + END, BARE]), ODD, END), re.I)
WHENDAY = r"(?:%s)" % "|".join(FORMS + [
    r"(?:in\s+the|this|in\s+der|am|heute|morgen|tomorrow|today)\s+%s" % PARTW, r"tonight|today|tomorrow|heute|übermorgen|day\s+after\s+tomorrow|morgen",
    r"(?:in|for)\s+(?:half\s+an\s+hour|einer\s+halben\s+stunde|%s\s+(?:minutes?|mins?|hours?|days?|weeks?|months?|minuten?|stunden?|tag(?:en)?|wochen?|monat(?:en)?))" % N,
    r"(?:on|am|this|next|coming|nächsten|kommenden|diesen)\s+%s(?:\s+%s)?" % (DAY, PARTW), r"(?:next\s+week|nächste\s+woche)(?:\s+(?:on\s+|am\s+)?%s)?" % DAY,
    r"%s" % PARTW])
ANY = r"(?:%s%s|%s|%s)" % (AT, AFTER, UNIT, WHENDAY)
SPAN = re.compile(r"(?<![\w-])%s(?:[\s,]+(?:(?:on|at|am|um|the|immer|always)\s+)?%s)*(?![\w-])" % (ANY, ANY), re.I)
RUNIT, RAT = re.compile(r"(?<![\w-])%s(?![\w-])" % UNIT, re.I), re.compile(r"(?<![\w-])%s%s" % (AT, AFTER), re.I)


def num(t):
    t = t.lower().strip(". ")
    return int(t) if t.isdigit() else NUM.get(t, 0)


def _days(t):
    return sorted({i for i, d in enumerate(DAYS) if re.search(r"(?<![\w])(?:%s)(?:e|en|s)?(?![\w])" % d.rsplit("|", 1)[0], t)} | {i for i, w in enumerate(("montag", "dienstag", "mittwoch", "donnerstag", "freitag", "samstag", "sonntag")) if re.search(w, t)})


def _part(t):
    t = re.sub(r"\bjeden\s+morgen\b", "morgens", t)
    m = re.search(r"\b%s\b|(?<=tag)(?:morgen|mittag|nachmittag|abend|vormittag)\b" % PARTW, t)
    if not m and re.search(r"\btonight\b", t):
        return "e"
    return PART.get(m[0]) if m else None


def _clocks(t, part):
    """All clock times in one piece of text -> [(hour, minute, sure)]; sure = nobody has to guess whether morning or afternoon is meant."""
    out, ap_all = [], re.search(r"\b(am|pm|a\.m\.|p\.m\.)", re.sub(r"\bam\s+(?=\D)", "", t))
    for m in re.finditer(r"(half\s+past|quarter\s+past|quarter\s+to|viertel\s+nach|viertel\s+vor|dreiviertel|halb)\s+(%s)\s*(am|pm|a\.m\.|p\.m\.)?|(?<!\d)(?<!\d\.)(\d{1,2})[:.](\d{2})(?![.\d])\s*(am|pm|a\.m\.|p\.m\.|uhr|h)?|(%s)\s*(am|pm|a\.m\.|p\.m\.)(?!\w)|(%s)\s*(uhr|o['’]?\s?clock)(?:\s+(\d{2})\b)?|\b(noon|midday|midnight|mitternacht|mittags?)\b|(?:\b(?:at|um|gegen|ab|from|around|by)\s+|(?:and|und|,|&)\s*)(%s)(?![\w:.]\w|\w)" % (N, N, N, N), t):
        g = m.groups(); h, mi, ap = 0, 0, None
        if g[0]:
            h, ap, w = num(g[1]), g[2], re.sub(r"\s+", " ", g[0])
            mi = {"half past": 30, "quarter past": 15, "viertel nach": 15, "quarter to": -15, "viertel vor": -15, "halb": -30, "dreiviertel": -15}[w]
        elif g[3]:
            h, mi, ap = int(g[3]), int(g[4]), g[5]
        elif g[6]:
            h, ap = num(g[6]), g[7]
        elif g[8]:
            h, mi = num(g[8]), int(g[10] or 0)
        elif g[11]:
            h = 0 if g[11] in ("midnight", "mitternacht") else 12
        else:
            h, ap = num(g[12]), ap_all[1] if ap_all else None
            if ap and not re.match(r"\s*[ap]\.?m\b", t[m.end():]) and re.search(r"(?<!\d)%d\s*%s" % (h, re.escape(ap)), t):       # "at 8 and 8 pm": the first one is in the morning
                ap = "pm" if ap[0] == "a" else "am"
        ap = (ap or "")[:1] if (ap or "")[:2].replace(".", "") in ("am", "pm", "a", "p") else ""
        if h > 24 or mi > 59 or ap and not 1 <= h <= 12:
            return None
        sure = bool(ap or g[11] or h > 12 or h == 0 or g[3] and (len(g[3]) == 2 and g[3][0] == "0"))
        if ap:
            h = h % 12 + (12 if ap == "p" else 0)
        elif not sure:
            if not part and (m[0].endswith("uhr") or g[9] == "uhr" or re.match(r"(?:\s*(?:,|und|&)\s*(?:um\s+)?\d{1,2}(?:[:.]\d\d)?)*\s*uhr\b", t[m.end():])):       # 24 hours: "6:30 Uhr" is in the morning
                sure = True
            elif not part and mi < 0 and h == 1:           # "halb eins", "quarter to one": at noon
                h, sure = 13, True
            elif part == "e" and h == 12:                  # "tonight at 12"
                h, sure = 0, True
            elif part == "e" and h <= 3:                   # "tonight at 1"
                sure = True
            elif part in ("a", "e") and h < 12 or part == "n" and 6 <= h < 12:
                h, sure = h + 12, True
            elif part == "n" and h == 12:
                h, sure = 0, True
            elif part in ("m", "n"):
                sure = True
        if mi < 0:
            h, mi = h - 1, mi + 60
        out.append((h % 24, mi, sure))
    return out


def _hm(x):
    h, m, sure = x
    return "%02d:%02d" % (h + 12 if not sure and 1 <= h <= 6 else h, m)       # "Friday at 5" is five in the afternoon; the card shows it


def every(t, now):
    """The words of one time that comes again -> a schedule, or None. now = local wall clock"""
    s = _every(t, now.date())
    if s and s.get("step"):                  # "every other ...": counted from the first one that fits
        first = next_time({k: v for k, v in s.items() if k not in ("step", "of", "from")}, now.timestamp())
        if not first:
            return None
        d = datetime.datetime.fromtimestamp(first).date(); s["from"] = d.isoformat()
        if s["of"] == "week" and not s.get("days"):
            s["days"] = [d.weekday()]
    return s


def _every(t, today):
    t = re.sub(r"\s+", " ", t.lower()).strip(); m = RUNIT.search(t)
    if not m:
        return None
    u = " ".join(x[0] for x in RUNIT.finditer(t)); part = _part(t); clocks = _clocks(t, part)
    y = re.search(r"\b(?:every|each|jedes)\s+(?:year|jahr)\b", u)
    if y:                                    # "am 5.10." is no time
        d = _date(t, datetime.datetime.combine(today, datetime.time())); clocks = _clocks(t[:d[0]] + " " + t[d[1]:], part) if d else clocks
    if clocks is None:
        return None
    times = sorted({_hm(c) for c in clocks}) or [USUAL[part] if part else "09:00"]
    s = {"kind": "times", "times": times[:12], "days": None, "clock": bool(clocks or part)}
    k = re.search(r"\b(?:every|alle|each)\s+(%s)\s+(min|hour|stunde|day|tag|week|woche|month|monat)" % N, u)
    if re.search(r"half|halbe", u) and re.search(r"hour|stunde", u):
        return {"kind": "every", "minutes": 30}
    if re.search(r"^(?:hourly|stündlich)$|(?:every|each|jede) (?:hour|stunde)$", u):
        return {"kind": "every", "minutes": 60}
    if k:
        n, w = num(k[1]), k[2]
        if n < 1:
            return None
        if w == "min" or w in ("hour", "stunde"):
            return {"kind": "every", "minutes": n * (1 if w == "min" else 60)}
        s.update({"step": n, "of": "day"} if w in ("day", "tag") else {"step": n, "of": "week"} if w in ("week", "woche") else {"step": n, "of": "month"})
    elif re.search(r"\b%s\b(?!\s+(?:%s)\s+(?:of|in|im|des)\b)" % (OTHER.replace(r"2\.", r"2(?=\.)"), DAY), u) and re.search(r"^%s\s+(?:other|second|2nd|zwei|2\.)" % JED, u) and not re.search(r"month$|monats$", u.replace("other month", "").replace("second month", "")):
        s.update(step=2, of="month" if re.search(r"month|monat", u) else "day" if re.search(r"\b(?:day|tag)\b", u) else "week")
    days = _days(re.sub(r"\b(?:except|außer)\b.*", "", u))
    if re.search(r"week ?day|workday|working day|werktag|wochentag|arbeitstag", u):
        days = [0, 1, 2, 3, 4]
    elif re.search(r"weekend|wochenende", u) and "except" not in u and "außer" not in u:
        days = [5, 6]
    x = re.search(r"\b(?:except|außer)\b(.*)", u)
    if x:
        days = [d for d in range(7) if d not in (_days(x[1]) or [5, 6])]
    o = re.search(r"\b(%s)\s+%s\b" % (ORDW, DAY), u)
    if o and days and re.search(r"month|monat", u):
        return dict(s, nth=ORD[o[1]], days=days)
    y = re.search(r"\b(?:year|jahr)\b", u)
    if y:
        d = _date(u[y.end():].strip(), datetime.datetime.combine(today, datetime.time()))
        return None if not d else {"no": d[2]} if isinstance(d[2], str) else dict(s, month=d[2].month, dom=[d[2].day])
    if re.search(r"month|monat|\d{1,2}(?:st|nd|rd|th|\.)", u):
        dom = [int(d) for d in re.findall(r"(\d{1,2})(?:st|nd|rd|th|\.|\b)", u if not k else u[k.end():])]
        if re.search(r"\b(?:last|letzten)\b", u):
            dom.append(-1)
        if any(d == 0 or d > 31 for d in dom):
            return None
        s.update(dom=sorted(set(dom)) or [1])
        if s.get("step") == 1:
            s.pop("step"), s.pop("of")
        return s
    if not days and s.get("step", 1) == 1 and re.search(r"\bweek(?:ly)?\b|woche|wöchentlich", u):
        days = [0]
    s["days"] = days or None
    if len(days) == 7:
        s["days"] = None
    if s.get("step", 1) == 1:
        s.pop("step", None), s.pop("of", None)
    return s


# ---------------------------------------------------------------- dates
ORDER = None          # "mdy", "dmy" or "ymd"; None = as Windows writes dates on this PC (the tests set it)


def _order():
    if ORDER:
        return ORDER
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\International") as k:
            return {"0": "mdy", "2": "ymd"}.get(str(winreg.QueryValueEx(k, "iDate")[0]), "dmy")
    except OSError:
        return "dmy"


def _long(d):
    return "%s, %d %s %d" % (NAMES[d.weekday()], d.day, MNAMES[d.month - 1], d.year)


def _date(t, now):
    """The first date in the text -> (start, end, day) or (start, end, what is wrong with it, in words), or None = there is none.
    12/31 or 31/12: what can't be a month is the day; when both could be, the order of Windows decides. With points the day comes first, as everywhere where dates have points."""
    m = DATE.search(t)
    if not m:
        return None
    g = m.groupdict(); shown = re.sub(r"\b[^\W\d_]{3,}", lambda k: k[0].capitalize(), m[0][len(m["on"] or ""):].strip()); y = None
    unread = (m.start(), m.end(), "I couldn\u2019t read the date \u201c%s\u201d. Please write it like \u201c31 December 2026\u201d." % shown)
    if g["name"]:
        yr = re.search(r"\b20\d\d\b", g["name"]); y = int(yr[0]) if yr else None; d = int(re.search(r"\d{1,2}", re.sub(r"\b20\d\d\b", "", g["name"]))[0])
        mo = next(i + 1 for i, w in enumerate(MONTHS) if re.search(r"(?<![^\W\d_])(?:%s)(?![^\W\d_])" % w, g["name"], re.I))
    else:
        text = g["iso"] or g["three"] or g["two"]
        if not text:
            return unread
        n = [int(x) for x in re.split(r"[./\-\s]+", text) if x]
        if g["iso"]:
            y, mo, d = n
        else:
            d, mo = n[:2]; y = n[2] + (2000 if n[2] < 100 else 0) if len(n) > 2 else None
            if "." not in text and _order() != "dmy":
                d, mo = mo, d
        if mo > 12 >= d:
            d, mo = mo, d
    if not _real(y or 2024, mo, d):
        return unread
    if y:
        day = datetime.date(y, mo, d)
        return m.start(), m.end(), day if day >= now.date() else "That date is over: \u201c%s\u201d was %s." % (shown, _long(day))
    y = now.year
    while not _real(y, mo, d) or datetime.date(y, mo, d) < now.date():
        y += 1
    return m.start(), m.end(), datetime.date(y, mo, d)


def _has_day(t, now):
    return bool(_date(t, now) or _days(t) or re.search(r"\b(?:tomorrow|today|tonight|heute|übermorgen|week|woche)\b|(?<!am )(?<!jeden )\bmorgen\b|\b(?:in|for) %s (?:min|hour|stunde|day|tag|week|woche|month|monat)|\b(?:on the|am) \d{1,2}(?:st|nd|rd|th|\.)" % N, t))


def _real(y, m, d):
    return 1 <= m <= 12 and 1 <= d <= calendar.monthrange(y, m)[1]


def once(t, now):
    """The words of one single time -> {"kind": "once", "at": ...}, or None. now = local wall clock"""
    t = re.sub(r"\s+", " ", t.lower()).strip(); part = _part(re.sub(r"\bmorgen(?=\s+(?:%s)\b)" % PARTW, "", t) if "morgen" in t else t)
    if re.search(r"(?<!jeden )(?<!am )\bmorgen\b(?!\s+um\b.*\bmorgens\b)", t) and part == "m" and not re.search(r"\bmorgens\b|\bfrüh\b|\bvormittag", t):
        part = None                          # tomorrow, not "in the morning"
    m = re.search(r"\b(?:in|for) (half an hour|einer halben stunde|(%s) (min|hour|stunde|day|tag|week|woche|month|monat))" % N, t)
    date = None if m else _date(t, now); bare = t[:date[0]] + " " + t[date[1]:] if date else t; clocks = _clocks(t[:m.start()] + t[m.end():] if m else bare, part)
    if date and isinstance(date[2], str):
        return {"no": date[2]}
    if clocks is None or len(clocks) > 1:
        return None
    day = None
    if m:
        n = num(m[2]) if m[2] else 0
        if not m[2] or m[3] in ("min", "hour", "stunde"):
            d = datetime.timedelta(minutes=30 if not m[2] else n if m[3] == "min" else n * 60)
            return {"kind": "once", "at": _later(now, d).isoformat(timespec="minutes")} if d else None
        if not n:
            return None
        if m[3] in ("month", "monat"):
            y, mo = divmod(now.year * 12 + now.month - 1 + n, 12); day = datetime.date(y, mo + 1, min(now.day, calendar.monthrange(y, mo + 1)[1]))
        else:
            day = now.date() + datetime.timedelta(days=n * (7 if m[3] in ("week", "woche") else 1))
        if not clocks and not part:
            clocks = [(now.hour, now.minute, True)]
    else:
        if date:
            day = date[2]; dd = _days(bare)
            if len(dd) == 1 and dd[0] != day.weekday():
                return {"no": "%d %s %d is a %s, not a %s. Which one do you mean?" % (day.day, MNAMES[day.month - 1], day.year, NAMES[day.weekday()], NAMES[dd[0]])}
        elif re.search(r"day after tomorrow|übermorgen", t):
            day = now.date() + datetime.timedelta(days=2)
        elif re.search(r"\btomorrow\b", t) or re.search(r"(?<!jeden )(?<!am )(?<!heute )\bmorgen\b", t):
            day = now.date() + datetime.timedelta(days=1)
        elif re.search(r"\b(?:today|tonight|heute|this %s)\b" % PARTW, t):
            day = now.date()
        else:
            dd, od = _days(t), re.search(r"\b(?:on the|am) (\d{1,2})(?:st|nd|rd|th|\.)", t)
            if od:
                y, mo2 = now.year, now.month
                while not _real(y, mo2, int(od[1])) or datetime.date(y, mo2, int(od[1])) <= now.date():
                    y, mo2 = (y + 1, 1) if mo2 == 12 else (y, mo2 + 1)
                    if y > now.year + 5:
                        return None
                day = datetime.date(y, mo2, int(od[1]))
            elif len(dd) == 1:
                n = (dd[0] - now.weekday()) % 7
                if re.search(r"next week|nächste woche", t):
                    n = 7 - now.weekday() + dd[0]
                day = now.date() + datetime.timedelta(days=n or (7 if re.search(r"next|nächsten", t) else 0))
            elif re.search(r"next week|nächste woche", t):
                day = now.date() + datetime.timedelta(days=7 - now.weekday())
    if not clocks and not part and day is None:
        return None
    if day is None and clocks and not clocks[0][2] and not part:       # "at 5": the next one that isn't in the middle of the night
        h, mi, _ = clocks[0]; best = [datetime.datetime.combine(now.date(), datetime.time(x, mi)) for x in sorted({h % 24, (h + 12) % 24}) if x > 6]
        at = next((b for b in best if b > now), (best or [now])[0] + datetime.timedelta(days=1))
        return {"kind": "once", "at": at.isoformat(timespec="minutes")}
    h, mi = map(int, (_hm(clocks[0]) if clocks else USUAL[part] if part else "09:00").split(":"))
    at = datetime.datetime.combine(day or now.date(), datetime.time(h, mi)); late = day and h == 0 and re.search(r"(?<!\d)24(?:[:.]00)?(?:\s*uhr|\s*h)?\b", bare)
    if late or day == now.date() and h < 6 and at <= now and re.search(r"\btonight\b|\bheute nacht\b|\b(?:midnight|mitternacht)\b", t):       # 24:00 is the end of that day, and tonight goes on after midnight
        at += datetime.timedelta(days=1)
    if at <= now:
        if day is None:
            at += datetime.timedelta(days=1)
        elif day == now.date() and len(_days(t)) == 1:
            at += datetime.timedelta(days=7)
        elif day == now.date() and clocks and not clocks[0][2] and h < 12 and at + datetime.timedelta(hours=12) > now:
            at += datetime.timedelta(hours=12)
        else:
            return {"no": "That time is over: %s, at %s." % (_long(at), clock(at.strftime("%H:%M")))}
    return {"kind": "once", "at": at.isoformat(timespec="minutes")}


def _later(now, d):
    """So many minutes from now, also across the night the clocks change."""
    return datetime.datetime.fromtimestamp((now.timestamp() + d.total_seconds() + 59) // 60 * 60)


# ---------------------------------------------------------------- the next time
def _fits(s, d):
    if s.get("month") and d.month != s["month"]:
        return False
    if s.get("nth"):
        last = calendar.monthrange(d.year, d.month)[1]
        return d.weekday() in s["days"] and (d.day > last - 7 if s["nth"] < 0 else (d.day - 1) // 7 + 1 == s["nth"])
    a = datetime.date.fromisoformat(s["from"]) if s.get("from") else None; n = int(s.get("step") or 1)
    if s.get("dom"):
        last = calendar.monthrange(d.year, d.month)[1]
        if d.day not in {last if x < 0 else min(x, last) for x in s["dom"]}:       # the 31st in a short month: its last day
            return False
        if n > 1 and a:
            f = a
            while not _fits({"dom": s["dom"]}, f):
                f += datetime.timedelta(days=1)
            return ((d.year - f.year) * 12 + d.month - f.month) % n == 0
        return True
    if s.get("days") is not None and d.weekday() not in s["days"]:
        return False
    if n > 1 and a:
        if s["of"] == "day":
            return (d - a).days % n == 0
        f = a
        while s.get("days") and f.weekday() not in s["days"]:
            f += datetime.timedelta(days=1)
        monday = lambda x: x - datetime.timedelta(days=x.weekday())
        return ((monday(d) - monday(f)).days // 7) % n == 0
    return True


def next_time(s, now, skip=False):
    """The next time after now (seconds), or 0 = there is none any more. A time the clocks jump over in spring is done right after the jump; one that is there twice in autumn is done once."""
    if s.get("kind") == "once":
        try:
            t = datetime.datetime.fromisoformat(s["at"]).timestamp()
        except (ValueError, KeyError, OSError, OverflowError):
            return 0
        return t if t > now else 0
    if s.get("kind") == "unread":            # from another PC, and its time couldn't be read: never by itself
        return 0
    if s.get("kind") == "every":
        return now + max(1, s.get("minutes") or 60) * 60
    d = datetime.datetime.fromtimestamp(now).date()
    for i in range(366 * 9):
        day = d + datetime.timedelta(days=i)
        if _fits(s, day):
            for tm in sorted(s.get("times") or ["09:00"]):
                h, m = map(int, tm.split(":")); t = datetime.datetime.combine(day, datetime.time(h, m)).timestamp()
                if t > now:
                    return t
    return 0


# ---------------------------------------------------------------- in words
NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MNAMES = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def clock(tm, h12=False):
    h, m = map(int, tm.split(":"))
    return "%d:%02d %s" % ((h - 1) % 12 + 1, m, "AM" if h < 12 else "PM") if h12 else "%d:%02d" % (h, m)


def _and(xs):
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def nth(d):
    return "last day" if d < 0 else "%d%s" % (d, "th" if 10 <= d % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(d % 10, "th"))


def say(s, h12=False):
    if s.get("kind") == "unread":
        return "Time not known any more" + (" (it said: %s)" % s["said"] if s.get("said") else "")
    if s.get("kind") == "every":
        n = s.get("minutes") or 60
        return "Every hour" if n == 60 else "Every minute" if n == 1 else "Every %d days" % (n // 1440) if n % 1440 == 0 and n > 1440 else "Every %d hours" % (n // 60) if n % 60 == 0 else "Every %d minutes" % n
    if s.get("kind") == "once":
        t = datetime.datetime.fromisoformat(s["at"])
        return "Once, on %s, %d %s, at %s" % (NAMES[t.weekday()], t.day, MNAMES[t.month - 1], clock(t.strftime("%H:%M"), h12))
    at = " at " + _and([clock(x, h12) for x in s["times"]]); n = int(s.get("step") or 1); days = s.get("days")
    if s.get("month"):
        return "Every year on %d %s%s" % (s["dom"][0], MNAMES[s["month"] - 1], at)
    if s.get("nth"):
        return "On the %s %s of every month%s" % ({-1: "last", 1: "first", 2: "second", 3: "third", 4: "fourth"}[s["nth"]], _and([NAMES[d] for d in days]), at)
    if s.get("dom"):
        return "On the %s of every %smonth%s" % (_and([nth(d) for d in s["dom"]]), "" if n == 1 else "second " if n == 2 else nth(n) + " ", at)
    if n > 1 and s["of"] == "day":
        return ("Every other day" if n == 2 else "Every %d days" % n) + at
    if n > 1:
        return ("Every other " + _and([NAMES[d] for d in days]) if n == 2 and days else "Every %d weeks on %s" % (n, _and([NAMES[d] for d in days])) if days else "Every %d weeks" % n) + at
    return ("Every day" if not days else "Monday to Friday" if days == [0, 1, 2, 3, 4] else "Every Saturday and Sunday" if days == [5, 6] else "Every day except " + next(NAMES[d] for d in range(7) if d not in days) if len(days) == 6 else "Every " + _and([NAMES[d] for d in days])) + at


# ---------------------------------------------------------------- the whole sentence
PRE = re.compile(r"^(?:(?:hey|hi|hello|hallo|ok|okay|please|bitte|so|and|und|then|dann)[\s,!]+)*(?:(?:can|could|would|will)\s+you\s+|i(?:'d|\u2019d|\s+would)\s+like\s+you\s+to\s+|i\s+want\s+you\s+to\s+|kannst\s+du\s+|k\u00f6nntest\s+du\s+|ich\s+m\u00f6chte,?\s+dass\s+du\s+|du\s+sollst\s+)?(?:(?:please|bitte|from\s+now\s+on|ab\s+jetzt|ab\s+sofort|mir)[\s,]+)*", re.I)
POLITE = re.compile(r"[\s,]*(?:please|bitte|thanks|thank you|danke|from now on|ab jetzt|ab sofort)?[\s.!?]*$", re.I)
REMIND = re.compile(r"^(?:remind\s+(?:me|us)|(?:set|create|make|give\s+me|send\s+me|add)\s+(?:up\s+)?(?:me\s+)?(?:a|an|my)?\s*(?:daily\s+|weekly\s+|monthly\s+)?(?:reminder|alarm)|erinner(?:e|st)?\s+(?:mich|uns)|(?:stell|erstell|mach)e?\s+(?:mir\s+)?eine\s+erinnerung)\b", re.I)
MICH = re.compile(r"^(?:mich|uns)\s+(.*?)\s*(?:daran\s+)?erinnern\b(.*)$|^(.*?)\b(?:mich|uns)\s+(?:bitte\s+)?(?:daran\s+)?erinnern\b(.*)$", re.I | re.S)
EN = "look check search find get fetch give send tell show summarize summarise sum write make create draw paint generate read list collect gather clean tidy sort move copy back backup save update run do start open play compare count calculate translate suggest recommend pick choose plan prepare ask wish say print download organize organise rename review test watch monitor track report compile research brief keep put add remove delete convert merge design compose let help note record explain teach quiz turn go recap pull scan analyze analyse".split()
DE = "schau such suche finde find hol hole gib zeig zeige sag sage fass fasse schreib schreibe mach mache erstell erstelle mal male zeichne lies pr\u00fcf pr\u00fcfe kontrollier kontrolliere sammel sammle r\u00e4um r\u00e4ume sortier sortiere sicher sichere kopier kopiere speicher speichere verschieb verschiebe vergleich vergleiche z\u00e4hl z\u00e4hle \u00fcbersetz \u00fcbersetze schlag schlage empfiehl w\u00e4hl w\u00e4hle plan plane lad lade druck drucke informier informiere berichte recherchier recherchiere aktualisier aktualisiere starte lass nenn nenne frag frage stell stelle bereite schick schicke spiel spiele putz leg lege".split()
VERBS = set(EN) | set(DE)
MADE = set("write make create draw paint generate design compose schreib schreibe mach mache erstell erstelle mal male zeichne plan prepare".split())
INSIDE = re.compile(r"\b(?:who|whom|whose|that|which|where|when|while|because|about|named|called|says?|saying|der|die|das|dass|welche[rsmn]?|wenn|weil|\u00fcber|namens|for\s+(?:a|an|my|our|the)|f\u00fcr)\b", re.I)
THING = re.compile(r"\b(?:poster|flyer|sign|schild|invitation|einladung|card|karte|app|website|web\s?page|page|seite|timer|clock|uhr|alarm|story|geschichte|poem|gedicht|song|lied|lyrics|logo|game|spiel|spreadsheet|table|tabelle|timetable|schedule|stundenplan|zeitplan|plan|rota|calendar|kalender|tracker|routine|email|e-mail|mail|letter|brief|notice|advert|ad|post|program|programm|script|essay|text)\b", re.I)
NOT = set("i we he she it they you my our his her their the a an there this that these those is are was were am do does did has have had will would who what when where why how which people someone somebody everyone if because than but or ich wir er sie es ihr man mein meine unser unsere der die das ein eine ist sind war gibt habe hat haben bin gehe geht muss m\u00fcssen kann k\u00f6nnen wird werden wer was wann wo warum wie wenn trifft treffen kommt kommen l\u00e4uft findet beginnt starts begins meets goes happens".split()) - {"do"}


def _first(t):
    m = re.match(r"[^\W\d_]+", t); return m[0].lower() if m else ""


HALF = {"anderthalb": 1.5, "eineinhalb": 1.5, "zweieinhalb": 2.5, "dreieinhalb": 3.5, "viereinhalb": 4.5}
WAIT = re.compile(r"\b(in|every|alle)\s+(?:(?P<w>%s)\s+(?:hours?|stunden?)|(?P<c>\d{1,2})[.,](?P<f>\d{1,2})\s*(?:hours?|hrs?|h|stunden?|std)|(?P<a>%s)\s+(?:hours?|hrs?|h|stunden?|std)\.?\s+(?:(?:and|und)\s+(?P<ah>a\s+half|(?:eine\s+)?halbe)|(?:(?:and|und)\s+)?(?P<m>%s)\s*(?:minutes?|mins?|minuten?))|(?P<b>%s)\s+and\s+a\s+half\s+hours?|(?P<o>hour\s+and\s+a\s+half)|(?P<q>(?:a\s+)?quarter\s+of\s+an\s+hour|(?:einer\s+)?viertelstunde)|(?P<t>(?:three\s+quarters\s+of\s+an|a\s+three.quarter)\s+hour|(?:einer\s+)?dreiviertelstunde))(?![\w])" % ("|".join(HALF), N, N, N), re.I)


def _minutes(t):
    """"in an hour and a half", "in 1,5 Stunden", "every 2 hours and 30 minutes" -> in so many minutes, which the rest here understands."""
    def f(m):
        g = m.groupdict()
        n = HALF[g["w"].lower()] * 60 if g["w"] else float(g["c"] + "." + g["f"]) * 60 if g["c"] else num(g["a"]) * 60 + (30 if g["ah"] else num(g["m"])) if g["a"] else num(g["b"]) * 60 + 30 if g["b"] else 90 if g["o"] else 15 if g["q"] else 45
        return "%s %d minutes" % (m[1], round(n)) if 1 <= round(n) <= 999 else m[0]
    m = WAIT.search(t); r = REMIND.match(t[PRE.match(t).end():]) if m else None
    if not m or SPAN.search(t[:m.start()] + " | " + t[m.end():]) and not (r and t[PRE.match(t).end() + r.end():m.start()].strip(" ,") == ""):
        return t                             # there is another time: "tomorrow at 9 to be ready in 1.5 hours" belongs to what is to be done, and the person's words stay as they are
    return t[:m.start()] + f(m) + t[m.end():]


def _tidy(t):
    t = re.sub(r"\s+", " ", t).strip(" ,;:-\u2013\u2014"); return re.sub(r"\s+([,.;:!?])", r"\1", t).strip()


def read(text, now):
    """-> None: an ordinary message. {"what", "kind": "remind" or "job", "sched"}: understood. {"ask": True}: there is a time that comes again, but whether it is meant for KryoSuite isn't clear."""
    t = re.sub(r"\s+", " ", str(text)).strip()
    t = _minutes(t) if REMIND.search(t) or MICH.search(t) or re.search(r"\b(?:every|alle)\b", t, re.I) else t
    t = re.sub(r"\b((?:on|am)\s+(?:%s|\d{1,2}[./]\d{1,2}\.?))\s+((?:every|each)\s+year|jedes\s+jahr)\b" % NAMED, r"\2 \1", t, flags=re.I)       # "on March 5 every year"
    t = re.sub(r"\b(?:every|jeden)\s+(?=%s)" % NAMED, "every year on ", t, flags=re.I)       # "every 5 March"
    if not 8 <= len(t) <= 1200 or "```" in text or t[0] in "/<{[\"'\u201c\u201e":
        return None
    t = t[PRE.match(t).end():]; m = MICH.match(t); r = REMIND.match(t)
    if m or r:
        t = _tidy(" ".join(x for x in m.groups() if x)) if m else t[r.end():]
        return _remind(t, now)
    head = SPAN.match(t)                     # "every Monday at 9 remind me to ..."
    if head and head.end() < len(t):
        rest = t[head.end():].lstrip(" ,:-"); r = REMIND.match(rest) or re.match(r"(?:sollst\s+du\s+|bitte\s+)?(?:mich|uns)\s+daran\s+erinnern\b,?", rest, re.I)
        if r:
            return _remind(t[:head.end()] + " " + rest[r.end():], now)
    spans = [m for m in SPAN.finditer(t) if RUNIT.search(m[0]) and not (re.fullmatch(r"daily|weekly|monthly|hourly", m[0], re.I) and re.search(r"\b(?:the|an?|my|our|your|this|his|her|their|new|next|last)\s+(?:\w+\s+)?$", t[:m.start()], re.I))]      # "the weekly report"
    if not spans or re.search(r"\b(?:every|each)\s+(?:time|one|single\s+(?:one|time))\b", t[:spans[0].start() + 12], re.I):
        return None
    m = spans[0]; s = every(m[0], now)
    if len(spans) > 1 or not s:
        return None
    if s.get("no"):
        return s
    before, after = t[:m.start()], t[m.end():]; end = POLITE.fullmatch(after); more = None
    if not end:                              # "every Monday look up ... at 9"
        x = [k for k in RAT.finditer(after) if POLITE.fullmatch(after[k.end():])]
        if x and not s.get("clock") and s["kind"] == "times":
            more = every(m[0] + " " + x[0][0], now)
            if more:
                s, after = more, after[:x[0].start()]; end = POLITE.fullmatch(after)
    elif before and not s.get("clock") and s["kind"] == "times" and re.search(r"\bat\s+\S+\s*$", before):
        return None
    if not before.strip(" ,"):               # the time comes first
        w = PRE.sub("", _tidy(re.sub(r"^(?:sollst\s+du|you\s+should|you\s+shall|i\s+want\s+you\s+to|i(?:'d|\u2019d|\s+would)\s+like\s+you\s+to|m\u00f6chte\s+ich,?\s+dass\s+du)\s+(?:bitte\s+)?", "", after.lstrip(" ,:-"), flags=re.I))); f = _first(w)
        if not w or re.match(r"\S+\s+(?:ich|wir|er|man|i|we)\b", w, re.I) and f not in EN or f in NOT and not re.search(r"(?:sollst du|you should|möchte ich)", after, re.I) and not _infinitive(w):
            return None
        return _job(w, s) if f in VERBS or f in NOT or _infinitive(w) else {"ask": True, "sched": s}
    f = _first(before)
    if f in NOT or not f:
        return None
    if f not in VERBS:
        return {"ask": True, "sched": s} if end and f not in NOT and not t.rstrip().endswith("?") else None
    if end:
        w = _tidy(before); odd = f in MADE and (INSIDE.search(w) or THING.search(w)) and not re.match(r"\S+\s+(?:me\s+|mir\s+)?(?:an?\s+|the\s+|eine?\s+)?(?:\w+\s+)?(?:summary|overview|list|backup|copy|zusammenfassung|\u00fcbersicht|liste|sicherung|kopie)\b", w, re.I)
        return {"ask": True, "sched": s} if odd else _job(w, s)
    if len(before.split()) <= 3 and not (f in MADE and (INSIDE.search(before + after) or THING.search(before + after))):       # "schau jeden Montag um 9 nach ..."
        return _job(_tidy(before.rstrip() + " " + after.lstrip()), s)
    return {"ask": True, "sched": s} if f not in MADE else None


def _infinitive(w):
    """German, with the verb at the end: "die Nachrichten zusammenfassen"."""
    k = re.findall(r"[^\W\d_]+", w.lower())
    return len(k) > 1 and bool(re.search(r"(?:fassen|suchen|schauen|sehen|pr\u00fcfen|schreiben|machen|erstellen|malen|zeichnen|lesen|sammeln|r\u00e4umen|sortieren|sichern|kopieren|speichern|schieben|gleichen|z\u00e4hlen|setzen|schlagen|planen|laden|drucken|berichten|cherchieren|aktualisieren|zeigen|sagen|geben|holen|finden|kontrollieren)$", k[-1])) and not {"ich", "wir", "wer", "man", "er", "sie", "m\u00fcssen", "wollen"} & set(k)


def _job(w, s):
    w = _tidy(w).rstrip(" .") if not _tidy(w).endswith("...") else _tidy(w)
    return {"kind": "job", "what": w[:1].upper() + w[1:], "sched": s} if len(w) > 3 else None


def _remind(t, now):
    t = POLITE.sub("", t).strip(" ,"); found = list(SPAN.finditer(t)); head = re.match(r"(?:for|f\u00fcr)?\s*", t).end()
    kept = []
    for m in found:                          # "the report of 31 December tomorrow at 9": the date belongs to what is to be done, the rest is when
        if m.start() > head and (re.search(r"\b(?:of|from|for|the|due|since|dated|vom|von|zum|f\u00fcr|der|die|das|den)\s+$", t[:m.start()], re.I) and (_date(m[0], now) or [1])[0] == 0 and not re.match(r"(?:on|am)\b", m[0], re.I)):
            rest = m[0][_date(m[0], now)[1]:]; m = SPAN.match(t, m.start() + len(m[0]) - len(rest.lstrip(" ,"))) if rest.strip(" ,") else None
        if m:
            kept.append(m)
    found = kept
    if not found:
        return None
    again = next((m for m in found if RUNIT.search(m[0])), None)
    if again:                                # a first or last day can't be kept yet: that is said, not left out
        rest = RUNIT.sub(lambda k: " " * len(k[0]), t); d = _date(rest, now)
        if d and re.match(r"(?:on|am|until|till?|bis|from|ab|starting|beginning)\b", rest[d[0]:], re.I):
            return {"no": "I can\u2019t keep a single date, a beginning or an end (\u201c%s\u201d) for something that comes again and again. Please write it without that. You can stop it at any time." % t[d[0]:d[1]].strip()}
    first = found[0] if found[0].start() <= head else None; last = found[-1] if found[-1].end() == len(t) else None
    use = [m for m in (first, last) if m]; use = use[:1] if len(use) == 2 and use[0] is use[1] else use
    if again and again not in use:
        use = [again] + [m for m in use if not RUNIT.search(m[0])]
    if not use:
        use = [found[0]]
    if not again:
        if len(use) == 2 and all(_has_day(m[0].lower(), now) for m in use):       # "tomorrow at 9 ... the bill due on 31 December": the first one is when
            use = use[:1]
        mid = next((m for m in found if m not in use and re.match(r"(?:on|am)\b", m[0], re.I) and _date(m[0], now)), None)
        if mid and not any(_has_day(m[0].lower(), now) for m in use):
            use = use + [mid]
    span = None if again else next((m for m in use if re.search(r"\b(?:in|for)\s+(?:half an hour|einer halben stunde|(?:%s)\s*(?:min|hour|stunde))" % N, m[0], re.I)), None)
    if span:
        use = [span]
    s = None
    for pick in ([use] if len(use) == 1 or not again and any(_date(m[0], now) for m in use) else [use, use[:1], use[1:]]):
        words = " ".join(m[0] for m in pick)
        s = every(words, now) if again else once(words, now)
        if s:
            use = pick; break
    if not s:
        return None
    if s.get("no"):
        return s
    for m in sorted(use, key=lambda m: -m.start()):
        t = t[:m.start()] + " " + t[m.end():]
    w = _tidy(t)
    w = _tidy(re.sub(r"^(?:for\s+)?(?:to\s+(?=\w)|that\s+|about\s+|of\s+|daran,?\s*(?:dass\s+)?|dass\s+|ans?\s+|:)", "", w, flags=re.I))
    w = _tidy(re.sub(r"^(?:to\s+)", "", w, flags=re.I)).rstrip(" .")
    return {"kind": "remind", "what": w[:1].upper() + w[1:], "sched": s} if len(w) > 2 else None


# ---------------------------------------------------------------- change, pause and stop one that is there
STOP = re.compile(r"^(?:(?:please\s+)?(?:stop|cancel|delete|remove|forget|end|drop|turn\s+off|switch\s+off)|(?:bitte\s+)?(?:l\u00f6sch|beend|stopp|streich|entfern|vergiss)\w*)\s+", re.I)
PAUSE = re.compile(r"^(?:pause|suspend|pausier\w*)\s+", re.I)
ON = re.compile(r"^(?:resume|continue|unpause|restart|turn\s+on|switch\s+on|go\s+on\s+with|start|weiter\s+mit|setz\w*)\s+", re.I)
MOVE = re.compile(r"^(?:change|move|make|set|shift|reschedule|put|\u00e4nder\w*|verschieb\w*|mach\w*|leg\w*|stell\w*)\s+", re.I)
KIND = re.compile(r"\b(?:reminders?|routines?|erinnerung(?:en)?|by\s+itself|von\s+selbst)\b", re.I)
SMALL = set("the my this that it its please to for from now on instead again with by itself at of a an and die der das den dem meine mein meinen bitte auf um von jetzt an wieder es selbst fort zu job task plan reminder reminders routine routines erinnerung erinnerungen doing me mich about stattdessen time zeit up".split())


def manage(text, plans, here, now):
    """plans = [{"id", "what", "sched", "on"}], here = the one whose chat is open. -> {"do": "drop"/"pause"/"on"/"move", "ids": [...], "sched"} or None"""
    t = re.sub(r"\s+", " ", str(text)).strip()
    if not plans or not 4 <= len(t) <= 160:
        return None
    t = POLITE.sub("", t[PRE.match(t).end():]); do = m = None
    for do, rx in (("drop", STOP), ("pause", PAUSE), ("on", ON), ("move", MOVE)):
        m = rx.match(t)
        if m:
            break
    if not m:
        return None
    rest, new = t[m.end():], None
    if do == "move":
        x = re.search(r"(?:\b(?:to|at|auf|um)\s+)?(?<![\w:.])(\d{1,2}(?:[:.]\d{2})?)$", rest); found = list(SPAN.finditer(rest))
        day = re.search(r"\b(?:(?:to|on|auf|am)\s+)?(%s(?:\s+%s)?)$" % (DLIST, AT), rest, re.I)      # "... to Monday at 10"
        if day and not RUNIT.search(rest):
            new, rest = day[1], rest[:day.start()]
        elif found and (found[-1].end() == len(rest) or RUNIT.search(found[-1][0])):
            at = found[-1]; new, rest = at[0], rest[:at.start()] + " " + rest[at.end():]
        elif x:
            new, rest = "at " + x[1], rest[:x.start()]
        else:
            return None
    known = bool(KIND.search(rest)); days = _days(rest.lower()); words = [w for w in re.findall(r"[^\W\d_]+", rest.lower()) if w not in SMALL and not re.fullmatch(DAY + "(?:s|e|en)?|every|each|jeden?|daily|weekly|monthly|" + PARTW, w)]
    hit = lambda w, p: any(w == k or min(len(w), len(k)) >= 3 and w[:max(3, min(len(w), len(k)) - 1)] == k[:max(3, min(len(w), len(k)) - 1)] for k in re.findall(r"[^\W\d_]+", p["what"].lower()))
    if new and not known and re.match(r"(?:make|set|put|mach|stell|leg)", t, re.I) and _date(new, now) and not _clocks(new.lower(), None):       # "make me a calendar for 1/1/2027" means no "call mum": here the whole word is needed
        hit = lambda w, p: w in re.findall(r"[^\W\d_]+", p["what"].lower())
    fits = [p for p in plans if all(hit(w, p) for w in words) and all(d in (p["sched"].get("days") or range(7)) for d in days)]
    if not words and not days:
        if here and (known or re.fullmatch(r"(?:it|this|es|das|this one)?", _tidy(rest).lower())):
            fits = [p for p in plans if p["id"] == here]
        elif not known:
            return None
    elif not known and not words and not re.search(r"\bone\b", rest):
        return None
    if do == "on":
        fits = [p for p in fits if not p["on"]]
    if do == "pause":
        fits = [p for p in fits if p["on"]]
    if not fits:
        return None
    out = {"do": do, "ids": [p["id"] for p in fits]}
    if do == "move":
        out["words"] = new; wrong = next((x for x in (moved(p["sched"], new, now) for p in fits) if x and x.get("no")), None)
        if wrong:
            return wrong
        out["ids"] = [p["id"] for p in fits if moved(p["sched"], new, now)]
        return out if out["ids"] else None
    return out


def moved(old, words, now):
    """The schedule with another time or another day: "9" keeps the days, "on Tuesday" keeps the time."""
    t = words.lower(); unit = RUNIT.search(t); part = _part(t); date = None if unit else _date(t, now); clocks = _clocks(t[:date[0]] + " " + t[date[1]:] if date else t, part)
    if clocks is None:
        return None
    if unit:
        s = every(t, now)
        if s and s["kind"] == "times" and not s["clock"] and old.get("times"):
            s["times"] = old["times"]
        return s
    if old.get("kind") == "once":
        if not clocks and not part and not re.search(r"\bmin|hour|stunde", t):       # another day, the same time
            return once(t + " at " + old["at"][11:16], now)
        if clocks and not date and not _days(t) and not re.search(r"tomorrow|today|morgen|heute|week|woche|\bin\b", t):
            at = datetime.datetime.fromisoformat(old["at"]); h, mi = map(int, _hm(clocks[0]).split(":")); at = at.replace(hour=h, minute=mi)
            return {"kind": "once", "at": at.isoformat(timespec="minutes")} if at > now else None
        return once(t, now)
    if date:
        return {"no": date[2] if isinstance(date[2], str) else "This one comes again and again, so it can\u2019t be moved to a single date. Say a day of the week or a time, or set a new one for that date."}
    if old.get("kind") != "times":
        return None
    s = dict(old); days = _days(t)
    if days:
        s = {k: v for k, v in s.items() if k not in ("dom", "nth", "month")}; s["days"] = days
        if s.get("step"):
            s = dict(s, **{"of": "week"}); s["from"] = datetime.datetime.fromtimestamp(next_time({"kind": "times", "times": s["times"], "days": days}, now.timestamp())).date().isoformat()
    if clocks or part:
        s["times"] = sorted({_hm(c) for c in clocks}) or [USUAL[part]]
    return s if days or clocks or part else None
