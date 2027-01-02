# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# voice_words.py - what the voice is given to read: numbers, prices, dates, times and short forms as words. Only for the voice: what is shown, saved and named stays as it was typed.
# English and German; every other language and everything that isn't clear (addresses, file names, codes like A4 or b13649) stays as it is. Off: "as_written" in the request (Settings).
import re

EN = set("the a an and or of to in on at is are was were be been this that it its he she we you they i my your his her for from with not but by about more than if when then there have has had will would can do does did what which who please hello".split())
DE = set("der die das den dem des ein eine einen einem einer und oder nicht ist sind war waren wird werden mit von zu zum zur im am um auf für aus bei nach vor über unter auch noch nur wie was wer wenn dann ich du er sie es wir ihr mein dein sein hat haben kann bitte guten heute mehr als".split())
OTHER = set("le la les des une est et dans pour avec sur pas que qui je vous nous el los las una y en por con para no del se il lo gli di che per non sono het een van zijn niet op dat voor met o os um uma do da em não com i w na z się nie jest на не что это как".split())


def tongue(text, language=None):
    """"en", "de" or None. A language somebody picked counts; "Auto" is decided by the little words."""
    if language and language != "Auto":
        return {"English": "en", "German": "de"}.get(language)
    w = re.findall(r"[^\W\d_]+", text.lower())
    if any(re.search(r"[\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af\u0400-\u04ff]", x) for x in w):
        return None
    en, de, other = (sum(x in s for x in w) for s in (EN, DE, OTHER))
    de += 2 * sum("ß" in x or "ä" in x or "ü" in x for x in w)
    if max(en, de) <= other - (1 if max(en, de) else 0) or en == de:
        return None
    return "en" if en > de else "de"


# ---------------- numbers
_ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
_TENS = "x x twenty thirty forty fifty sixty seventy eighty ninety".split()


def en(n):
    if n < 20:
        return _ONES[n]
    if n < 100:
        return _TENS[n // 10] + ("-" + _ONES[n % 10] if n % 10 else "")
    if n < 1000:
        return _ONES[n // 100] + " hundred" + (" " + en(n % 100) if n % 100 else "")
    for size, name in ((10 ** 12, "trillion"), (10 ** 9, "billion"), (10 ** 6, "million"), (1000, "thousand")):
        if n >= size:
            return en(n // size) + " " + name + (" " + en(n % size) if n % size else "")


def en_nth(n):
    s = en(n)
    head, last = re.match(r"(.*?)([a-z]+)$", s).groups()
    return head + {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth", "nine": "ninth", "twelve": "twelfth"}.get(last, last[:-1] + "ieth" if last.endswith("y") else last + "th")


def en_year(n):
    if 2000 <= n < 2010 or n % 1000 == 0:
        return en(n)
    a, b = divmod(n, 100)
    return en(a) + " " + ("hundred" if not b else "oh " + en(b) if b < 10 else en(b))


_EINS = "null eins zwei drei vier fünf sechs sieben acht neun zehn elf zwölf dreizehn vierzehn fünfzehn sechzehn siebzehn achtzehn neunzehn".split()
_ZIG = "x x zwanzig dreißig vierzig fünfzig sechzig siebzig achtzig neunzig".split()


def de(n, end="eins"):
    """end: "eins" alone, "ein" before a thing"""
    if n == 1:
        return end
    if n < 20:
        return _EINS[n]
    if n < 100:
        return ((("ein" if n % 10 == 1 else _EINS[n % 10]) + "und") if n % 10 else "") + _ZIG[n // 10]
    if n < 1000:
        return de(n // 100, "ein") + "hundert" + (de(n % 100, end) if n % 100 else "")
    if n < 10 ** 6:
        return de(n // 1000, "ein") + "tausend" + (de(n % 1000, end) if n % 1000 else "")
    for size, one, many in ((10 ** 12, "Billion", "Billionen"), (10 ** 9, "Milliarde", "Milliarden"), (10 ** 6, "Million", "Millionen")):
        if n >= size:
            a = n // size
            return ("eine " + one if a == 1 else de(a) + " " + many) + (" " + de(n % size, end) if n % size else "")


def de_nth(n, end):
    s = {1: "erst", 3: "dritt", 7: "siebt", 8: "acht"}.get(n % 100) or de(n % 100) + ("t" if n % 100 < 20 else "st") if n % 100 else None
    if s is None:
        return de(n) + "st" + end
    return (de(n - n % 100) if n >= 100 else "") + (s if s[-1] == "t" else s + "t") + end


def de_year(n):
    return de(n // 100) + "hundert" + (de(n % 100) if n % 100 else "") if 1100 <= n < 2000 else de(n)


def digits(s, lang):
    return " ".join((_ONES if lang == "en" else _EINS)[int(c)] for c in s if c.isdigit())


BIG, STAY = 10 ** 15, object()          # STAY: this piece isn't clear, it stays as it was typed and no other rule may have it
KEEP = re.compile(r"(?:https?://|www\.)\S+|\S+@\S+\.\S+|[A-Za-z]:[\\/]\S*|\S*\\\S+|`[^`]*`|\b[\w-]+\.(?:py|js|txt|exe|json|md|wav|mp3|mp4|png|jpg|pdf|zip|html?|com|org|net|de|io)\b", re.I)
_OP = r"[-\u2013\u2014\u2212/\u00d7x+*=<>^~\u00f7]"
_LEFT = re.compile(r"[\d½¼¾%€$£°][^\S\n]?$|[\d½¼¾][^\S\n]?" + _OP + r"[^\S\n]?$|[\d½¼¾][^\S\n]?[^\s\d]{1,5}(?:" + _OP + r"[^\S\n]?|[^\S\n]" + _OP + r"[^\S\n])$")
_RIGHT = re.compile(r"[^\S\n]?[\d½¼¾%‰€$£°²³]|[^\S\n]?[^\s\d]{1,5}[\d½¼¾]|(?:[^\S\n]?|[^\S\n]?[^\s\d]{1,5}(?=\S|[^\S\n]\S[^\S\n]))[^\S\n]?" + _OP + r"[^\S\n]?[-\u2212]?[\d$€£½¼¾]")


def _alone(text, a, b):
    """Does the number form text[a:b] stand by itself? Another number, a dash, a slash or an unknown sign right beside it: no, and then it stays as it was typed."""
    left, right = text[max(0, a - 12):a].rstrip("*_"), text[b:b + 14].lstrip("*_")
    if left and not (left[-1].isspace() or left[-1] in "([{\"'\u201c\u201e\u201d\u00ab\u00bb\u2018\u201a#\u00a7") or _LEFT.search(left):
        return False
    if right and right[0] in "\"'\u2032\u2033" and not (left and left[-1] in "\"'"):          # 5" may be an inch
        return False
    if right and not (right[0].isspace() or right[0] in ")]}\"'\u201c\u201d\u00ab\u00bb\u2019;!?\u2026" and not right[1:2].isalnum() or re.match(r"[.,:]+(?![\w.,:])", right)):
        return False
    return not _RIGHT.match(right)


def _run(rules, text):
    """One look at the text as it was typed: whatever an earlier rule has taken is taken, no rule ever sees what another one has made. Then all pieces are put in, from the back to the front."""
    taken, new = bytearray(len(text)), []
    for what, how in [(KEEP, lambda m: STAY)] + rules:
        for m in what.finditer(text):
            a, b = m.span()
            if any(taken[a:b]):
                continue
            s = how(m) if what is KEEP or not re.search(r"\d", m.group()) or _alone(text, m.start("n") if "n" in what.groupindex else a, b) else STAY
            if s is not None:
                taken[a:b] = b"\1" * (b - a)
                if s is not STAY:
                    new.append((a, b, s))
    out, end = [], len(text)
    for a, b, s in sorted(new, reverse=True):
        out += [text[b:end], s]
        end = a
    return "".join(reversed(out + [text[:end]]))


def _up(a, b, dot):
    """Is this "a to b" and not a score or a sum?"""
    f = lambda s: float(s.replace(",", "") if dot == "." else s.replace(".", "").replace(",", "."))
    return f(a) < f(b) < BIG


R = lambda p, f=0: re.compile(p, f)
ALONE = r"(?<![\w.,/:)\-\u2212])([-\u2212]?)"                                    # the same, a minus may stand before it
HERE, THERE = r"(?<![\w.,/:\-])", r"(?![\w/]|[.,:]\d|-\d)"         # a number that stands by itself
END = r"(?=\s*$|\s*\n|\s+[\"'“„»]?[A-ZÄÖÜ])"                             # the dot of a short form was the end of the sentence, too

CODES = [(R(r"\b[A-Z]{2}\d\d(?: ?[A-Z\d]{4}){2,}(?: ?[A-Z\d]{1,4})?\b"), lambda m: STAY)]          # account numbers

# ---------------- English
MONTH = "January February March April May June July August September October November December".split()
_M = r"(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?"
_month = lambda s: next(m for m in MONTH if m.lower().startswith(s.lower()[:3]))
NUM_EN = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"
MONEY_EN = {"$": ("dollar", "dollars", "cent", "cents"), "€": ("euro", "euros", "cent", "cents"), "£": ("pound", "pounds", "penny", "pence")}
UNITS_EN = {"km/h": "kilometers per hour", "mph": "miles per hour", "kWh": "kilowatt hours", "kg": "kilograms", "mg": "milligrams", "g": "grams", "km": "kilometers", "cm": "centimeters", "mm": "millimeters", "m": "meters", "ml": "milliliters", "l": "liters",
            "L": "liters", "lbs": "pounds", "lb": "pounds", "oz": "ounces", "ft": "feet", "°C": "degrees Celsius", "°F": "degrees Fahrenheit", "°": "degrees", "%": "percent", "TB": "terabytes", "GB": "gigabytes", "MB": "megabytes", "KB": "kilobytes", "GHz": "gigahertz", "MHz": "megahertz",
            "Hz": "hertz", "kW": "kilowatts", "W": "watts", "V": "volts", "min": "minutes", "h": "hours", "hrs": "hours", "sec": "seconds", "ms": "milliseconds"}


_U_EN = "|".join(map(re.escape, sorted(UNITS_EN, key=len, reverse=True)))


def number_en(s):
    whole, _, part = s.replace(",", "").partition(".")
    if len(whole) > 1 and whole[0] == "0" and not part:
        return digits(whole, "en")
    if int(whole) >= BIG:
        return None
    return en(int(whole)) + (" point " + digits(part, "en") if part else "")


def money_en(sign, n, big=None):
    one, many, cent, cents = MONEY_EN[sign]
    whole, _, part = n.replace(",", "").partition(".")
    if big:
        return number_en(n) + " " + big + " " + many
    if len(part) not in (0, 2) or int(whole) >= BIG:
        return number_en(n) and number_en(n) + " " + many
    w, c = int(whole), int(part or 0)
    a, b = en(w) + " " + (one if w == 1 else many), en(c) + " " + (cent if c == 1 else cents)
    return a if not c else b if not w else a + " and " + b


def unit_en(n, u):
    w, v = UNITS_EN[u], number_en(n)
    if v and n == "1":
        w = {"feet": "foot", "percent": "percent", "hertz": "hertz", "gigahertz": "gigahertz", "megahertz": "megahertz"}.get(w) or re.sub(r"^(\w+)s\b", r"\1", w)
        w = w.replace("miles", "mile")
    return v and v + " " + w


def time_en(h, m, half):
    h, m = int(h), int(m or 0)
    if h > 24 or m > 59:
        return None
    s = en(h) + (" " + ("oh " if m < 10 else "") + en(m) if m else "")
    if half:
        return s + " " + half
    return s if m else s + (" o'clock" if 0 < h < 13 else " hundred")


def before(m):
    """The word right before"""
    w = re.search(r"([^\W\d_]+)[,(]? ?$", m.string[max(0, m.start() - 40):m.start()])
    return w[1] if w else ""


def then(m):
    """The small word right behind"""
    w = re.match(r" ([a-z']+)", m.string[m.end():m.end() + 40])
    return w[1] if w else ""


GO_ON = EN | set("until through till as because so after before since around during while".split())
CLOCK = set("at from to until till by between and or before after around about since is was now".split())
FRACTIONS = {"1/2": "a half", "½": "a half", "1/4": "a quarter", "¼": "a quarter", "3/4": "three quarters", "¾": "three quarters"}


def by_unit(m):
    """A price, a time or a fraction with a unit right behind or before it: nobody writes that on purpose"""
    return re.match(r" ?(?:" + _U_EN + r")(?![\w/°])", m.string[m.end():]) or re.search(r"\d ?(?:" + _U_EN + r") ?$", m.string[max(0, m.start() - 12):m.start()])


def month_day(m):
    clear = m[4] or re.search(r"\d(st|nd|rd|th)", m.group())
    if not clear and (before(m).lower() == "in" or then(m) and then(m) not in GO_ON):          # "In May 12 people left"
        return None
    return date_en(_month(m[1]), int(m[2]), m[4])


def clock(m):
    return time_en(m[1], m[2], None) if not by_unit(m) and (before(m).lower() in CLOCK or not m.string[:m.start()].strip()) else STAY          # "John 3:16"


def half_day(a):
    return a and a[0].lower() + ".m."


def price(m):
    if by_unit(m):
        return STAY
    s = money_en(m[2], m[3], m[4] or {"M": "million", "B": "billion", "K": "thousand"}.get(m[5]))
    if s and before(m).lower() in ("the", "a", "an", "this", "that", "my", "your", "his", "her", "our", "their", "another") and then(m) and then(m) not in GO_ON and " and " not in s:
        s = re.sub(r"(dollar|euro|pound)s$", r"\1", s)                 # the twenty dollar bill
    return s and "minus " * bool(m[1]) + s


def date_en(m, day, year):
    if not 0 < day < 32:
        return None
    return m + " " + en_nth(day) + (", " + en_year(int(year)) if year else "")


def _dot(m, words):
    """A short form at the end of a sentence keeps its dot."""
    return words + ("." if re.match(END, m.string[m.end():]) else "")


def phone(m):
    return ", ".join(digits(x, "en").replace("zero", "oh") for x in re.findall(r"\d+", m.group()))


RULES_EN = [
    (R(r"\b(\d{4})-(\d\d)-(\d\d)\b"), lambda m: date_en(MONTH[int(m[2]) - 1], int(m[3]), m[1]) if 0 < int(m[2]) < 13 else None),
    (R(r"(?<![\w.])\d+' ?\d+(?:\"|'')?"), lambda m: STAY),          # 5'11"
    (R(r"\b" + _M + r" (\d{1,2})(?:st|nd|rd|th)?(?:(,? )(\d{4}))?\b(?![:.,]\d|%)"), month_day),
    (R(r"\b(\d{1,2})(?:st|nd|rd|th)? " + _M + r"(?:,? (\d{4}))?\b"), lambda m: "the " * (not re.search(r"\bthe $", m.string[:m.start()], re.I)) + en_nth(int(m[1])) + " of " + _month(m[2]) + (", " + en_year(int(m[3])) if m[3] else "") if 0 < int(m[1]) < 32 else None),
    (R(r"(?<![\d/])(\d{1,2})/(\d{1,2})/(\d{4})(?![\d/])"), lambda m: date_en(MONTH[int(m[1]) - 1], int(m[2]), m[3]) if 0 < int(m[1]) < 13 and int(m[2]) > 12 else date_en(MONTH[int(m[2]) - 1], int(m[1]), m[3]) if 0 < int(m[2]) < 13 and int(m[1]) > 12 else None),
    (R(HERE + r"\d{1,2}\.\d{1,2}\.\d{4}\b"), lambda m: STAY), (R(r"(?<![\w.,])\d{1,3}(?: \d{3}){2,}(?![\w]|[.,]\d| \d)"), lambda m: STAY),
    (R(HERE + r"(\d{1,2})(?::(\d\d))? ?(?:([ap])\.?m\.?)? ?[-–] ?(\d{1,2})(?::(\d\d))? ?([ap])\.?m\b\.?", re.I), lambda m: (lambda a, b: a and b and a + " to " + b)(time_en(m[1], m[2], half_day(m[3])) if m[3] or m[2] else en(int(m[1])), time_en(m[4], m[5], half_day(m[6])))),
    (R(HERE + r"(\d{1,2})(?::(\d\d))? ?([ap])\.?m\b\.?", re.I), lambda m: time_en(m[1], m[2], half_day(m[3]))),
    (R(HERE + r"(\d{1,2}):(\d\d) ?[-–] ?(\d{1,2}):(\d\d)(?![\d:])"), lambda m: (lambda a, b: a and b and a + " to " + b)(time_en(m[1], m[2], None), time_en(m[3], m[4], None))),
    (R(HERE + r"(\d{1,2}):(\d\d)(?![\d:])"), clock),
    (R(r"(?<![\w-])(?:\+?\d{1,2}[ -])?\(?\d{3}\)?[ -]\d{3}[ -]\d{4}(?![\w-]| \d)"), phone),
    (R(r"(?<![\w.,-])\+\d{1,3}(?:[ -]\d{2,})+(?![\w-])"), lambda m: "plus " + phone(m)),
    (R(r"(?<![\w.,-])(?:0\d{2,4}[ /-]\d{4,}|\d{4}(?:[ -]\d{4}){2,})(?![\w-])"), phone),
    (R(r"(?<![\w-])\d{3}-\d{4}(?![\w-])"), lambda m: phone(m) if m.group()[4] == "0" or re.search(r"\b(call|phone|number|dial|fax|text|tel\.?|at)\b[^.!?]{0,20}$", m.string[:m.start()], re.I) else None),
    (R(r"([$€£]) ?(" + NUM_EN + r") ?[-–] ?[$€£]?(" + NUM_EN + r")(?![\w]|[.,]\d)"), lambda m: number_en(m[2]) and money_en(m[1], m[3]) and number_en(m[2]) + " to " + money_en(m[1], m[3]) if "." not in m[2] + m[3] and _up(m[2], m[3], ".") and not by_unit(m) else STAY),
    (R(r"((?<![\w.,/:)])[-\u2212])?([$€£]) ?(" + NUM_EN + r")(?: (million|billion|trillion|thousand)\b|([MBK])\b)?" + r"(?![\w]|[.,]\d)"), price),
    (R(HERE + r"(\d+) ?(1/2|1/4|3/4|[½¼¾])(?![\w/])(?: ?(" + _U_EN + r")(?![\w/°]))?"), lambda m: en(int(m[1])) + " and " + FRACTIONS[m[2]] + (" " + UNITS_EN[m[3]] if m[3] else "") if m[1] == str(int(m[1])) and int(m[1]) < 1000 and (" " in m.group() or m[2] in "½¼¾") else STAY),
    (R(r"(?<![\w./])\d+(?: \d+)?/\d+ ?(?:" + _U_EN + r")(?![\w/°])"), lambda m: STAY), (R(r"(?<![\w./])\d+ \d+/\d+(?![\w/])"), lambda m: STAY),
    (R(ALONE + "(" + NUM_EN + r") ?([€£])"), lambda m: "minus " * bool(m[1]) + money_en(m[3], m[2]) if not by_unit(m) else STAY),
    (R("(" + NUM_EN + ") ?(?:(" + _U_EN + ") ?)?[-–] ?(" + NUM_EN + r") ?(" + _U_EN + r")(?![\w/°])"), lambda m: number_en(m[1]) + " to " + unit_en(m[3], m[4]) if m[2] in (None, m[4]) and _up(m[1], m[3], ".") else STAY),
    (R(ALONE + "(" + NUM_EN + r") ?(" + _U_EN + r")(?![\w/°])"), lambda m: "minus " * bool(m[1]) + unit_en(m[2], m[3])),
    (R(r"\be\.\s?g\.(,?)", re.I), lambda m: "for example" + (m[1] or ",")),
    (R(r"\bi\.\s?e\.(,?)", re.I), lambda m: "that is" + (m[1] or ",")),
    (R(r"\betc\."), lambda m: _dot(m, "et cetera")), (R(r"\bvs\.?(?= )"), lambda m: "versus"), (R(r"\bapprox\.(?= )", re.I), lambda m: "approximately"),
    (R(r"\bDr\.(?= [A-Z])"), lambda m: "Doctor"), (R(r"\bMr\.(?= )"), lambda m: "Mister"), (R(r"\bMrs\.(?= )"), lambda m: "Missus"), (R(r"\bMs\.(?= )"), lambda m: "Miz"), (R(r"\bProf\.(?= [A-Z])"), lambda m: "Professor"),
    (R(r"(?<=[a-z] )St\.(?=\W|$)(?! [A-Z][a-z]+ (?:St|Ave|Rd|Blvd)\b)"), lambda m: _dot(m, "Street") if re.search(r"\b[A-Z\d][\w']* $", m.string[:m.start()]) else "Saint"),
    (R(r"\bSt\.(?= [A-Z])"), lambda m: "Saint"), (R(r"\bAve\.(?=\W|$)"), lambda m: _dot(m, "Avenue")), (R(r"\bBlvd\.(?=\W|$)"), lambda m: _dot(m, "Boulevard")), (R(r"\bRd\.(?=\W|$)"), lambda m: _dot(m, "Road")),
    (R(r"\bNo\. ?(?=\d)"), lambda m: "number "), (R(r"(?<!\w)#(?=\d)"), lambda m: "number "),
    (R(HERE + r"(\d{1,4})(st|nd|rd|th)\b"), lambda m: en_nth(int(m[1])) if int(m[1]) else None),
    (R(r"\b(1[1-9]|20)(\d)0s\b"), lambda m: en(int(m[1])) + " " + ("hundreds" if m[2] == "0" else "tens" if m[2] == "1" else _TENS[int(m[2])][:-1] + "ies")),
    (R(r"\b((?:in|since|until|till|before|after|around|year|of|from|by) )(?P<n>(?:1[1-9]|20)\d\d)\b(?![,.]\d|[-–/:%])", re.I), lambda m: m[1] + en_year(int(m[2]))),
    (R(r"\b24/7\b"), lambda m: "twenty-four seven"), (R(HERE + "1/2" + THERE), lambda m: STAY if by_unit(m) else "one half"), (R(HERE + "1/4" + THERE), lambda m: STAY if by_unit(m) else "one quarter"), (R(HERE + "3/4" + THERE), lambda m: STAY if by_unit(m) else "three quarters"),
    (R(HERE + r"((?:1[1-9]|20)\d\d) ?[-–] ?((?:1[1-9]|20)\d\d)" + THERE), lambda m: en_year(int(m[1])) + " to " + en_year(int(m[2])) if int(m[1]) < int(m[2]) else None),
    (R(HERE + "(" + NUM_EN + ") ?[-–] ?(" + NUM_EN + r")(?![\w/-]|[.,:]\d)"), lambda m: number_en(m[1]) + " to " + number_en(m[2]) if float(m[1].replace(",", "")) < float(m[2].replace(",", "")) < BIG else None),
    (R(HERE + r"\d+(?:\.\d+){2,}(?![\w/-])"), lambda m: " point ".join(en(int(x)) if len(x) < 5 else digits(x, "en") for x in m.group().split("."))),
    (R(r"(?<![\w.,/:)-])[-−](" + NUM_EN + ")" + THERE), lambda m: number_en(m[1]) and "minus " + number_en(m[1])),
    (R(HERE + "(" + NUM_EN + ")" + THERE), lambda m: STAY if re.fullmatch(r"\d{7,}", m[1]) else number_en(m[1])),               # an account, a long code
]

# ---------------- German
MONAT = "Januar Februar März April Mai Juni Juli August September Oktober November Dezember".split()
_MD = r"(Jan(?:uar)?|Feb(?:ruar)?|März|Mrz|Apr(?:il)?|Mai|Juni?|Juli?|Aug(?:ust)?|Sept?(?:ember)?|Okt(?:ober)?|Nov(?:ember)?|Dez(?:ember)?)\b\.?"
_monat = lambda s: "März" if s.lower().startswith("m") and s[1:2] != "a" else next(m for m in MONAT if m.lower().startswith(s.lower()[:3]))
NUM_DE = r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?"
UNITS_DE = {"km/h": "Kilometer pro Stunde", "kWh": "Kilowattstunden", "kg": "Kilogramm", "mg": "Milligramm", "g": "Gramm", "km": "Kilometer", "cm": "Zentimeter", "mm": "Millimeter", "m²": "Quadratmeter", "qm": "Quadratmeter", "m": "Meter", "ml": "Milliliter", "l": "Liter", "L": "Liter",
            "°C": "Grad Celsius", "°": "Grad", "%": "Prozent", "TB": "Terabyte", "GB": "Gigabyte", "MB": "Megabyte", "KB": "Kilobyte", "GHz": "Gigahertz", "MHz": "Megahertz", "Hz": "Hertz", "kW": "Kilowatt", "W": "Watt", "V": "Volt", "Min.": "Minuten", "min": "Minuten", "Std.": "Stunden", "h": "Stunden", "Sek.": "Sekunden"}
_U_DE = "|".join(map(re.escape, sorted(UNITS_DE, key=len, reverse=True)))
MONEY_DE = {"€": "Euro", "EUR": "Euro", "Euro": "Euro", "$": "Dollar", "£": "Pfund", "CHF": "Franken"}
BIG_DE = {"Mio.": "Millionen", "Millionen": "Millionen", "Million": "Million", "Mrd.": "Milliarden", "Milliarden": "Milliarden", "Tsd.": "tausend"}


def number_de(s, end="eins"):
    whole, _, part = s.replace(".", "").partition(",")
    if len(whole) > 1 and whole[0] == "0" and not part:
        return digits(whole, "de")
    if int(whole) >= BIG:
        return None
    return de(int(whole), "eins" if part else end) + (" Komma " + digits(part, "de") if part else "")


def big_de(n, big):
    w = BIG_DE[big]
    return number_de(n, "ein" if w == "tausend" else "eine") + " " + ({"Millionen": "Million", "Milliarden": "Milliarde"}.get(w, w) if n == "1" else w)


def money_de(n, sign, big=None):
    name = MONEY_DE[sign]
    whole, _, part = n.replace(".", "").partition(",")
    if big:
        return big_de(n, big) + " " + name
    if len(part) not in (0, 2) or int(whole) >= BIG:
        return number_de(n) and number_de(n) + " " + name
    w, c = int(whole), int(part or 0)
    if not w and c:
        return de(c, "ein") + " Cent" if name in ("Euro", "Dollar") else number_de(n) + " " + name
    return de(w, "ein") + " " + name + (" " + de(c) if c else "")


def unit_de(n, u):
    w = UNITS_DE[u]
    she = w in ("Stunden", "Minuten", "Sekunden", "Kilowattstunden")
    return number_de(n, "eine" if she else "ein") + " " + (w[:-1] if she and n == "1" else w)


def _ending(before):
    """der erste, am ersten, erster"""
    w = re.findall(r"[^\W\d_]+", before[-40:].lower())
    a, b = (w[-1] if w and re.search(r"[^\W\d_] ?$", before) else ""), (w[-2] if len(w) > 1 else "")
    if a in ("den", "dem", "des", "am", "im", "zum", "zur", "vom", "beim", "ab", "bis", "seit", "einem", "einer", "eines", "einen", "diesem", "diesen", "jedem", "jeden", "ihrem", "seinem", "meinem"):
        return "en"
    if a in ("der", "dieser", "jeder"):
        return "en" if b in ("in", "aus", "mit", "nach", "von", "zu", "bei", "seit", "an", "auf", "während", "wegen", "vor", "ab") else "e"
    if a in ("die", "das", "eine", "diese", "dieses", "jede", "jedes", "seine", "ihre", "meine", "unsere"):
        return "e"
    return "er"


def nth_de(m, n):
    return de_nth(n, _ending(m.string[:m.start()]))


STARTS = set("Das Der Die Den Dem Es Ich Du Er Sie Wir Ihr Man Dann Danach Und Aber Oder Ein Eine In Im Am An Auf Dies Diese Dieser Dieses Wenn Heute Morgen Jetzt So Da Dort Hier Nun Also Doch Wer Was Wie Wo Warum Bitte Ja Nein Nicht Alle".split())


def nth_or_end(m):
    n, e, w = int(m[1]), _ending(m.string[:m.start()]), re.match(r" ([^\W\d_]+)", m.string[m.end():])
    if not n or w and w[1] in STARTS:                       # "die 7. Das stimmt": the dot ends the sentence
        return None
    if e == "er":                                           # "2. Platz": zweiter, zweite, zweites?
        return STAY if w else None
    if not w:                                               # "bis zum 3."
        return de_nth(n, e) + "." if before(m).lower() in ("am", "zum", "vom", "beim") else None
    return de_nth(n, e)


def two_nths(m):
    e = _ending(m.string[:m.start()])
    return de_nth(int(m[1]), e) + m[2] + de_nth(int(m[3]), e) if e != "er" and int(m[1]) and int(m[3]) else None


def span_de(m, month):
    a, b = int(m[1]), int(m[2])
    if not (0 < a < b < 32 and 0 < month < 13):
        return STAY
    e = _ending(m.string[:m.start()])
    return de_nth(a, e) + " bis " + de_nth(b, e) + " " + MONAT[month - 1] + (" " + de_year(int(m[4])) if m[4] else "")


def date_de(m, day, month, year):
    if not (0 < day < 32 and 0 < month < 13):
        return None
    if year and len(year) == 2:
        year = "20" + year if int(year) < 50 else "19" + year
    return nth_de(m, day) + " " + MONAT[month - 1] + (" " + de_year(int(year)) if year else "")


def time_de(h, m):
    h, m = int(h), int(m or 0)
    return None if h > 24 or m > 59 else de(h, "ein") + " Uhr" + (" " + de(m) if m else "")


_ART = r"(?<=\b(?:%s) )"
RULES_DE = [
    (R(r"\b(\d{4})-(\d\d)-(\d\d)\b"), lambda m: date_de(m, int(m[3]), int(m[2]), m[1])),
    (R(r"(?<![\w.,])(\d{1,2})\.( und | oder )(\d{1,2})\. ?" + _MD + r"(?!\w)"), lambda m: (lambda s: s and s + " " + MONAT[MONAT.index(_monat(m[4]))])(two_nths(m)) if int(m[1]) < 32 and int(m[3]) < 32 else STAY),
    (R(r"(?<![\w.,])(\d{1,2})\. ?[-–] ?(\d{1,2})\. ?" + _MD + r"(?: (\d{4}))?(?!\w)"), lambda m: span_de(m, MONAT.index(_monat(m[3])) + 1)),
    (R(r"(?<![\w.,])(\d{1,2})\. ?[-–] ?(\d{1,2})\. ?(\d{1,2})\.(\d{4})?(?!\d)"), lambda m: span_de(m, int(m[3]))),
    (R(r"(?<![\w.,])(\d{1,2})\. ?(\d{1,2})\. ?(\d{4}|\d\d)(?![\w]|[.,]\d)"), lambda m: date_de(m, int(m[1]), int(m[2]), m[3])),
    (R(r"(?<![\w.,])(\d{1,2})\.(\d{1,2})\.(?!\d)"), lambda m: date_de(m, int(m[1]), int(m[2]), None) if before(m).lower() in ("am", "vom", "zum", "bis", "ab", "seit", "den", "dem", "beim") else STAY),
    (R(r"(?<![\w.,])(\d{1,2})\. ?" + _MD + r"(?: (\d{4}))?(?!\w)"), lambda m: date_de(m, int(m[1]), MONAT.index(_monat(m[2])) + 1, m[3])),
    (R(HERE + r"(\d{1,2})(?:[:.](\d\d))? ?[-–] ?(\d{1,2})(?:[:.](\d\d))? ?Uhr\b"), lambda m: (lambda a, b: a and b and a + " bis " + b)(time_de(m[1], m[2]), time_de(m[3], m[4]))), (R(HERE + r"(\d{1,2})[:.](\d\d) ?Uhr\b"), lambda m: time_de(m[1], m[2])), (R(HERE + r"(\d{1,2}) ?Uhr\b"), lambda m: time_de(m[1], 0)), (R(HERE + r"(\d{1,2}):(\d\d)(?![\d:])"), lambda m: time_de(m[1], m[2]) if not by_unit(m) and before(m).lower() in ("um", "ab", "bis", "von", "gegen", "seit", "vor", "nach", "und", "zwischen") else STAY),
    (R(r"(?<![\w.,])(?:\+\d\d ?|0)\d{1,4}(?:[ /-]+\d{2,})+(?![\w,.]\d)"), lambda m: ("plus " if m.group()[0] == "+" else "") + ", ".join(digits(x, "de") for x in re.findall(r"\d+", m.group()))),
    (R("(" + NUM_DE + ") ?(?:(€|EUR|Euro) ?)?[-–] ?(" + NUM_DE + r") ?(€|EUR|Euro)(?!\w)"), lambda m: number_de(m[1]) + " bis " + money_de(m[3], m[4]) if m[2] in (None, m[4]) and "," not in m[1] + m[3] and _up(m[1], m[3], ",") else STAY),
    (R(r"((?<![\w.,/:)])[-\u2212])([€$£]) ?(" + NUM_DE + r")(?!\w|[.,]\d)"), lambda m: "minus " + money_de(m[3], m[2])), (R(r"((?<![\w.,/:)])[-\u2212])(" + NUM_DE + r") ?(€|EUR|Euro)(?!\w)"), lambda m: "minus " + money_de(m[2], m[3])),
    (R(HERE + "(" + NUM_DE + r") ?(?:(Mio\.|Mrd\.|Tsd\.|Millionen|Million|Milliarden) ?)?(€|EUR|Euro|\$|£|CHF)(?!\w)"), lambda m: money_de(m[1], m[3], m[2])),
    (R(r"([€$£]) ?(" + NUM_DE + r")(?!\w|[.,]\d)"), lambda m: money_de(m[2], m[1])),
    (R(HERE + "(" + NUM_DE + r") ?(Mio\.|Mrd\.|Tsd\.)"), lambda m: big_de(m[1], m[2])),
    (R(HERE + r"(\d{1,4}) ?%ig(e[rnsm]?)?\b"), lambda m: de(int(m[1])) + "prozentig" + (m[2] or "")), (R(HERE + "(?:" + NUM_DE + r") ?%\w+"), lambda m: STAY),
    (R(r"(?<![\w.,-])\d{4}(?:[ -]\d{4}){2,}(?![\w-])"), lambda m: ", ".join(digits(x, "de") for x in re.findall(r"\d+", m.group()))),
    (R(HERE + r"(\d+) (1/2|1/4|3/4)(?![\w/])"), lambda m: STAY), (R(r"(?<![\w./])\d+(?: \d+)?/\d+(?![\w/])"), lambda m: STAY), (R(r"\d+ ?[½¼¾]"), lambda m: STAY),
    (R("(" + NUM_DE + ") ?(?:(" + _U_DE + ") ?)?[-–] ?(" + NUM_DE + r") ?(" + _U_DE + r")(?![\w/°])"), lambda m: number_de(m[1]) + " bis " + unit_de(m[3], m[4]) if m[2] in (None, m[4]) and _up(m[1], m[3], ",") else STAY),
    (R(ALONE + "(" + NUM_DE + r") ?(" + _U_DE + r")(?![\w/°])"), lambda m: "minus " * bool(m[1]) + unit_de(m[2], m[3])),
    (R(r"\bz\. ?B\."), lambda m: "zum Beispiel"), (R(r"\bd\. ?h\."), lambda m: "das heißt"), (R(r"\bu\. ?a\."), lambda m: "unter anderem"), (R(r"\bu\. ?U\."), lambda m: "unter Umständen"), (R(r"\bi\. ?d\. ?R\."), lambda m: "in der Regel"), (R(r"\bo\. ?ä\."), lambda m: _dot(m, "oder ähnlich")),
    (R(r"\bbzw\."), lambda m: "beziehungsweise"), (R(r"\busw\."), lambda m: _dot(m, "und so weiter")), (R(r"\betc\."), lambda m: _dot(m, "et cetera")), (R(r"\bca\.", re.I), lambda m: "zirka"), (R(r"\binkl\."), lambda m: "inklusive"), (R(r"\bevtl\."), lambda m: "eventuell"), (R(r"\bggf\."), lambda m: "gegebenenfalls"),
    (R(r"\bvgl\.", re.I), lambda m: "vergleiche"), (R(r"\bDr\.(?= )"), lambda m: "Doktor"), (R(r"\bProf\.(?= )"), lambda m: "Professor"), (R(r"\bHr\.(?= )"), lambda m: "Herr"), (R(r"\bFr\.(?= [A-ZÄÖÜ][a-zäöü])"), lambda m: "Frau"), (R(r"\bSt\.(?= [A-ZÄÖÜ])"), lambda m: "Sankt"),
    (R(r"\bNr\. ?(?=\d)"), lambda m: "Nummer "), (R(r"\bTel\.(?=[: ])"), lambda m: "Telefon"), (R(r"\bS\. (?=\d)"), lambda m: "Seite "), (R(r"\bAbs\. (?=\d)"), lambda m: "Absatz "), (R(r"\b([A-ZÄÖÜ][a-zäöüß]+)str\.(?=\W|$)"), lambda m: _dot(m, m[1] + "straße")), (R(r"\bStr\.(?=\W|$)"), lambda m: _dot(m, "Straße")),
    (R(r"(?<![\w.,])(\d{1,3})\.( und | oder | bis |, )(\d{1,3})\.(?= [a-zäöüA-ZÄÖÜ])"), two_nths),
    (R(r"(?<![\w.,\-\u2212])(\d{1,3})\.(?= [a-zäöüA-ZÄÖÜ]|\s*$|\s*\n)"), nth_or_end),
    (R(HERE + "(" + NUM_DE + ") ?[-–] ?(" + NUM_DE + r")(?![\w/-]|[.,:]\d)"), lambda m: number_de(m[1]) + " bis " + number_de(m[2]) if float(m[1].replace(".", "").replace(",", ".")) < float(m[2].replace(".", "").replace(",", ".")) < BIG else None),
    (R(HERE + r"(1[1-9]\d\d)" + THERE), lambda m: de_year(int(m[1]))),
    (R(r"(?<![\w.,/:)-])[-−](" + NUM_DE + ")" + THERE), lambda m: number_de(m[1]) and "minus " + number_de(m[1])),
    (R(HERE + "(" + NUM_DE + ")" + THERE), lambda m: STAY if m[1] == "1" or re.fullmatch(r"\d{7,}", m[1]) else number_de(m[1])),                 # "1 Apfel": ein or eine, the voice knows better
]


RULES = {"en": CODES + RULES_EN, "de": CODES + RULES_DE}


def spoken(text, lang):
    """The same text with words instead of signs; lang = what tongue() said. It never fails: at worst the text comes back as it was."""
    if lang not in ("en", "de") or not re.search(r"[\d.%€$£#]", text):
        return text
    try:
        return _run(RULES[lang], text)
    except Exception:
        return text
