# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""real Windows programs from plain words. The model writes one window (xaml) and what it does (C#); a tested frame (appkit\\) does the rest.
Built with the C# compiler that is part of every Windows, tried out where nobody sees it (appkit\\Tester.cs), repaired, and only then handed over:
<output>\\programs\\<Name>\\<Name>.exe, with its source beside it. A change starts from that source; the last version that worked is kept."""
import filing, base64, filecmp, hashlib, html, html.parser, json, os, re, shutil, subprocess, tempfile, threading, time, uuid, winreg
import xml.etree.ElementTree as ET
import aim
import spans
import board
import csharp
import sys, types
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "appcore"))
import starters          # finished, tested programs to begin with
import core_trip, core_way as way          # programs that are described instead of written, on a tested core
import trip
import nogo

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.join(HERE, "appkit")
NOWIN = 0x08000000 | 0x4000          # no black window, below normal speed class
BUILDS, TRIES = 4, 4                 # rounds: errors from the compiler, faults from the try-out
K = None

# Is this a wish for a program? Strict: a request, then directly "a ... program", and the program is the thing that is wanted, not a word in passing
# ("a poem about an app", "a cover letter for a software job"). Missing one costs little, the model can still make a program by itself.
_PROG = r"(?:apps?|applications?|programs?|programme|software|programm|anwendung|programmchen|programa|programita|aplicaci[o\u00f3]n|app|logiciel|programme|application|programma|programmino|applicazione|aplicativo|applicatie|programmaatje)"
_TOOL = r"(?:tools?|utility|widget|werkzeug|herramienta|outil|strumento|ferramenta)"
_THING = r"(?:[\w-]*(?:converter|timer|calculator|note ?pad|notes|reminder|tracker|clock|organi[sz]er|player|viewer|editor|planner|manager|counter|renamer|diary|journal|game|stopwatch|to-?do list|rechner|umrechner|uhr|wecker|notizbuch|zettel|spiel|tagebuch|conversor|calculadora|convertisseur|calculatrice))"
_NOT = r"(?!(?:about|for|of|to|in|on|with|that|which|what|how|from|by|like|as|and|or|the|an?|my|your|this|\u00fcber|f\u00fcr|von|zu|mit|als|dass|was|wie|und|oder|der|die|das|sobre|para|de|que|con|sur|pour|avec|qui|su|per|di|over|voor|van|met)(?![\w-]))"
_WORDS = r"(?:" + _NOT + r"[\w'-]+,?\s+){0,6}?"
_END = r"(?=\s*(?:$|[.,;:!?()\n]|\s[\u2013-]|\b(?:as|als|machen|bauen|schreiben|erstellen|programmieren|geben|for|that|to|which|with|where|so|on|in|i|we|you|it|like|called|named|and|or|please|using|when|who|whose|f\u00fcr|das|die|der|den|dem|mit|zum|zur|um|wo|womit|worin|namens|und|bitte|auf|para|que|con|donde|y|llamad\w|pour|qui|avec|o\u00f9|et|per|che|dove|e|com|onde|voor|die|dat|met|waar|en)\b))"
_START = r"(?:^|[.!?,;:\n]\s*|\b(?:please|you|and|then|now|hey|hi|hello|ok|okay|also|just|bitte|du|sie|mal|und|jetzt|hallo|por favor|puedes|podr\u00edas|s'il te pla\u00eet|peux-tu|pourrais-tu|puoi|pode|kun je|kan je)\s+)"
_ASKS = [  # request + article, one line for each language
    r"(?:^|[.!?\n])\s*(?:(?:hi|hey|hello|ok(?:ay)?|so|just)\b[\s,!]*)*(?=[^.!?\n]*\b(?:pls|plz|please|for me)\b)(?![^.!\n]*\?)(?![\s\S]*\b(?:recommend\w*|suggest\w*|which|best|buy|download\w*|existing|exists?)\b)(?:please\s+|pls\s+)?an?\s+",          # "a simple app to log my workouts pls"
    _START + r"(?:make|build|create|write|code|develop|program|design|give)\s+(?:(?:me|us|for me)\s+)?(?:(?:an?|another|one|some|two)\s+|(?=(?:\w+ )?software\b))",
    r"\b(?:i|we)\s*(?:'d|\s+would)?\s*(?:really\s+|just\s+|also\s+)?(?:need|want|like)\s+(?:to have\s+|to get\s+)?(?:you\s+to\s+(?:make|build|create|write)\s+(?:me\s+)?)?(?:an?|another)\s+",
    _START + r"(?:mach|mache|bau|baue|erstell|erstelle|schreib|schreibe|programmier\w*|entwickle|entwickel)\s+(?:(?:mir|uns|bitte|mal|doch)\s+)*(?:eine?n?|noch eine?n?)\s+",
    r"\bich\s+(?:brauche?|m\u00f6chte|will|h\u00e4tte gern\w*)\s+(?:bitte\s+|gerne?\s+|noch\s+)?eine?n?\s+", r"\b(?:kannst|k\u00f6nntest|w\u00fcrdest)\s+du\s+(?:mir\s+|uns\s+|bitte\s+)*eine?n?\s+",
    _START + r"(?:haz(?:me)?|crea(?:me)?|cr\u00e9ame|escr\u00edbeme|hacer?(?:me)?|construye(?:me)?|programa(?:me)?)\s+una?\s+", r"\b(?:necesito|quiero|quisiera)\s+una?\s+",
    r"\b(?:peux-tu|pourrais-tu|pouvez-vous|tu peux)\s+(?:me\s+|nous\s+)?(?:faire|cr\u00e9er|\u00e9crire|construire)\s+une?\s+", r"\b(?:puoi|potresti)\s+(?:farmi|crearmi|fare|creare|scrivermi)\s+(?:una?\s+|un')", r"\b(?:puedes|podr\u00edas)\s+(?:hacer|crear|escribir)(?:me)?\s+una?\s+", _START + r"(?:fais|cr\u00e9e|\u00e9cris|construis|d\u00e9veloppe|faire|cr\u00e9er)(?:-moi)?\s+une?\s+", r"\b(?:j'ai besoin d'|je veux |je voudrais |il me faut )une?\s+",
    _START + r"(?:fammi|creami|crea|scrivimi|fare|creare)\s+(?:una?|un')\s*", r"\b(?:voglio|vorrei|mi serve)\s+(?:una?\s+|un')", _START + r"(?:fa\u00e7a|crie|cria|escreva|fazer|criar)(?:-me)?\s+uma?\s+", r"\b(?:preciso de|quero)\s+uma?\s+",
    _START + r"(?:maak|bouw|schrijf|maken)\s+(?:me\s+|mij\s+|voor mij\s+)?een\s+", r"\bik\s+(?:wil|heb)\s+(?:graag\s+)?een\s+"]
_OTHERS = re.compile("(?i)(?:\u0441\u0434\u0435\u043b\u0430\\w*|\u0441\u043e\u0437\u0434\u0430\\w*|\u043d\u0430\u043f\u0438\u0448\u0438\\w*|\u043d\u0443\u0436\u043d[\u0430\u043e])\\s+(?:(?!\u043e\\b|\u043e\u0431\\b|\u043f\u0440\u043e\\b|\u0434\u043b\u044f\\b)\\w+\\s+){0,3}(?:\u043f\u0440\u043e\u0433\u0440\u0430\u043c\u043c[\u0443\u0430]|\u043f\u0440\u0438\u043b\u043e\u0436\u0435\u043d\u0438\u0435)(?!\\w)"
                     "|(?:\u30a2\u30d7\u30ea|\u30bd\u30d5\u30c8|\u30d7\u30ed\u30b0\u30e9\u30e0)\u3092?(?:\u4f5c|\u3064\u304f)|(?:\u505a|\u5199|\u5236\u4f5c|\u5f00\u53d1|\u521b\u5efa)(?:\u4e00\u4e2a|\u4e2a)[^\uff0c\u3002,.\u7684\u5173]{0,10}(?:\u7a0b\u5e8f|\u8f6f\u4ef6|\u5e94\u7528)(?!\u5458)"
                     "|(?:\uc571|\ud504\ub85c\uadf8\ub7a8)(?:\uc744|\ub97c)?\\s*(?:\ud558\ub098\\s*)?\ub9cc\ub4e4|(?:zr\u00f3b|stw\u00f3rz|napisz|potrzebuj\u0119)\\s+(?:mi\\s+)?(?:\\w+\\s+){0,2}(?:program|programik|aplikacj\u0119)\\b(?!\\s+(?:o|dla)\\b)|\\bbana\\s+(?:bir\\s+)?(?:\\w+\\s+){0,3}(?:program\u0131?|uygulamas?\u0131?)\\s+(?:yap|yaz|olu\u015ftur)")
_ASK = [re.compile(r"(?i)" + a + r"(?P<what>" + _WORDS + _PROG + r")" + _END + r"(?P<rest>[^.!?\n]*)") for a in _ASKS]
_ASK_TOOL = [re.compile(r"(?i)" + a + r"(?P<what>" + _WORDS + _TOOL + r")" + _END + r"(?P<rest>[^.!?\n]*)") for a in _ASKS]
_ASK_THING = [re.compile(r"(?i)" + a + r"(?P<what>" + _WORDS + _THING + r")" + _END + r"(?P<rest>[^.!?\n]*)") for a in _ASKS]
HERE = re.compile(r"\bWindows\b|(?i:\bfor windows (?:pc|computer|1[01])\b|\b(?:its|an|a|ihrem|eigene[mn]) own window\b|\beigene[mn] fenster\b|\bdesktop (?:app|program)|\.exe\b|\b(?:for|on) my (?:pc|computer|laptop)\b|\bf\u00fcr (?:meinen|den) (?:pc|computer|laptop|rechner)\b|\b(?:para|pour|per) (?:mi|mon|il mio) (?:pc|ordenador|ordinateur|computer)\b)")
WORK = re.compile(r"(?i)\b(files?|folders?|photos?|pictures?|text|names?|rename|convert|calculat|count|track|number|password|clipboard|time|minutes|notes?|list|pc|computer|windows|desktop|dateien?|ordner|bilder|fotos?|umbenenn\w*|umrechn\w*|berechn\w*|z\u00e4hl\w*|zeit)\w*")
NOT_ONE = re.compile(r"(?i)\b(web|website|webseite|webapp|html|browser|android|iphone|ios|ipad|phones?|handy|m\u00f3vil|smartphone|mobile|python|javascript|bash|powershell|excel|spreadsheet)\b|\b(?:job|loan|visa|college|university|grant|patent|rental|scholarship|membership|passport) application")
EVENT = re.compile(r"(?i)\b(workouts?|training\w*|fitness|exercise|weight loss|muscle|weeks|tv|radio|study|diet|loyalty|weddings?|school|concert|conference|festival|funeral|ceremony|theat(?:er|re)|exchange|space|degree|hochzeit\w*|\w*(?:abend|feier|fest)|schul\w*|konzert\w*|abnehmen|boda|mariage)\b")          # "a program" can also be a plan or a leaflet
QUESTION = re.compile(r"(?i)^\W*(?:what|how|why|which|who|where|when|is|are|do|does|did|was|were|should|would an?|will an?|has|have|was|wie|warum|welche\w*|wer|wo|wann|ist|sind|gibt|qu\u00e9|c\u00f3mo|cu\u00e1l\w*|por qu\u00e9|comment|pourquoi|quel\w*|qu'est|est-ce|come|perch\u00e9|quale|hoe|waarom|welke)\b")

_LANG = r"(?:python|rust|c\+\+|cpp|golang|java|javascript|js|typescript|node(?:\.?js)?|react(?: native)?|next\.?js|electron|tauri|vue|angular|svelte|flutter|django|flask|fastapi|kotlin|(?-i:Swift)|php|ruby|perl|lua|bash|powershell|vba|vbscript|vb\.net|visual basic|autohotkey|tkinter|pyqt|qt|pygame|unity|godot|unreal|arduino|html5?|css|sql|matlab|delphi|pascal|cobol|fortran|haskell|scala|elixir|dart)"
# C, R, D and Go are also a drive, a vitamin, a plan and a verb: only right after "in" or "with", or right before "code" and the like
_SHORT = (r"(?<!temperature )(?<!degrees )(?<!scale )(?<!song )(?<!chord )\b(?:in|using|with|mit|en|avec|con|met)\s+(?:plain |pure |modern |simple )?(?-i:C|R|D|Go)(?![\w#+:/\\-]|\s*:|\s+(?:drive|disk|partition|laufwerk|major|minor|sharp|flat|dur|moll)\b)"
          r"|(?:^|[.!?\n]\s*|\b(?:an?|the|my|some|small|simple|short|little|this|write|in|eine?n?|un|una)\s+)(?-i:C|R|D|Go)[\s-](?:code|program|programm|script|source|project|library|compiler)\b(?!\s+(?:my|the|a|an|me)\b)")
_PATH = r"[\"'\u201c]?(?:[a-z]:[\\/]|\\\\\w|~/|/(?:home|usr|mnt|opt|srv)/)"
_SOURCE = r"(?:py|pyw|js|jsx|ts|tsx|html?|css|bat|cmd|ps1|sh|java|jar|cpp|cc|c|h|rs|go|php|rb|pl|lua|vbs|ahk|cs|csproj|sln|ipynb|apk|ino|sql)"
ELSE = re.compile(r"(?i)" + _SHORT + r"|\b(?:in|with|using|via|mit|en|avec|con|em|met)\s+(?:plain |pure |modern |simple )?" + _LANG + r"(?![\w#+-])|(?<![\w.])" + _LANG + r"[\s-]+(?:\w+\s+)?(?:programm?\w*|apps?|applications?|scripts?|tools?|code|projects?|games?|bots?|macros?|sketch\w*|bibliothek|library|module?)\b"
                  r"|\b(?:as|als|into|como|comme|come)\s+(?:an?\s+|eine?\s+|une?\s+|single\s+|one\s+)*\.?" + _SOURCE + r"[\s-]+(?:file|script|datei|archivo|fichier)\b|(?<!\w)\." + _SOURCE + r"[\s-]+(?:file|script|datei)\b(?=\s*(?:$|[.!?,]))"
                  r"|\b(?:discord|telegram|slack|twitch|whatsapp|chat)[\s-]*bots?\b|\b(?:arduino|raspberry|esp32|microcontroller)\b|\b(?:console|terminal|command[\s-]?line|cli|konsolen?)[\s-]*(?:programm?\w*|apps?|applications?|tools?|anwendung|utility)\b"
                  r"|\b(?:excel|word|outlook|office)[\s-]+(?:macros?|add-?ins?)\b|\bmacros?\s+(?:for|in|f\u00fcr|para|pour)\s+(?:my\s+)?(?:excel|word|outlook|office)\b|\b(?:batch|shell)[\s-]*(?:file|script|datei)s?\b|\b(?:browser|chrome|firefox|vs ?code)[\s-]+(?:extension|plug-?in|add-?on)s?\b"
                  r"|\b(?:in|into|to|im|zu|en|dans)\s+(?:this|the (?:current|open|same)|our|diese[mnrs]?|este|ce)\s+(?:\w+\s+)?(?:project|folder|repo|repository|codebase|workspace|projekt|ordner|proyecto|carpeta|projet|dossier)\b"
                  r"|\b(?:apps?|programm?\w*|applications?|tools?|code|project|source|repo|repository|website|script)\b,?(?:\s+in c#)?(?:\s+(?:is|lies|sits|lives|stands|steht|liegt|ist|est\u00e1|est))?\s+(?:in|at|under|unter|en|dans|im|into|from)\s+(?:the folder\s+|my folder\s+|folder\s+)?" + _PATH)
# a hint of something else: too little to say it is no program, enough not to stop the model from writing files
MAYBE = re.compile(r"(?i)(?<![\w])" + _PATH + r"|(?<!\w)[\w-]*\." + _SOURCE + r"\b|(?<![\w.])" + _LANG + r"(?![\w#+-])|\b(?:this|current|diese[mnrs]?)\s+(?:\w+\s+)?(?:project|folder|repo\w*|codebase|projekt|ordner)\b|\b(?:script|macro|bot|website|web ?page|html|page|repo|repository|codebase|source code)s?\b")


def start(k):
    global K
    K = k


def wanted(words):
    """Does this ask for a program for the PC? (a web page, a phone app, a training program or a text about an app is something else)"""
    w = (words or "").strip()
    if len(w) > 1500:          # something pasted in: the wish stands at its beginning or its end
        w = w[:400] + "\n" + w[-400:]
    if not w or QUESTION.search(w) or ELSE.search(w):
        return False
    if _OTHERS.search(w):
        return True
    here = bool(HERE.search(w))
    for kind, rxs in (("program", _ASK), ("thing", _ASK_THING), ("tool", _ASK_TOOL)):
        for rx in rxs:
            for m in rx.finditer(w):
                if kind == "thing" and not here or kind == "tool" and not (here or WORK.search(m.group("rest"))):
                    continue
                around = re.sub(r"(?i)\b(?:to|into|from|nach|zu)\s+(?:an? )?excel\b", "", m.group("what") + " " + " ".join(m.group("rest").split()[:9]))          # "exports to Excel" is still a program
                if here or not NOT_ONE.search(around) and not (re.search(r"(?i)\bprogram\w*$", m.group("what")) and EVENT.search(around)):
                    return True
    return False


def compiler():
    w = os.environ.get("WINDIR", r"C:\Windows")
    return next((p for p in (os.path.join(w, "Microsoft.NET", f, "v4.0.30319", "csc.exe") for f in ("Framework64", "Framework")) if os.path.isfile(p)), None)


# ---------------------------------------------------------------- the window: known slips of small models are put right, line by line
EVENTS = set("Click Checked Unchecked Indeterminate SelectionChanged TextChanged ValueChanged Loaded Unloaded Closing Closed Activated Deactivated ContentRendered SizeChanged StateChanged LocationChanged KeyDown KeyUp PreviewKeyDown PreviewKeyUp TextInput PreviewTextInput MouseDown MouseUp MouseMove MouseEnter MouseLeave MouseWheel PreviewMouseWheel MouseLeftButtonDown MouseLeftButtonUp MouseRightButtonDown MouseRightButtonUp PreviewMouseDown PreviewMouseUp PreviewMouseMove PreviewMouseLeftButtonDown PreviewMouseLeftButtonUp PreviewMouseRightButtonDown MouseDoubleClick GotFocus LostFocus GotKeyboardFocus LostKeyboardFocus DropDownOpened DropDownClosed Drop DragEnter DragLeave DragOver PreviewDragOver PreviewDrop SelectedDateChanged SelectedItemChanged Expanded Collapsed ScrollChanged Scroll PasswordChanged CellEditEnding RowEditEnding CurrentCellChanged BeginningEdit PreparingCellForEdit LoadingRow Sorting AutoGeneratingColumn SourceUpdated TargetUpdated DataContextChanged Initialized IsVisibleChanged LayoutUpdated Opened ContextMenuOpening ToolTipOpening DragStarted DragDelta DragCompleted SubmenuOpened SubmenuClosed MediaEnded MediaOpened RequestNavigate Navigated Tick".split())
PANELS = set("StackPanel Grid WrapPanel DockPanel UniformGrid Canvas VirtualizingStackPanel".split())
STYLED = set("Button ToggleButton TextBox PasswordBox RichTextBox Label CheckBox RadioButton ComboBoxItem ComboBox ListBoxItem ListBox ListViewItem ListView TreeView TreeViewItem DataGrid DataGridColumnHeader DataGridCell ProgressBar Slider TabItem TabControl GroupBox Expander Menu MenuItem StatusBar DatePicker ToolTip ScrollBar GridViewColumnHeader".split())
KEYS = {"Primary", "Quiet", "Danger", "Title", "Hint", "Card", "Focus", "ListLook"}
FITS = {"Primary": "^Button$", "Quiet": "^Button$", "Danger": "^Button$", "Title": "^TextBlock$", "Hint": "^TextBlock$", "Card": "^Border$"}
BRUSH = {"Back", "Panel", "Raised", "Field", "Text", "Soft", "Line", "Hover", "Good", "Bad", "Accent", "OnAccent", "Chosen"}
NAMED = {"white": "ffffff", "black": "000000", "gray": "808080", "grey": "808080", "lightgray": "d3d3d3", "darkgray": "a9a9a9", "dimgray": "696969", "whitesmoke": "f5f5f5", "gainsboro": "dcdcdc", "silver": "c0c0c0", "slategray": "708090", "ghostwhite": "f8f8ff", "aliceblue": "f0f8ff", "snow": "fffafa", "lightslategray": "778899", "darkslategray": "2f4f4f"}
TAG = re.compile(r"""<!--.*?-->|<!\[CDATA\[.*?\]\]>|<\?.*?\?>|<(/?)([A-Za-z_][\w.:-]*)((?:\s+[\w.:-]+\s*=\s*(?:"[^"]*"|'[^']*'))*)(\s*)(/?)>""", re.S)
ATTR = re.compile(r"""(\s+)([\w.:-]+)(\s*=\s*)("[^"]*"|'[^']*')""", re.S)


def _grey(v):
    """A colour without colour (white, greys, black, near them) -> how light 0..1, else None."""
    v = v.strip().lower(); h = NAMED.get(v) or (v[1:] if re.fullmatch(r"#[0-9a-f]{3}|#[0-9a-f]{6}|#[0-9a-f]{8}", v) else None)
    if not h:
        return None
    h = "".join(c * 2 for c in h) if len(h) == 3 else h[-6:]; r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return (r + g + b) / 3 if max(r, g, b) - min(r, g, b) < 0.13 else None


def window(text, colours=False):
    """-> (xaml, [(name, type)], [(event, method, type, line)], [faults])"""
    text = text.replace("\r\n", "\n").strip("\ufeff\n "); text = re.sub(r"^<\?xml[^>]*\?>", "", text); faults, fields, events, stack = [], [], [], []
    text = re.sub(r"""\s+xmlns:k\s*=\s*("[^"]*"|'[^']*')""", lambda m: "\n" * m.group().count("\n"), text)       # the model may have made up an address
    text = re.sub(r"<Window\b", '<Window xmlns:k="kit"', text, count=1)
    text = re.sub(r"&(?!(?:\w+|#\d+|#x[0-9a-fA-F]+);)", "&amp;", text)
    try:
        ET.fromstring(text)
    except ET.ParseError as e:
        ln = e.position[0]; return text, [], [], ["MainWindow.xaml(%d): %s. That line: %s" % (ln, str(e).split(":")[0], (text.split("\n") + [""] * 2)[ln - 1].strip()[:160])]
    keys = set(re.findall(r'x:Key="(\w+)"', text)) | KEYS | BRUSH

    def tag(m):
        if m.group(2) is None:
            return m.group(0)
        name, close = m.group(2), m.group(5)
        if m.group(1):
            while stack and stack.pop() != name:
                pass
            return m.group(0)
        line, root = text.count("\n", 0, m.start()) + 1, not stack; inside = any(x.endswith("Template") or x == "Style" for x in stack); at = {a.group(2): a.group(4)[1:-1] for a in ATTR.finditer(m.group(3))}
        if not close:
            stack.append(name)
        do, extra = [], ""

        def attr(a):
            ws, n, eq, q = a.groups(); v = q[1:-1]; keep = a.group(0); nl = "\n" * ws.count("\n")
            if n == "x:Class" or n.startswith("d:") or n.startswith("mc:") or n in ("xmlns:d", "xmlns:mc"):
                return nl
            if n.startswith("xmlns:") and (v == "kit" or v.startswith("clr-namespace:") and "assembly=" not in v):
                return '%s%s="clr-namespace:KryoApp;assembly=@ME@"' % (ws, n)
            if n.split(".")[-1] == "Ticked" and re.fullmatch(r"[A-Za-z_]\w*", v):          # the box in the row: its method is checked like every other
                events.append(("Click", v, "CheckBox", line)); return "%sk:On.Ticked=%s" % (ws, q)
            if n.split(".")[-1] in EVENTS and re.fullmatch(r"[A-Za-z_]\w*", v) and not (n == "Expanded"):
                do.append("%s:%s" % (n.split(".")[-1], v)); events.append((n.split(".")[-1], v, name, line)); return nl
            if n in ("Name", "x:Name") and not inside:
                fields.append((v, name))
            if n in ("PlaceholderText", "Placeholder", "Watermark", "Hint"):
                return '%sk:On.Hint=%s' % (ws, q)
            if n == "DisplayMemberPath" and name == "GridViewColumn":
                return "%sDisplayMemberBinding=\"{Binding %s}\"" % (ws, v)
            if n in ("VerticalScrollBarVisibility", "HorizontalScrollBarVisibility") and name in ("ListBox", "ListView", "TreeView", "ComboBox"):
                return "%sScrollViewer.%s=%s" % (ws, n, q)
            if n == "Spacing":
                return '%sk:On.Gap=%s' % (ws, q)
            if n in ("RowSpacing", "ColumnSpacing", "LetterSpacing", "TextTransform", "CharacterSpacing", "Elevation") or root and n in ("Icon", "AllowsTransparency", "WindowStyle"):
                return nl
            if n == "Padding" and name in PANELS:
                return nl if "Margin" in at else "%sMargin=%s" % (ws, q)
            if n == "CornerRadius" and name != "Border":
                return "%sk:On.Round=%s" % (ws, q) if name == "Button" else nl
            if n == "Text" and name in ("Button", "Label", "CheckBox", "RadioButton") and "Content" not in at:
                return "%sContent=%s" % (ws, q)
            if n == "Source" and name == "Image" and "{" not in v:
                return nl
            r = re.fullmatch(r"\{(Static|Dynamic)Resource\s+(?:ResourceKey=)?(\w+)\}", v)
            if r and r.group(2) not in keys:
                return nl
            if r and n == "Style" and r.group(2) in FITS and not re.search(FITS[r.group(2)], name) and r.group(2) not in re.findall(r'x:Key="(\w+)"', text):
                return nl          # a button's look on a text box: Windows would refuse to start
            if r and r.group(2) in BRUSH and r.group(1) == "Static":
                return "%s%s=\"{DynamicResource %s}\"" % (ws, n, r.group(2))
            if not colours and n in ("Background", "Foreground", "BorderBrush", "CaretBrush", "Fill", "Stroke"):
                g = _grey(v); own = _grey(at.get("Background", "")) is None and at.get("Background", "") not in ("", "Transparent") and "{" not in at.get("Background", "")
                if g is not None:
                    if n == "Foreground" and own:
                        return keep          # white words on a coloured button stay white
                    if root or name in STYLED and n != "Fill":
                        return nl
                    return '%s%s="{DynamicResource %s}"' % (ws, n, {"Background": "Panel", "Foreground": "Soft" if 0.3 < g < 0.75 else "Text", "CaretBrush": "Text", "Fill": "Soft"}.get(n, "Line"))
                if root:
                    return nl
            return keep
        body = ATTR.sub(attr, m.group(3))
        if name == "EventSetter" and at.get("Event") and at.get("Handler"):
            events.append((at["Event"], at["Handler"], "FrameworkElement", line)); return '<Setter Property="k:On.Do" Value="%s:%s"%s>' % (at["Event"], at["Handler"], "/" if close else "")
        if name == "Style" and "BasedOn" not in at:
            typ = re.sub(r"\{x:Type\s+(\w+)\}", r"\1", at.get("TargetType", ""))
            if typ in STYLED:
                extra = ' BasedOn="{StaticResource {x:Type %s}}"' % typ
        if do:
            extra += ' k:On.Do="%s"' % ";".join(do)
        return "<%s%s%s%s%s>" % (name, body, extra, m.group(4), close)
    out = TAG.sub(tag, text)
    if not re.match(r"\s*(<!--.*?-->\s*)*<Window\b", out, re.S):
        faults.append("MainWindow.xaml: the outermost element must be <Window>.")
    return out, fields, events, faults


# ---------------------------------------------------------------- the code
USING = "System System.Runtime.CompilerServices System.Collections.Generic System.Collections.ObjectModel System.ComponentModel System.Diagnostics System.Globalization System.IO System.Linq System.Text System.Text.RegularExpressions System.Threading.Tasks System.Windows System.Windows.Controls System.Windows.Controls.Primitives System.Windows.Data System.Windows.Documents System.Windows.Input System.Windows.Media System.Windows.Media.Animation System.Windows.Media.Imaging System.Windows.Shapes System.Windows.Threading".split()
KIT_NAMES = "Frame On Look Store Json Places Ask Opener Old".split()
SWAP = [(r"\b(?:Microsoft\.Win32|System\.Windows\.Forms|WinForms|Forms)\.(OpenFileDialog|SaveFileDialog|OpenFolderDialog|FolderBrowserDialog)\b", r"\1"), (r"\bSystem\.Windows\.(MessageBox|Clipboard)\.", r"\1."), (r"\bSystem\.Windows\.Controls\.PrintDialog\b", "PrintDialog"),
        (r"(==|!=)\s*(?:(?:System\.Windows\.)?(?:WinForms|Forms)\.)?DialogResult\.(?:OK|Yes)\b", r"\1 true"), (r"\b(?:System\.Diagnostics\.)?Process\.Start\s*\(", "KryoApp.Opener.Open("), (r"\b(?:System\.)?Environment\.GetFolderPath\s*\(", "KryoApp.Places.Get("),
        (r"\b(?:System\.)?AppDomain\.CurrentDomain\.BaseDirectory\b|\b(?:System\.)?AppContext\.BaseDirectory\b", "KryoApp.Store.Folder"), (r"(?m)^(\s*)using\s+(?:\w+\s*=\s*)?(?:System\.Windows\.Forms|System\.Drawing(?:\.\w+)*|CommunityToolkit[\w.]*|Microsoft\.WindowsAPICodePack[\w.]*|Microsoft\.Extensions[\w.]*)\s*;", r"\1"),
        (r"\bApplication\.Current\.Shutdown\s*\(\s*\)", "Application.Current.MainWindow.Close()")]


def code(text):
    """-> C# 5 in the frame's own namespace, line for line"""
    t = csharp.five(text.strip("\ufeff"))
    for a, b in SWAP:
        t = re.sub(a, b, t)
    # numbers as people write them and folders that don't open: the frame's tested ones instead of the bare ones, on the same line
    t = re.sub(r"(?<![\w.])(?:System\.)?(?:decimal|double|float|int|long|Decimal|Double|Single|Int32|Int64)\.TryParse\(", "KryoNum.TryParse(", t)
    t = re.sub(r"(?<![\w.])(?:System\.IO\.)?Directory\.((?:Get|Enumerate)(?:Files|Directories))\(", r"KryoFiles.\1(", t); t = re.sub(r"(?<!KryoFiles)\.(?:Get|Enumerate)Files\((?=[^()]*,\s*(?:System\.IO\.)?SearchOption\.AllDirectories\s*\))", ".AllFiles(", t)
    m = re.search(r"\bnamespace\s+([\w.]+)", t)
    if m:
        t = re.sub(r"\bnamespace\s+[\w.]+", "namespace KryoApp", t); own = m.group(1)
        t = re.sub(r"(?m)^(\s*)using\s+%s(\.\w+)*\s*;" % re.escape(own), r"\1", t) if own != "KryoApp" else t
    else:
        t = "namespace KryoApp { " + t + "\n}"
    t = re.sub(r"\b(?<!partial )class\s+MainWindow\b", "partial class MainWindow", t); t = re.sub(r"\bpartial\s+partial\b", "partial", t)
    for n in KIT_NAMES:               # its own class with a name of the frame: its own one gets another name
        if re.search(r"\b(class|struct|enum)\s+%s\b" % n, t):
            t = re.sub(r"(?<![\w.\"])%s(?![\w\"])" % n, n + "_", t)
    use = [u for u in USING] + (["System.Threading"] if re.search(r"\b(Thread|CancellationToken\w*|Interlocked|SemaphoreSlim|Monitor|Mutex)\b", t) and "System.Timers" not in t else [])
    head = " ".join("using %s;" % u for u in use) + ("" if re.search(r"using\s+Path\s*=", t) else " using Path = System.IO.Path;")
    return "%s\n#line 1 \"MainWindow.xaml.cs\"\n%s" % (head, t)


def glue(fields, events, own):
    """What Visual Studio would write by itself: the names in the window as fields, and InitializeComponent."""
    out, seen = [], set()
    for n, t in fields:
        if n not in seen and not re.search(r"\b%s\s+%s\s*(;|=)" % (re.escape(t), re.escape(n)), own):
            seen.add(n); out.append((n, t))
    typ = lambda t: "KryoApp." + t.split(":")[1] if ":" in t else t
    s = " ".join("using %s;" % u for u in USING) + "\nnamespace KryoApp { public partial class MainWindow {\n" + "".join("    internal %s %s;\n" % (typ(t), n) for n, t in out)
    if not re.search(r"\bvoid\s+InitializeComponent\s*\(", own):
        s += "    void InitializeComponent() { Frame.Load(this, \"MainWindow.xaml\"); %s }\n" % " ".join("%s = (%s)Frame.Find(this, \"%s\");" % (n, typ(t), n) for n, t in out)
    done = set()          # lets the compiler check that every event finds its method, in the right form
    s += "    void Wires_() {\n"
    for ev, meth, t, line in events:
        if (ev, meth, t) not in done and ":" not in t:
            done.add((ev, meth, t)); base = "this" if t == "Window" else "(new %s())" % t if t != "FrameworkElement" else None
            if base and not (ev == "Click" and t in PANELS | {"Border"}):
                s += "#line %d \"MainWindow.xaml\"\n        { var q_ = %s; q_.%s += %s; }\n" % (line, base, ev, meth)
    return s + "#line default\n    }\n} }\n"


HINT = {"CS0103": "This name exists nowhere. If it is something in the window, give it that x:Name in the xaml; else declare it.", "CS0117": "This member doesn't exist in .NET Framework 4. Do it another way.", "CS1061": "This member doesn't exist on that type in .NET Framework 4 / WPF. Do it another way.", "CS0246": "This type isn't available. Use only .NET Framework 4 and WPF, or write the class yourself.",
        "CS0123": "The method behind this event needs the right form, for example (object sender, RoutedEventArgs e).", "CS1002": "Maybe newer C# than version 5: write it the old way.", "CS1525": "Maybe newer C# than version 5 (switch expression, range, tuple, pattern): write it the old way.", "CS1003": "Maybe newer C# than version 5: write it the old way.", "CS1513": "A bracket is missing, or this is newer C# than version 5.",
        "CS1501": "No version of this method takes that many arguments.", "CS1503": "Convert the value to the needed type first.", "CS0029": "Convert the value to the needed type first.", "CS0266": "Convert the value to the needed type first, for example == true for a bool?.", "CS0165": "Give it a first value.", "CS0111": "This method is there twice: remove one.", "CS0102": "This name is there twice: remove your own declaration, names from the xaml are declared for you.",
        "CS0104": "Write the full name, for example System.Windows.Controls.Image.", "CS0234": "This namespace isn't in .NET Framework 4. Do it another way.", "CS1985": "await is not allowed inside catch in C# 5: set a flag and do it after the catch.", "CS4014": "", "CS0019": "Compare values of the same type.", "CS0128": "This name is used twice in the same method: rename one.", "CS0136": "This name is used twice in the same method: rename one."}
REFS = "PresentationFramework PresentationCore WindowsBase System.Xaml System System.Core System.Xml System.Xml.Linq System.Data System.Web.Extensions System.Net.Http System.IO.Compression System.IO.Compression.FileSystem System.Numerics System.Drawing System.Management System.Security Microsoft.CSharp Microsoft.VisualBasic System.Speech WindowsFormsIntegration System.Windows.Controls.Ribbon UIAutomationProvider UIAutomationTypes".split()


NOW = threading.local()       # .stop = has the person pressed Stop?


def _ends(cmd, seconds, cwd=None):
    """A short program without a window -> (code, what it said). Stop ends it at once."""
    stop, end = getattr(NOW, "stop", None) or (lambda: False), time.time() + seconds
    with tempfile.TemporaryFile() as out:
        p = subprocess.Popen(cmd, cwd=cwd, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, creationflags=NOWIN)
        try:
            while p.poll() is None:
                if stop():
                    raise K.StoppedByUser()
                if time.time() > end:
                    raise subprocess.TimeoutExpired(cmd[0], seconds)
                time.sleep(0.05)
        finally:
            if p.poll() is None:
                p.kill(); p.wait(10)
        out.seek(0)
        return p.returncode, out.read().decode("utf-8", "replace")


def csc(folder, out, sources, more=()):
    exe = compiler()
    if not exe:
        raise RuntimeError("no compiler")
    lib = os.path.dirname(exe); refs = []
    for r in REFS + (["UIAutomationClient"] if "Tester.cs" in sources else []):
        p = next((x for x in (os.path.join(lib, r + ".dll"), os.path.join(lib, "WPF", r + ".dll")) if os.path.isfile(x)), None)
        refs += ['/r:"%s"' % p] if p else []
    with open(os.path.join(folder, "build.rsp"), "w", encoding="utf-8-sig") as f:
        f.write("\n".join(["/nologo /optimize+ /codepage:65001 /utf8output /warn:0 /platform:anycpu /preferreduilang:en-US", '/out:"%s"' % out] + refs + list(more) + ['"%s"' % s for s in sources]))
    return _ends([exe, "/noconfig", "@build.rsp"], 120, folder)


class Blocked(Exception):
    """Windows itself doesn't let new unsigned programs start on this PC. Nothing the model could repair."""


def blocked():
    """Is Windows' Smart App Control on? Only looked at, never changed."""
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\CI\Policy") as k:
            return winreg.QueryValueEx(k, "VerifiedAndReputablePolicyState")[0] == 1
    except OSError:
        return False


def tester():
    """The try-out program, built once on this PC."""
    src = os.path.join(KIT, "Tester.cs")
    with open(src, "rb") as f:
        h = hashlib.sha256(f.read()).hexdigest()[:12]
    d = os.path.join(getattr(K, "DATA", None) or tempfile.gettempdir(), "appkit"); exe = os.path.join(d, "Tester-%s.exe" % h)
    if not os.path.isfile(exe):
        os.makedirs(d, exist_ok=True); w = tempfile.mkdtemp(prefix="kryo-kit-")
        try:
            shutil.copy2(src, w); rc, said = csc(w, "Tester.exe", ["Tester.cs"], ["/target:exe"])
            if rc:
                raise RuntimeError("the try-out can't be built: " + "\n".join(l for l in said.splitlines() if "error" in l)[:900])
            shutil.copy2(os.path.join(w, "Tester.exe"), exe + ".new"); os.replace(exe + ".new", exe)
        finally:
            shutil.rmtree(w, ignore_errors=True)
    return exe


def safe_name(n):
    n = re.sub(r"[^\w \-]", "", str(n or ""), flags=re.U).strip()[:40].strip()
    return n if n and not re.fullmatch(r"(?i)con|prn|aux|nul|com\d|lpt\d", n) else "My program"


def tables(xaml):
    """k:On.Columns makes a table of a ListView. The model wrote ListBox: the same thing with another name, so it gets the right one."""
    out, at = "", 0
    for m in re.finditer(r"<ListBox\b(?=[^<>]*\bk:On\.Columns=)([^<>]*)>", xaml):
        if m.start() < at:
            continue
        out += xaml[at:m.start()] + "<ListView" + m.group(1) + ">"; at = m.end()
        if not m.group(1).rstrip().endswith("/"):
            e = xaml.find("</ListBox>", at)
            if e >= 0:
                out += xaml[at:e].replace("ListBox.", "ListView.") + "</ListView>"; at = e + len("</ListBox>")
    return out + xaml[at:]


# what the rows of a table can be without a class of its own: files, programs, pairs
KNOWN = set("TotalSize TotalFreeSpace AvailableFreeSpace DriveType DriveFormat VolumeLabel IsReady RootDirectory StartTime Responding Name FullName Length Extension DirectoryName Directory LastWriteTime CreationTime LastAccessTime Exists Attributes Key Value Count Id ProcessName MainWindowTitle Date Day Month Year Text Content Item Item1 Item2 Item3 Item4 Item5 Tag".split())


def columns(xaml, own):
    """Every column shows a property that is there. "Old Name" means OldName: put right by itself. One that is nowhere leaves its cells empty and nobody hears of it: a fault. -> (xaml, [faults])"""
    has = set(re.findall(r"\bpublic\s+(?:virtual\s+|override\s+|static\s+)?[\w.<>?\[\], ]+?\s+(\w+)\s*(?:\{\s*(?:get|set|private|internal)|=>)", own)); loose = set(re.findall(r"[{,]\s*(\w+)\s*=(?!=)", " ".join(re.findall(r"(?s)\bnew\s*\{(.*?)\}", own))))
    fields = set(re.findall(r"\bpublic\s+[\w.<>?\[\]]+\s+(\w+)\s*(?:;|=(?!>))", own)); faults, even = [], lambda s: re.sub(r"[\W_]+", "", s).lower(); by = {}
    for n in has | loose:
        by.setdefault(even(n), n)

    def table(m):
        out = []
        for one in [x.strip() for x in html.unescape(m.group(2)).split(";") if x.strip()]:
            head, eq, path = one.rpartition("="); path, colon, form = path.partition(":"); path = path.strip(); steps = path.split("."); name, unit, last = head.rpartition("=")
            if unit and name.strip() and last.strip():
                head = "%s (%s)" % (name.strip(), last.strip())
                if form.strip().upper().startswith("C") and re.match(r"(?:[lL]|ml|km|cm|mm|m|kg|g|kWh|Wh|W|kW|kcal|%|\u00b0C?|h|min|s)(?:\s*/\s*\d*\s*\w+)?\Z", last.strip()) and not re.search(r"(?i)[$\u20ac\u00a3\u00a5]|price|cost|money|rent|total|paid|preis|kosten|betrag|miete|geld|wage|salary|tariff|(?:hour|hourly|day|daily|pay)[ ._]?rate|\brate\b|(?<![ct]of)fee(?!d|l|t)|lohn|gehalt|tarif|geb\u00fchr", name + " " + path):
                    colon = form = ""
                one = head + "=" + path + colon + form
            if path and all(s in has | loose | KNOWN for s in steps):
                out.append(one); continue
            if even(path) in by:
                out.append("%s=%s%s" % (head.strip() or path, by[even(path)], colon + form)); continue
            faults.append('MainWindow.xaml(%d): the column "%s" of the table shows nothing: no entry has a property %s.%s' % (xaml[:m.start()].count("\n") + 1, one, path, " It is a field: make it a property with { get; set; }." if path in fields else " There are: %s. Write it as Heading=Property." % ", ".join(sorted(has)[:20]) if has else " Give the class of the entries public properties with { get; set; }."))
            out.append(one)
        return m.group(1) + html.escape("; ".join(out)) + m.group(3)          # "Food &amp; drink" is one heading, not two
    for h in re.findall(r'\bk:On\.Ticked\s*=\s*"(\w+)"', xaml):          # the box has changed the entry already
        b = re.search(r"(?s)\bvoid\s+%s\s*\([^)]*\)(.*?)(?=\bvoid\s+\w+\s*\(|\Z)" % h, own); t = re.search(r"\b(\w+\.\w+)\s*=\s*!\s*\1\b", b.group(1)) if b else None
        if t:
            faults.append("MainWindow.xaml.cs: %s turns %s over, but the frame has already set it when the box was clicked. Leave that line out: only save and show the new count." % (h, t.group(1)))
    for m in re.finditer(r"""<\w+\b[^<>]*?\bk:On\.Sort\s*=\s*"([^"]*)"[^<>]*>""", xaml):
        line = xaml[:m.start(1)].count("\n") + 1; name = re.search(r"""\bx:Name\s*=\s*"(\w+)\"""", m.group(0))
        for one in re.split("[,;]", m.group(1)):
            if one.strip() and one.split()[0].split(".")[0] not in has | loose | (KNOWN - {"Date"} if re.search(r"\b(?:FileInfo|DirectoryInfo|DriveInfo|Process)\b", own) else set()):
                faults.append('MainWindow.xaml(%d): k:On.Sort="%s", but no entry has a property %s. Write the property, and desc behind it for the newest or biggest first: k:On.Sort="Date desc".' % (line, m.group(1), one.split()[0]))
        at = (r"%s\.SelectedIndex\b" % name.group(1)) if name else ""; at = "(?:%s)" % "|".join([at] + [r"%s\b" % x for x in re.findall(r"\b(\w+)\s*=\s*" + at, own)]) if at else ""
        if at and re.search(r"(?<!\bItems)\[\s*%s\s*\]|(?<!\bItems)\.(?:RemoveAt|ElementAt|Insert)\(\s*%s" % (at, at), own):
            faults.append("MainWindow.xaml.cs: %s is shown in order, so %s.SelectedIndex is not the place in your list. Use %s.SelectedItem." % ((name.group(1),) * 3))
    return re.sub(r"""(\bk:On\.Columns\s*=\s*")([^"]*)(")""", table, xaml), faults


def build(p, folder):
    """p = {"name", "icon", "color", "xaml", "code", "keep"} -> (exe, []) or (None, [faults in words for the model])"""
    name = safe_name(p["name"]); asked, empty = columns(tables(p["xaml"]), p["code"]); xaml, fields, events, faults = window(asked, p.get("keep")); faults = faults + empty
    for ev, meth, _, line in events:
        if not re.search(r"\b%s\s*\(" % re.escape(meth), p["code"]):
            faults.append('MainWindow.xaml(%d): %s="%s", but there is no method %s in the code.' % (line, ev, meth, meth))
    if faults:
        return None, faults
    put = lambda f, t: open(os.path.join(folder, f), "w", encoding="utf-8", newline="\n").write(t)
    own = code(p["code"]); put("MainWindow.xaml", xaml); put("Own.cs", own); put("Glue.cs", glue(fields, events, own))
    for f in ("Frame.cs", "Theme.xaml", "app.manifest"):
        shutil.copy2(os.path.join(KIT, f), folder)
    core = ["Core.cs", "CoreWindow.cs"] if way.CALL in p["code"] else []
    for f in core:
        shutil.copy2(os.path.join(os.path.dirname(way.__file__), f), folder)
    color = p.get("color") if re.fullmatch(r"#[0-9A-Fa-f]{6}", p.get("color") or "") else "#3B6FE0"; q = lambda s: s.replace("\\", "\\\\").replace('"', '\\"')
    put("Info.cs", 'using System.Reflection; [assembly: AssemblyTitle("%s")] [assembly: AssemblyProduct("%s")] [assembly: AssemblyDescription("Made with KryoSuite")] [assembly: AssemblyVersion("1.0.0.0")] [assembly: AssemblyMetadata("accent", "%s")] [assembly: AssemblyMetadata("keep", "%s")] [assembly: System.Runtime.Versioning.TargetFramework(".NETFramework,Version=v4.7.2")]' % (q(name), q(name), color, q(p.get("id") or name)))
    try:
        _ends([tester(), "icon", (p.get("icon") or name[0]).strip()[:4], color, os.path.join(folder, "icon.ico")], 60)
    except (OSError, subprocess.TimeoutExpired):
        pass                                 # no icon of its own then
    ico = os.path.join(folder, "icon.ico")
    rc, said = csc(folder, name + ".exe", ["Frame.cs", "Info.cs", "Glue.cs", "Own.cs"] + core, ["/target:winexe", "/win32manifest:app.manifest", "/resource:MainWindow.xaml,MainWindow.xaml", "/resource:Theme.xaml,Theme.xaml"] + (["/win32icon:icon.ico", "/resource:icon.ico,icon.ico"] if os.path.isfile(ico) and os.path.getsize(ico) > 500 else []))
    if rc == 0:
        return os.path.join(folder, name + ".exe"), []
    out, seen = [], set(); lines = {"MainWindow.xaml.cs": p["code"].replace("\r\n", "\n").split("\n"), "MainWindow.xaml": p["xaml"].replace("\r\n", "\n").strip("\ufeff\n ").split("\n")}
    for m in re.finditer(r"(?m)^(?:.*[\\/])?([\w.]+)\((\d+),\d+\): error (CS\d+): (.*)$", said):
        f, ln, no, what = m.group(1), int(m.group(2)), m.group(3), m.group(4).strip()
        if (f, ln, no) in seen:
            continue
        seen.add((f, ln, no)); here = lines.get(f); hint = "Delete this whole line and everything that uses it. Saving is only Store.Save(\"notes\", list) and Store.Load(\"notes\", new List<Note>())." if re.search(r"Json|Serializ|Newtonsoft", what) else HINT.get(no, "")
        out.append("%s line %d: %s%s%s" % (f, ln, what, "\n    that line: " + here[ln - 1].strip()[:200] if here and 0 < ln <= len(here) else "", "\n    hint: " + hint if hint else ""))
    return None, out[:12] or ["The compiler said: " + said.strip()[:800]]


def try_out(exe, steps, again, folder, stop=lambda: False, saved=None, find=None, way=None):
    """Starts it where nobody sees it. -> what Tester.cs found, "kept" = a copy of what it had saved after the steps.
    saved = such a copy from another version: it begins with that, and the entries with the words in find have to be there and usable ("moved": what each button did to them)."""
    if blocked():
        raise Blocked()
    t = os.path.join(folder, "try-%d" % int(time.time() * 1000)); os.makedirs(t); open(os.path.join(t, "kryo-test"), "w").close()
    if subprocess.run(["icacls", t, "/setintegritylevel", "(OI)(CI)L"], capture_output=True, creationflags=NOWIN).returncode:      # the only folder it may write in
        return {"tester": "the throwaway folder can't be set apart", "pics": []}      # never tried out without that protection
    if saved:
        shutil.copytree(saved, os.path.join(t, "AppData"))
    spec, res = os.path.join(folder, "spec.json"), os.path.join(folder, "result.json")
    if os.path.exists(res):
        os.remove(res)
    with open(spec, "w", encoding="utf-8") as f:
        json.dump({"exe": exe, "folder": t, "steps": steps, "again": again, "kept": t + "-kept", **({"find": find} if find is not None else {}), **({"trip": way} if way else {})}, f, ensure_ascii=False)
    try:
        run_, t0 = subprocess.Popen([tester(), "run", spec, res], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NOWIN), time.time()
        while run_.poll() is None:          # Stop and a game don't wait for the try-out; the program being tried ends with it
            if stop() or time.time() - t0 > 200:
                run_.kill(); run_.wait(10)
                if stop():
                    raise K.StoppedByUser()
                raise subprocess.TimeoutExpired("try-out", 200)
            time.sleep(0.1)
        with open(res, encoding="utf-8-sig") as f:
            r = json.load(f)
    except (OSError, ValueError, subprocess.TimeoutExpired) as e:
        if getattr(e, "winerror", 0) == 4551:
            raise Blocked()
        r = {"tester": type(e).__name__}
    if re.search(r"\bprogram 4551\b", str(r.get("tester") or "")):
        raise Blocked()
    if any(x.startswith("FOREVER") for x in r.get("faults") or []):          # it can go with the Delete key or a right click: nothing the try-out sees
        own = ""
        for n in ("MainWindow.xaml", "Own.cs"):
            if os.path.isfile(os.path.join(os.path.dirname(exe), n)):
                with open(os.path.join(os.path.dirname(exe), n), encoding="utf-8") as f:
                    own += f.read()
        if re.search(r"ContextMenu|Key\.Delete", own):
            r["faults"] = [x for x in r["faults"] if not x.startswith("FOREVER")]
    r["kept_in"] = t + "-kept" if os.path.isdir(t + "-kept") else None
    r["dropped"] = open(os.path.join(t, "dropped.txt"), encoding="utf-8-sig").read().split("\n") if os.path.isfile(os.path.join(t, "dropped.txt")) else []
    r["pics"] = [os.path.join(t, x) for x in ("picture2.png", "picture1.png", "picture3.png") if os.path.isfile(os.path.join(t, x))]
    return r


# ---------------------------------------------------------------- talking with the model
def read(answer, old=None):
    """The model's answer -> the program. Changes come as OLD/NEW pieces or as whole files."""
    p = dict(old or {}); answer = re.sub(r"(?s)<think>.*?</think>", "", answer or "")
    head = answer.split("```")[0]
    for k, rx in (("name", r"(?m)^\W*NAME\W*:\s*(.+)$"), ("icon", r"(?m)^\W*ICON\W*:\s*(\S+)"), ("color", r"(?mi)^\W*COLOU?R\W*:\s*`?(#[0-9a-f]{6})")):
        m = re.search(rx, head)
        if m and not (old and p.get(k)):
            p[k] = m.group(1).strip(" *`\"")
    for k, rx in (("steps", r"(?ms)^\W*CHECK\W*:?\s*$(.*?)(?=^\W*AGAIN\b|\Z)"), ("again", r"(?ms)^\W*AGAIN\W*:?\s*$(.*?)\Z")):
        m = re.search(rx, head)
        if m:
            got = []
            for l in m.group(1).splitlines():
                q = re.match(r"\W*(type|press|see|wait|select|click)\s+(.+)", l.strip(), re.I)
                if q:
                    w, rest = q.group(1).lower(), q.group(2).strip().strip("`"); a = re.split(r"\s*=\s*", rest, maxsplit=1)
                    got.append([w, a[0].strip(" \"'`"), a[1].strip().strip("\"'`")] if w in ("type", "select") and len(a) == 2 else ["press" if w == "select" else w, rest.strip(" \"'`.") if w != "see" else re.sub(r"""^(["'`])(.*)\1$""", r"\2", rest.strip())])
            p[k] = got[:16]
    names = set(re.findall(r'Name="(\w+)"', answer + (old or {}).get("xaml", "")))
    for k in ("steps", "again"):
        p[k] = [s for s in (_step(s, names) for s in p.get(k) or []) if s]
    fixed = 0; bad = []
    for old_, new in re.findall(r"(?s)<{4,}[^\n]*\n(.*?)\n?={4,}[^\n]*\n(.*?)\n?>{4,}[^\n]*", answer):
        for k in ("code", "xaml"):
            hit = _swap(p.get(k, ""), old_, new)
            if hit is not None:
                p[k] = hit; fixed += 1; break
        else:
            bad.append(old_.strip()[:120])
    for lang, body in re.findall(r"(?s)```[ \t]*([\w#+.]*)[^\n]*\n(.*?)(?:\n```|\Z)", answer):
        if "<<<<" in body:
            continue
        if re.search(r"<Window\b", body) and "</Window>" in body:
            p["xaml"] = body[body.index("<Window"):body.rindex("</Window>") + 9]; fixed += 1
        elif re.search(r"\bclass\s+MainWindow\b", body) and body.count("{") <= body.count("}") + 1:
            p["code"] = body; fixed += 1
    p["_fixed"], p["_lost"] = fixed, bad
    return p


def _step(s, names):
    """One line of a check, as it was meant: "PickButton, choose a folder" -> PickButton; pressing Yes in a question box happens by itself."""
    s = list(s)
    if s[0] == "press" and re.match(r"\w+\s+=\s+\S", s[1]):
        s = ["type"] + re.split(r"\s+=\s+", s[1], maxsplit=1)
    if s[0] in ("press", "type", "select") and s[1] not in names:
        hit = next((w for w in re.findall(r"\w+", s[1]) if w in names), None)
        if hit:
            s[1] = hit
        elif re.match(r"(?i)(yes|ok|ja|no|cancel)\b", s[1]):
            return None
    if s[0] == "see":
        q = re.findall(r"[\"\u201c]([^\"\u201d]{2,})[\"\u201d]", s[1])
        if len(q) == 1 and not re.match(r"[\"\u201c]", s[1]):
            s[1] = q[0]
        s[1] = re.sub(r"(?i)\s+(?:is\s+)?(?:in|on|at|under|inside) the (?:list|window|table|box|preview|status\w*|bottom|top)\b.*$", "", s[1]) or s[1]
    return s


def _swap(text, old, new):
    if not old.strip():
        return None
    if text.count(old) == 1:
        return text.replace(old, new)
    a, b = [l.strip() for l in old.strip("\n").split("\n")], text.split("\n"); s = [l.strip() for l in b]       # spaces at the line starts differ
    hits = [i for i in range(len(b) - len(a) + 1) if s[i:i + len(a)] == a]
    return "\n".join(b[:hits[0]] + [new] + b[hits[0] + len(a):]) if len(hits) == 1 else None


def shown(p):
    return "MainWindow.xaml:\n```xml\n%s\n```\nMainWindow.xaml.cs:\n```csharp\n%s\n```" % (p["xaml"].strip(), p["code"].strip())


PIECES = """Answer only with the places that change, each exactly like this (OLD copied letter for letter from the file, a few whole lines, enough to be found only once):
<<<<<<< OLD
the lines as they are now
=======
the lines as they should be
>>>>>>> NEW
If a file needs many changes, give that whole file again instead in a ```xml or ```csharp block. Nothing else in your answer."""


def guide():
    with open(os.path.join(KIT, "guide.txt"), encoding="utf-8") as f:
        return f.read()


def ask(model, text, pics=(), room=9000, limit=None):
    c = [{"type": "text", "text": text}] + [{"type": "image_url", "image_url": {"url": u}} for u in pics] if pics else text
    return K.quick(model, c, room, **({"limit": limit} if limit else {})) or ""


def size(p):
    """Room for a correction: the whole program once more and a bit. A small model that repeats itself is stopped there and not minutes later."""
    return min(9000, (len(p["xaml"]) + len(p["code"])) // 3 + 1500)


def words_of(f):
    """A fault of the try-out in words the model can work with."""
    more = {"NO START": "Look at the constructor and at handlers that run while the window is being built (SelectionChanged, TextChanged, ValueChanged run before all fields are there: check for null).", "NO WINDOW": "The constructor probably waits for something.", "PREVIEW": "Work the new name out in one place only and use exactly that name when the file is changed (is the ending added twice?).", "CHECK": "Either the program is wrong or the CHECK step is: put right whichever is wrong. After see comes only text that stands in the window letter for letter, never a description of it, and never 0 or nothing: if nothing happened, the check has to fill in the boxes first.", "CLOCK": "Remember the end time as a DateTime and show end minus DateTime.Now at every tick; never count ticks.", "LOOK": "Make the window bigger or let the layout wrap.", "OLDER": "Right after loading, give every new property of an entry a value that makes sense when it is 0 or an empty date (for example if (p.Days <= 0) p.Days = 7;). If 0 really is right for older entries, change nothing.", "OLD": "Keep the Store keys and the names and types of the properties as they were, and right after loading give every new property a value that makes sense for older entries: there it is 0, null or an empty date.", "NOTHING": "Connect it to code that does what it promises, or say in the window why there is nothing to do.", "CUT": "The window grows and scrolls by itself, so the cause is inside: a fixed Width or Height, or too little room around it. Take the fixed size away or make it bigger, or give the text TextWrapping=\"Wrap\".", "FOREVER": "Add the buttons Remove and Change for the chosen row below the list, as in the example. Keep everything else.", "BLANK": "Every column in k:On.Columns needs the exact name of a public property with { get; set; } of the entries, written as Heading=Property, and the ItemsSource has to be the list with these entries.", "TIMES": "Read the number with decimal.TryParse(box.Text, out n), nothing else, and don't take commas or points out of it before.", "SHORT": "TimeSpan.Minutes is only what is left over from the full hours. Show (int)t.TotalMinutes, or the hours too.", "ORDER": "Sort the entries by their date before one is compared with the one before it, and work the differences out again after every change. For a first one there is no difference.", "DATE": "Show the day and month that were chosen: work out the next date with new DateTime(year, month, Math.Min(day, DateTime.DaysInMonth(year, month))) and give back exactly that month.", "COMES BACK": "Save the list after removing, too, not only after adding.", "HIDDEN": "Name its property in k:On.Columns of the list, or show it beside the list when an entry is chosen.", "DEAD": "Connect the buttons to code that does what they promise, and show the result in the window."}
    return f + next((" " + v for k, v in more.items() if f.startswith(k)), "")


CHANCE = re.compile(r"\bnew Random\b|\bRandomNumberGenerator\b|\bNewGuid\b")
TICKS = re.compile(r"(?i)\b(?:tick|check|cross)(?:ing|ed|s)?\s+(?:(?:it|them|things?|items?|this|that|each|every|one|stuff|(?:the )?(?!(?:day|week|hour|month|morning|evening|shift|holiday|\w+day)s? )\w+)\s+)?off\b|\bto tick\b|\btick(?:ed|ing)? ?(?:box(?:es)?|it|them|things?|what|which|each|every|when|as)\b|\bcheck ?(?:list|box(?:es)?)\b|\babhak\w*|\bcheckliste|\bhaken\b")


def by_wish(p, r, words):
    """What only the wish can tell: they want to tick things off and there is nothing to tick. -> [faults]"""
    return ["LOOK: they want to tick things off, and in the window there is nothing to tick. Give the entries a public bool with { get; set; } (for example Packed), show it as a column in k:On.Columns, and add k:On.Ticked=\"PackedBox_Click\" to the ListView: then every row has a box to click. PackedBox_Click(object sender, RoutedEventArgs e) saves and shows the new count."] if TICKS.search(words or "") and re.search(r"<(?:ListView|ListBox|DataGrid|ItemsControl)\b", p.get("xaml") or "") and not re.search(r"On\.Ticked|<(?:CheckBox|ToggleButton|DataGridCheckBoxColumn)\b|new CheckBox\b", (p.get("xaml") or "") + (p.get("code") or "")) else []


def rank(r):
    """Fewer is better: what a person would run into first."""
    f = r.get("faults") or []
    return sum({"NO": 100, "CRASH": 60, "HANGS": 60, "GONE": 40, "DEAD": 40, "EMPTY": 80, "CLOSE": 30, "ERROR": 20, "CHECK": 20, "CLOCK": 40, "OLD": 40, "COMES": 20, "BLANK": 40, "TIMES": 40, "SHORT": 40, "ORDER": 20, "DATE": 40, "CUT": 20, "NOTHING": 20, "PREVIEW": 40, "TRIP": 20}.get(re.split(r"[ :]", x)[0], 3) for x in f) + (200 if r.get("tester") else 0)


CHECKS = """This Windows program is ready:
%s

It was made for this request:
%s

Write a short try-out for a machine: the most important thing a person does with it, 2 to 6 steps, one a line, in exactly these forms:
type <x:Name of a box> = <text>
press <x:Name of a button>
see <text the window then shows, letter for letter>
First type into every box the button needs. The see line repeats something that was typed and now shows up somewhere else, such as in the list. Don't delete anything. These names exist: %s
If things are kept, add a line AGAIN: and below it one see line for what must still be there after closing and opening it.
Answer:
CHECK:"""


def names_of(xaml):
    return re.findall(r'Name="(\w+)"', xaml)


def with_new(p, old):
    """The try-out of a changed program: the steps from before, and every new text box is filled in before the first button is pressed. -> (steps, again, the text that has to turn up)"""
    steps, again = [list(s) for s in old.get("steps") or []], [list(s) for s in old.get("again") or []]; had = set(names_of(old.get("xaml") or "")); new, text = [], ""
    for rest in re.findall(r"<TextBox\b([^<]*?)/?>", p["xaml"]):
        n = re.search(r'Name="(\w+)"', rest)
        if not n or n.group(1) in had or re.search(r"(?i)search|find|filter|such|IsReadOnly=.True|\bText=.[^\"{]", rest):          # a search box would hide the list, a box with something in it is filled already
            continue
        about = n.group(1) + " " + rest
        if re.search(r"(?i)date|datum|fecha|when|YYYY", about):
            new.append(["type", n.group(1), "2026-01-15"])
        elif re.search(r"(?i)num|count|amount|min|hour|days|age\b|price|cost|size|year|percent|rate|qty|quantity|pages", about):
            new.append(["type", n.group(1), "7"])
        else:
            text = "Sample words"; new.append(["type", n.group(1), text])
    at = next((i for i, s in enumerate(steps) if s[0] == "press"), None)
    if not new or at is None:
        return steps, again, ""
    return steps[:at] + new[:6] + steps[at:] + ([["see", text]] if text else []), again + ([["see", text]] if text and again else []), text


def odd(p):
    """Does the check use names the window doesn't have, or is there none at all?"""
    names = set(names_of(p["xaml"])); s = p.get("steps") or []
    return not any(x[0] == "see" for x in s) or any(x[0] in ("press", "type") and x[1] not in names and x[1] not in p["xaml"] for x in s)


MEANT = """A person asked for this Windows program:
%s

A machine tried it out with these steps:
%s

When it opened, the window showed: %s

The expectations below were guesses, written before anyone had seen the program. Now it is known what the window really showed at that moment. For each number decide:
GUESS = the program did its work, only the guess was wrong: it is said in other words, rounded or written differently, in two places (a number in a box, its unit in a list), it is the right answer for what was really chosen in the lists, or it is a detail the person never asked for.
PROGRAM = the program itself failed: nothing useful happened, the result is missing, empty or wrong, or it complains or asks for something first although the steps gave everything. For a button that changed nothing: PROGRAM when it should have done something, GUESS when there was nothing for it to do.

%s

If the window shows something that was worked out (a sum, a conversion, a date, a count), work it out yourself first, from what is in the boxes and lists, and compare. Is it not the same? Then PROGRAM, whatever was expected.

For each number write one line: the number, what the window shows, what you worked out, then the word GUESS or PROGRAM.
Example: 1. shows the total 12.50; 4.50 + 8.00 = 12.50, the same - GUESS
Example: 2. shows 3 days; from 1 May to 8 May is 7 days, not the same - PROGRAM"""
SOFT = ("CHECK", "NOTHING")


def meant(model, p, r, words):
    """Only a guessed text or a quiet button is wrong: what was really visible decides. Everything else (no start, crash, cut off, clock, dead, not kept) always counts."""
    faults = r.get("faults") or []; typed = [s[2] for s in p.get("steps") or [] if s[0] == "type" and len(s) > 2 and len(s[2]) > 2]
    lost = lambda f: f.startswith("CHECK after") and any('"%s" should' % t.lower() in f.lower() for t in typed)          # typed in, meant to be kept, gone: never a matter of words
    ask_ = [f for f in faults if f.startswith(SOFT) and ". Visible is: " in f and not lost(f)]
    if not ask_ or any(not f.startswith(SOFT + ("LOOK",)) or lost(f) for f in faults):
        return faults                       # something is wrong anyway
    steps = "\n".join(" ".join([s[0], " = ".join(s[1:])]) for s in (p.get("steps") or []) + ([["then", "close it and open it again"]] + p["again"] if p.get("again") else []))
    said = ask(model, MEANT % (words, steps, str(r.get("before") or "")[:900], "\n".join("%d. %s" % (i + 1, f[:1500].replace("should be visible now, but it isn't. Visible is:", "was expected. The window showed:")) for i, f in enumerate(ask_))), (), 500)
    fine = {int(m.group(1)) for m in re.finditer(r"(?m)^\W*(\d+)\b(.*)$", said) if re.findall(r"\b(GUESS|PROGRAM)\b", m.group(2))[-1:] == ["GUESS"]}
    return [f for f in faults if f not in ask_ or ask_.index(f) + 1 not in fine]


def _entries(folder):
    """What a program had saved: {file: its list of entries}."""
    out = {}
    for top, _, files in os.walk(folder or ""):
        for f in files:
            if f.endswith(".json") and f not in ("window.json", "look.json"):
                try:
                    with open(os.path.join(top, f), encoding="utf-8-sig") as x:
                        v = json.load(x)
                except (OSError, ValueError):
                    continue
                out[f] = [e for e in v if isinstance(e, dict)] if isinstance(v, list) else [v] if isinstance(v, dict) else []
                if isinstance(v, list) and v and not out[f]:
                    out[f] = [{"": e} for e in v]
    return out


def before_change(old, folder, stop):
    """What the version before saves in its own try-out: never the person's own data. -> {"saved", "find"} or {} when it keeps nothing."""
    d = tempfile.mkdtemp(prefix="old-", dir=folder); exe, _ = build(old, d)
    r = try_out(exe, old.get("steps") or [], old.get("again") or [], d, stop=stop) if exe else {}
    if not r.get("kept_in") or not any(_entries(r["kept_in"]).values()):
        return {}
    lost = [f for f in r.get("faults") or [] if f.startswith("CHECK after")]
    return {"saved": r["kept_in"], "find": [s[1] for s in old.get("again") or [] if s[0] == "see" and not any('"%s" should' % s[1] in f for f in lost)][:3]}


def _needs(code, k):
    """Is 0 (or an empty date) wrong in this property? Only when it is reckoned with, or by its name; a price or a number of pages may be 0, and what the code looks after itself is fine."""
    k = re.escape(k)
    if re.search(r"\b%s\s*(?:<=|<|==|!=|>=|>)\s*(?:[01]\b|DateTime\.MinValue|default)|\b%s\.(?:Year|Ticks)\b" % (k, k), code):
        return False
    return bool(re.search(r"[/%%]\s*(?:\(\w+\)\s*)?(?:\w+\.)*%s\b|\b(?:Add|From)(?:Days|Hours|Minutes|Seconds|Months|Years)\([^;]*\b%s\b" % (k, k), code) or re.search(r"(?i)days|hours|minutes|months|weeks|interval|every|period|duration|date|tage|stunden|datum", k))


def older(exe, p, r, was, d, stop):
    """Does the changed program still work with what the version before saved? One run: first the old entries, then a new one. r = its own try-out. -> faults"""
    find = [w for w in was["find"] if ["see", w] in (p.get("again") or [])]          # only what the new one shows for its own entries, too
    o = try_out(exe, p.get("steps") or [], [], d, stop=stop, saved=was["saved"], find=find)
    p["dropped"] = list(dict.fromkeys(x.strip() for x in o.get("dropped") or [] if x.strip()))[:4]
    if o.get("tester"):
        return []
    bad = [f if f.startswith("OLD") else "OLD: with the entries saved by the version before: " + f for f in o.get("faults") or [] if f.startswith(("OLD", "NO ", "CRASH", "ERROR", "HANGS"))]
    dead = sorted(k for k, v in (o.get("fresh") or {}).items() if v)          # did nothing with an old entry, but does something with a new one
    if not bad and dead:
        bad.append("OLD: an entry saved by the version before is chosen and %s pressed: nothing changes. With a new entry it works." % " or ".join('"%s"' % k for k in dead))
    if bad:
        return bad
    new, now, was_ = _entries(r.get("kept_in")), _entries(o.get("kept_in")), _entries(was["saved"]); zero = lambda v: v in (0, "/Date(-62135596800000)/", "0001-01-01T00:00:00") and not isinstance(v, bool)
    for f, had in was_.items():
        names = {k for e in had for k in e}; empty = sorted(k for k in {k for e in now.get(f) or [] for k, v in e.items() if k not in names and zero(v)} & {k for e in new.get(f) or [] for k, v in e.items() if not zero(v) and v is not None} if _needs(p["code"], k))
        if empty:
            bad.append("OLDER: entries saved by the version before have nothing in %s (it is 0 or an empty date there), a new entry has a value." % ", ".join(empty))
    return bad


LOOKS = """A person asked for this program:
%s

This picture shows its window as it really looks. Is something clearly wrong with how it looks: words cut off or unreadable, things on top of each other, buttons without words, a big part of the window empty although something belongs there? Matters of taste don't count: plain colours, much free space, an empty list, a button that looks like plain words are all fine.
Last line: FINE   or   WRONG: <what exactly, in one sentence>"""


MISSING = """A person asked for this Windows program, in their own words:
%s

This is the finished program:
%s

Which things the person asked for are NOT in the code? How it looks doesn't count, and neither does what they took back later or what is about something else. Write nothing about what is there. For each thing that is not there one line: the person's own words for it, copied letter for letter in quotes (2 to 8 words), then MISSING.
Example: "write down where they are" - MISSING
If nothing is missing, write only: ALL THERE"""


def missing(say, words, p):
    """What the person asked for and the finished program doesn't have, in their own words. Words they never said don't count. One short question, a minute at most."""
    even = lambda s: re.sub(r"\W+", " ", s).strip().casefold()
    said = say(MISSING % (words, shown(p)), (), 300, 60) or ""; out = []
    for l in said.splitlines():
        m = re.search(r"[\"\u201c\u201e](.+)[\"\u201d\u201c]\W*(?:is\s+)?\**MISSING\b", l)
        if m and len(even(m.group(1))) > 2 and even(m.group(1)) in even(words) and m.group(1).strip() not in out:
            out.append(m.group(1).strip()[:90])
    return out[:12]


def saw(p, r):
    """What the try-out really saw, in plain sentences: only this and the code prove that something is in it."""
    out = ["The program was started and its window opened. Words in the window at first: %s." % str(r.get("before") or "")[:900]]; label = {}
    for rest in re.findall(r"<\w+\b([^<>]*)>", p.get("xaml") or ""):
        n, c = re.search(r'Name="(\w+)"', rest), re.search(r'(?:Content|k:On\.Hint)="([^"{]+)"', rest)
        if n and c:
            label[n.group(1)] = c.group(1).strip("_ ")
    typed = [s[2] for s in p.get("steps") or [] if s[0] == "type" and len(s) > 2]
    used = [label.get(u, u) for u in r.get("used") or []]
    if used:
        out.append("Filled in or pressed, and it worked: %s." % ", ".join(used))
    seen = [n[6:] for n in r.get("notes") or [] if n.startswith("seen: ")]
    if seen:
        out.append("After filling in %s and pressing the buttons the window showed: %s." % (", ".join(typed) or "nothing", ", ".join(seen)))
    heads = [", ".join(c.rpartition("=")[0].strip() or c.split(":")[0].strip() for c in html.unescape(m).split(";") if c.strip()) for m in re.findall(r'k:On\.Columns\s*=\s*"([^"]*)"', p.get("xaml") or "")]
    if heads:
        out.append("The table has the columns: %s." % "; and another one: ".join(heads))
    if r.get("list"):
        out.append("In its rows stood: %s." % "; ".join(str(x)[:300] for x in r["list"][:3]))
    if r.get("now"):
        out.append("All words in the window after that: %s." % str(r["now"])[:1500])
    if r.get("kept"):
        out.append("Closed and opened again: what was typed in was still there.")
    if "a removed entry stays away" in (r.get("notes") or []):
        out.append("An entry was removed: it was gone, and it was still gone after closing and opening the program again.")
    return "\n".join(out + ["Wrong: " + f.split(" Visible is: ")[0][:300] for f in r.get("faults") or []])


def material(p, r, bare=None):
    bare = bare or (lambda t, ext: t)
    return "WHAT THE TRY-OUT SAW:\n%s\n\nThe window (MainWindow.xaml):\n%s\n\nThe code (MainWindow.xaml.cs):\n%s" % (saw(p, r), bare(p.get("xaml") or "", ".xaml"), bare(p.get("code") or "", ".cs"))


FILL = """%s

---
The request:
%s

Your program works:
%s

It was compared with what the person wants. This is still missing or not right:
- %s

Put exactly that in and keep everything else, also the x:Names, the Store keys and the names and types of the properties.
%s"""


def built(p):
    """What really is in a finished program, read from its source and not from what was ordered."""
    x, c = re.sub(r"(?s)<!--.*?-->", "", p.get("xaml") or ""), p.get("code") or ""; fill, press, cols, label = [], [], [], ""
    nice = lambda n: re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", re.sub(r"(Text)?(Box|Button|Btn|Picker|Combo|Check|Input|Field|Slider)$", "", n)).strip().lower(); plain_ = lambda v: "" if v.startswith("{") else html.unescape(v).replace("_", "").strip(" :")
    for tag, rest, inside in re.findall(r"<([\w.:]+)((?:\s+[\w.:-]+\s*=\s*(?:\"[^\"]*\"|'[^']*'))*)\s*/?>([^<]*)", x):
        a = {k: v[1:-1] for k, v in re.findall(r"([\w.:-]+)\s*=\s*(\"[^\"]*\"|'[^']*')", rest)}; own = plain_(a.get("Content") or a.get("Header") or a.get("Text") or "") or plain_(inside); name = nice(a.get("x:Name") or a.get("Name") or "")
        if tag in ("TextBlock", "Label"):
            label = own if 0 < len(own) <= 40 else label
        elif tag in ("TextBox", "PasswordBox", "RichTextBox", "ComboBox", "DatePicker", "Slider", "CheckBox", "RadioButton", "Calendar"):
            fill.append((own if tag in ("CheckBox", "RadioButton") else "") or plain_(a.get("k:On.Hint", "")) or label or name); label = ""
        elif tag in ("Button", "ToggleButton", "MenuItem"):
            press.append(own or name)
        elif tag.endswith("Column") and tag not in ("GridViewColumn.Header",):
            cols.append(own)
        elif tag == "TabItem":
            cols.append(own)
    kept = []
    if "Store.Save" in c:
        for m in re.finditer(r"\bclass\s+(\w+)(.*?)(?=\bclass\s+\w+|\Z)", c, re.S):
            if m.group(1) != "MainWindow":
                kept += [nice(q) for q in re.findall(r"\bpublic\s+(?!static|override|event|class)[\w<>\[\]?,. ]+?\s(\w+)\s*\{\s*get\b(?:(?!\bpublic\b).){0,300}?\bset\b", m.group(2), re.S)]
    some = lambda l: ", ".join(dict.fromkeys(w for w in l if w))[:500]
    return "; ".join(k + ": " + v for k, v in (("to fill in or choose", some(fill)), ("buttons", some(press)), ("columns and tabs", some(cols)), ("kept for each entry", some(kept)), ("kept after closing", "yes" if "Store.Save" in c else "nothing")) if v)


def _sign(faults):
    """The same fault again? Line numbers and what else was visible don't count, other numbers do ("5" should be visible, "12" should be visible)."""
    return tuple(sorted({re.sub(r"(?i)\bline \d+|(?<=xaml|l\.cs)\(\d+(?:, ?\d+)?\)", "line #", re.split(r"\. Visible is|\. In the boxes|\n", f)[0])[:160] for f in faults}))


class Pace:
    """Is it still getting anywhere? Better = fewer mistakes when building, then a better try-out. How long it may take without getting better depends on how fast this model writes."""
    SAME, WAIT, LONGEST = 3, 900, 12          # the same fault this often; seconds without getting better, at least; rounds altogether

    def __init__(self):
        self.best, self.moved, self.slow, self.had, self.better, self.idle = None, time.time(), 0, {}, True, 0          # idle = rounds since it last got better
        self.speed = None          # letters a second, reading included, from the longer answers

    def asked(self, secs, letters=0):
        self.slow = max(self.slow, secs)
        if letters > 800:
            self.speed = letters / max(secs, 0.01)

    def step(self, score, faults):
        self.better = self.best is None or score < self.best; k = (score[0], _sign(faults))
        if self.better:
            self.best, self.moved, self.had = score, time.time(), {}
        self.had[k] = self.had.get(k, 0) + 1; self.idle = 0 if self.better else self.idle + 1
        return "" if self.better else "same" if self.had[k] >= self.SAME else "time" if time.time() - self.moved > max(self.WAIT, 3 * self.slow) else ""


def plain(fault):
    """What doesn't work yet, for the person: no technical words."""
    if fault.startswith("TRIP"):
        return trip.plain(fault)
    k = fault.split(":")[0]; q = re.search(r'"([^"]{1,40})"', fault); q = "\u201c%s\u201d" % q.group(1) if q else ""
    if k.startswith("CHECK after"):
        return "what you type in isn\u2019t kept after closing it"
    for a, b in (("OLDER", "things saved before may need their new details filled in"), ("OLD", "what was saved with the version before doesn\u2019t work properly in the new one"), ("NO ", "it doesn\u2019t open yet"), ("EMPTY", "there is nothing to use in its window yet"), ("CRASH", "it breaks off while it is used"), ("ERROR", "something in it fails while it is used"), ("HANGS", "it gets stuck while it is used"), ("GONE", "it closes by itself"), ("DEAD", "its buttons don\u2019t do anything yet"),
                 ("NOTHING", "one button doesn\u2019t do anything yet" + (": " + q if q else "")), ("PREVIEW", "the files don\u2019t get exactly the names it shows before"), ("CLOCK", "its clock runs at the wrong speed"), ("CLOSE", "it doesn\u2019t close properly"), ("CUT", "some words in its window are cut off"), ("HIDDEN", "something you type in is kept, but not shown yet"), ("BLANK", "the rows of its list stay empty"), ("TIMES", "it reads 10,50 as 1050"), ("SHORT", "times over an hour are shown wrong"), ("ORDER", "it works out wrong numbers when an older date is entered later"), ("DATE", "it shows another date than the one entered"), ("FOREVER", "an entry can’t be removed yet"), ("COMES BACK", "a removed entry comes back when you open it again"), ("CHECK", "I didn\u2019t see %s where it should show up" % q if q else "it doesn\u2019t show the right result yet"), ("LOOK", "something about how it looks isn\u2019t right yet")):
        if k.startswith(a):
            return b
    return "I can\u2019t put it together without mistakes yet"


def so_far(got, secs, old=None, fresh=False):
    """The honest end when it did not work out: why it stopped, what works, what doesn't, what happens next."""
    r, both = got.get("result") or {}, lambda l: ", ".join(l[:-1]) + (" and " if len(l) > 1 else "") + l[-1]; faults = [] if r.get("tester") else got.get("faults") or []; kinds = {f.split(":")[0].split()[0] for f in faults if f}
    works = []; blind = bool(r.get("tester"))          # built, but the try-out itself broke off: nobody knows what works
    if got.get("built") and not blind:
        works += [] if kinds & {"NO", "EMPTY"} else ["it opens"]
        if r.get("pressed") and works:
            works.append("%d of its %d buttons do something" % (r.get("worked") or 0, r["pressed"]) if r["pressed"] > 1 else "its button does something" if r.get("worked") else ""); works = [w for w in works if w and not w.startswith("0 ")]
    why = {"same": "I kept running into the same problem", "time": "I wasn\u2019t getting any further", "lost": "the model stopped answering", "untested": "testing it broke off"}.get(got.get("why"), "it isn\u2019t good enough yet")
    t = "The %s isn\u2019t finished. I stopped after %s because %s." % ("change" if old else "program", long(secs), why)
    t += " What works: %s." % both(works) if works else ""
    t += " It can be built, but I couldn\u2019t test it, so I can\u2019t say what works." if blind else ""
    t += " What doesn\u2019t: %s." % both(list(dict.fromkeys(plain(f) for f in faults))[:3]) if faults else ""
    t += " Your program is still the one from before." if old else ""
    return t + (" \u201cTry again\u201d starts from the beginning, in a new way." if fresh else " I kept what I have, and \u201cTry again\u201d carries on from there.")


def long(secs):
    return "%d seconds" % max(1, secs) if secs < 60 else "1 minute" if secs < 120 else "%d minutes" % (secs // 60)


def make(words, model, stop=lambda: False, tell=lambda s: None, old=None, log=lambda **k: None, work=None, start=None, save=lambda p, faults: None, order="", points="", check=None, from_ready=False):
    """The whole way. -> {"ok", "p", "exe", "result", "folder" (temporary, the caller clears it), "why"}. old = the program that gets changed, start = {"p", "faults"}: an unfinished one to go on with.
    When it gets no further it stops: "why" = same (the same fault again and again), time, lost (no answer from the model); "p" and "faults" are the best it had. save() gets the best version after each round, so nothing is lost when it is cut off.
    words = what the person said, order = how the chat put it: only a note for the first writing, never what the result is measured by."""
    pace, bad, why, few = Pace(), [], "", None; pace.SAME = 2 if small_model(model) else Pace.SAME          # a small model that brings the same fault back once brings it back every time: the best there is goes out sooner
    # few = the one with the fewest mistakes, as long as none could be built

    def say(*a):          # -> the answer, or None when the model is gone but there is something worth keeping
        t, got = time.time(), ""
        try:
            got = ask(model, *a); return got
        except K.StoppedByUser:
            raise
        except Exception as e:
            if stop():
                raise K.StoppedByUser()
            if not (best or p.get("xaml") and p.get("code")) or a[0] == prompt:
                raise
            log(event="app_model_lost", why="%s: %s" % (type(e).__name__, str(e)[:160])); return None
        finally:
            pace.asked(time.time() - t, len(got))
    work = work or tempfile.mkdtemp(prefix="kryo-app-"); best, builds, tries, dropped, looked, checked, row_, p, seen = None, 0, 0, 0, False, False, 0, dict(old) if old else {}, []
    keep = bool(re.search(r"(?i)\b(colou?rs?|red|blue|green|pink|purple|yellow|orange|black|white|gr[ae]y|farbe\w*|rot|blau|gr\u00fcn|schwarz|wei\u00df|couleur|color(?:es)?|rojo|azul|verde)\b", words))
    note = "\n\nHow the chat understood it (a note, not the person's words. What the person said counts: take from the note only what helps with exactly that, and nothing that contradicts it):\n" + order if order else ""; was = None; had_trip = None; extra = ""; aged = None          # aged = (code, what was found) of the last run with the old entries
    if old:
        prompt = guide() + "\n\n---\nThis program is finished and works:\n%s\n\nThe person now wants this changed, in their own words:\n%s\n\nChange exactly that and keep everything else. The try-out from before runs again by itself, so write no CHECK. Keep the x:Names. A new field also has to be fillable for the entries that are already there: through the button Change (put one in when there is none, as in the example). What was saved with the version before must go on working: keep the Store keys and the names and types of the properties, and right after loading give every new property a value that makes sense for the entries saved before (there it is 0, null or an empty date; for example if (p.Days <= 0) p.Days = 7;).%s\n%s" % (shown(old), words, note, PIECES)
    else:
        prompt = guide() + "\n\n---\nThe person's request, in their own words. Everything they ask for counts, point by point:\n" + words + note + ("\n\nWhat belongs to it (a list made from their words; where it says something else, their words count):\n" + points if points else "")
    if not old and not start:          # is it one of the finished ones?
        try:
            ready = starters.make(sys.modules[__name__], way, words, model, stop, tell, log, work, save, check)
        except K.StoppedByUser:
            raise
        except Exception as e:
            if stop():
                raise K.StoppedByUser()
            log(event="starter_failed", why="%s: %s" % (type(e).__name__, str(e)[:160])); ready = None
        if ready:
            return ready
    if not start:          # first the described way; None = it doesn't fit or didn't get right, then the program is written as before
        try:
            made = way.make(types.SimpleNamespace(**{**globals(), "StoppedByUser": K.StoppedByUser, "new_id": lambda n: "%s %s" % (n, uuid.uuid4().hex[:4])}), words, lambda t: ask(model, t), stop, tell, old, log, work, save, note + ("\n\nWhat belongs to it (a list made from their words; where it says something else, their words count):\n" + points if points else ""), check)
        except K.StoppedByUser:
            raise
        except Exception as e:          # whatever goes wrong here, the program is written as before
            if stop():
                raise K.StoppedByUser()
            log(event="core_failed", why="%s: %s" % (type(e).__name__, str(e)[:160])); made = None
        if made:
            return made
    if start:
        p, seen = dict(start["p"]), start.get("faults") or []; log(event="app_goes_on")
    else:
        tell("writing it"); p = read(say(prompt), old)
    if not p.get("xaml") or not p.get("code") or old and not start and not p["_fixed"]:
        log(event="app_unreadable"); tell("writing it once more"); p = read(ask(model, prompt + "\n\nKeep it short enough to finish, and use exactly the form asked for."), old)
    if not p.get("xaml") or not p.get("code"):
        return {"ok": False, "folder": work, "why": "no program came back"}
    if old:
        p["name"], p["id"], p["icon"], p["color"] = (old.get(k) for k in ("name", "id", "icon", "color"))          # it stays the same program
    if old and all(re.search(r'Name="%s"' % re.escape(s[1]), p["xaml"]) or s[0] in ("see", "wait") for s in old.get("steps") or []):
        p["steps"], p["again"], extra = with_new(p, old)          # what worked before has to work after the change, too
    p["keep"] = keep or bool((old or {}).get("keep")); p["name"] = safe_name(p.get("name") or " ".join(words.split()[:3])); p["id"] = p.get("id") or "%s %s" % (p["name"], uuid.uuid4().hex[:4])      # its own place for what it keeps: two programs may have the same name
    while not stop():
        tell("building it"); d = tempfile.mkdtemp(prefix="b%d-" % (builds + tries + dropped), dir=work); os.makedirs(d, exist_ok=True)
        t0 = time.time(); exe, bad = build(p, d); log(event="app_build", ok=bool(exe), faults=bad[:6], secs=round(time.time() - t0, 1))
        if not exe:
            builds, row_ = builds + 1, row_ + 1; why = pace.step((1, len(bad)), bad) if not best else ""
            if not best and (few is None or len(bad) < len(few[1])):
                few = (dict(p), bad); save(*few)
            if why or not best and (pace.idle >= BUILDS or builds > Pace.LONGEST):
                break
            if best and row_ > 1:          # there is one that ran: back to it instead of getting lost
                log(event="app_back", rank=best[0]); p, row_, tries = dict(best[1]), 0, tries + 1; continue
            tell("fixing what didn't fit, attempt %d" % builds); again = bad == seen; seen = bad
            a = say("%s\n\n---\nThe request:\n%s\n\nYour program:\n%s\n\nIt can't be built yet:\n- %s\n\n%s" % (guide(), words, shown(p), "\n- ".join(bad), "Your last correction did not help. Do it another, simpler way and give the whole file again in a ```csharp (or ```xml) block." if again else PIECES), (), size(p))
            if a is None:
                why = "lost"; break
            p = read(a, p); continue
        row_ = 0
        if stop():
            break
        if odd(p) and not checked:
            checked = True; tell("working out how to test it"); q = read("CHECK:\n" + re.sub(r"^\s*CHECK:\s*", "", say(CHECKS % (shown(p), words, ", ".join(names_of(p["xaml"]))), (), 400) or ""), p); log(event="app_check", steps=q.get("steps"), again=q.get("again"))
            if not odd(q):
                p["steps"], p["again"] = q["steps"], q.get("again") or []
        tell("opening it and trying it out"); t0, worse = time.time(), ""
        try:
            r = try_out(exe, p.get("steps") or [], p.get("again") or [], d, stop=stop)
            if r.get("tester") and not stop():          # the try-out itself broke off: once more
                log(event="app_tester", why=str(r["tester"])[:300]); r = try_out(exe, p.get("steps") or [], p.get("again") or [], d, stop=stop)
            if not old:
                r["faults"] = (r.get("faults") or []) + by_wish(p, r, words)
            if old:          # a change changes only what was asked for: no way to remove was said when it was made
                r["faults"] = [f for f in r.get("faults") or [] if not f.startswith("FOREVER")]
        except Blocked:                     # built, but nobody has seen it run: said plainly, never called checked
            log(event="app_blocked"); return {"ok": False, "blocked": True, "p": p, "exe": exe, "result": {}, "folder": work, "why": "Windows blocks new unsigned programs"}
        if extra and any(f.startswith('CHECK: "%s"' % extra) for f in r.get("faults") or []):          # not shown in the window at all: then it can't be missed after opening it again
            r["faults"] = [f for f in r["faults"] if not f.startswith('CHECK after closing and opening it again: "%s"' % extra)]
        if old and p.get("steps") != old.get("steps") and any(f.startswith("CHECK") and not (extra and '"%s"' % extra in f.split(" should")[0]) for f in r.get("faults") or []):          # our own words didn't fit into a new box: the steps from before decide
            o = try_out(exe, old.get("steps") or [], old.get("again") or [], d, stop=stop)
            if not o.get("tester") and all(f.startswith("FOREVER") for f in o.get("faults") or []):
                o["faults"] = []
                log(event="app_plain_steps"); r, extra = o, ""; p["steps"], p["again"] = old.get("steps"), old.get("again")
        first = r.get("faults") or []
        if any(f.startswith(SOFT) for f in first):
            tell("thinking about what the test showed")
        try:
            r["faults"] = meant(model, p, r, words)
        except K.StoppedByUser:
            raise
        except Exception as e:          # no answer to this question: what was found stays a fault
            if stop():
                raise K.StoppedByUser()
            log(event="app_model_lost", why=type(e).__name__); r["faults"] = first
        if r["faults"] != first:
            p["again"] = [s for s in p.get("again") or [] if not any(f.startswith("CHECK after") and '"%s" should' % s[1] in f for f in first if f not in r["faults"])]      # not wanted: don't ask for it again, neither now nor after a change
        with_old = bool(old) and not r.get("tester") and (rank(r) < 20 or small(r) or bool((start or {}).get("half")))          # whatever may be handed over is tried with the entries saved before
        if with_old and aged and aged[0] == p["code"]:          # the same code as the last time: the same result
            r["faults"] = (r.get("faults") or []) + aged[1]; first = first + aged[1]
        elif with_old:          # it works from scratch: and with what was saved before?
            tell("checking that what was saved before still works")
            was = before_change(old, work, stop) if was is None else was
            if was:
                more = older(exe, p, r, was, d, stop); aged = (p["code"], more); r["faults"] = (r.get("faults") or []) + more; first = first + more; log(event="app_older", faults=more[:4])
        r["aged"] = with_old and bool(was or "Store." not in old["code"]); r["kept"] = (any(s[0] == "see" for s in p.get("again") or []) or bool(r.get("rows"))) and not any(f.startswith("CHECK after") for f in first)
        if r["faults"] != first:
            log(event="app_meant", fine=[f[:200] for f in first if f not in r["faults"]])
        if not r.get("tester") and rank(r) < 20:          # it runs: and is what comes back what was typed in?
            tell("using it once like a person would"); more = round_trip(exe, p, r, words, d, stop, old); r["faults"] = (r.get("faults") or []) + more; log(event="app_trip", faults=more[:6], **r["trip"])
            if more and old and had_trip is None:          # what was wrong before the change, too, doesn't hold the change back
                e = tempfile.mkdtemp(prefix="was-", dir=work); x, _ = build(old, e); had_trip = {plain(f) for f in round_trip(x, old, {}, words, e, stop)} if x else set()
            r["trip"]["before"] = sorted(had_trip or [])
        m = rank(r)
        log(event="app_try", rank=m, faults=(r.get("faults") or [])[:8], notes=(r.get("notes") or [])[:8], tester=str(r.get("tester") or "")[:300], pressed=r.get("pressed"), worked=r.get("worked"), secs=round(time.time() - t0, 1), times=r.get("times"))
        own = (m, list(r.get("faults") or []))          # what this attempt showed itself, not the better one before it
        if best is None or m <= best[0]:
            best = (m, dict(p), exe, r); save(best[1], own[1])
        elif tries and not r.get("tester"):          # the last correction made it worse: go on from the better one
            log(event="app_back", rank=best[0]); worse = "; ".join(r["faults"])[:500]; m, p, exe, r = best[0], dict(best[1]), best[2], best[3]
        gone = re.search(r"unknown (?:member|property) '(?:\{[^}]*\})?(?:[\w.]*\.)?(\w+)'.*\[xaml line (\d+)\]", " ".join(r.get("faults") or []))
        if gone and dropped < 8:            # a setting this kind of window doesn't know: leave it out, no need to ask
            dropped += 1; ls = p["xaml"].replace("\r\n", "\n").strip("\ufeff\n ").split("\n"); n = int(gone.group(2)) - 1; new = [re.sub(r"""\s[\w.:]*\b%s\s*=\s*("[^"]*"|'[^']*')""" % gone.group(1), "", l) if n - 6 <= i <= n else l for i, l in enumerate(ls)]
            if new != ls:
                p["xaml"] = "\n".join(new); log(event="app_dropped", what=gone.group(1)); continue
        faults = [words_of(f) + (" The program works with chance: what comes out can't be known beforehand. If that is why, let CHECK see only what always stands there." if f.startswith("CHECK") and CHANCE.search(p.get("code") or "") else "") for f in r.get("faults") or []] + (["A correction you tried before made it worse (" + worse + "). Do it another way."] if worse else [])
        why = "untested" if r.get("tester") else pace.step((0, own[0]), own[1]) if own[0] else ""
        if r.get("tester") or why:
            break                       # the try-out itself failed: nothing the model could repair
        if m and pace.idle < TRIES and tries < Pace.LONGEST:
            pass
        elif not m and not looked and r["pics"]:
            looked = True; tell("looking at its window")
            try:
                with open(r["pics"][0], "rb") as f:
                    said = say(LOOKS % words, ["data:image/png;base64," + base64.b64encode(f.read()).decode()], 400) or ""
            except Exception as e:          # a model without eyes
                if type(e).__name__ == "StoppedByUser":
                    break
                said = ""
            w = re.findall(r"WRONG\W*:\s*(.+)", said); log(event="app_look", said=said[-200:])
            if w:          # stays with this version: when it can't be put right any more, the person hears about it
                faults = ["LOOK: " + w[-1].strip()]; r["faults"] = (r.get("faults") or []) + faults
            if not w or tries >= TRIES:
                break
        else:
            break
        tries += 1; tell("fixing what didn't work, attempt %d" % tries)
        a = say("%s\n\n---\nThe request:\n%s\n\nYour program (it can be built):\n%s\n\nThis happened when it was tried out:\n- %s\n%s\n%s" % (guide(), words, shown(p), "\n- ".join(faults[:8]), "The CHECK was: " + "; ".join(" ".join(s[:1] + [" = ".join(s[1:])]) for s in (p.get("steps") or []) + [["AGAIN", ""]] + (p.get("again") or [])) + "\nWhat it said while running: " + "; ".join((r.get("said") or [])[:6]), PIECES + "\nIf a CHECK step was wrong, give the whole corrected CHECK: and AGAIN: lists before the places."), (), size(p))
        if a is None:
            why = "lost"; break
        q = read(a, p)
        if not any(s[0] == "see" for s in q.get("steps") or []) and any(s[0] == "see" for s in p.get("steps") or []) or not any("CHECK" in f for f in faults):
            q["steps"], q["again"] = p.get("steps"), p.get("again")          # a check can't be passed by leaving it out
        if q == p or not q["_fixed"] and q.get("steps") == p.get("steps") and q.get("again") == p.get("again"):
            why = "same"; break
        p = q

    def fill(gaps):
        """One round for what is missing: only taken when the program is no worse for it."""
        nonlocal best, was
        now = dict(best[1]); ask_ = FILL % (guide(), words, shown(now), "\n- ".join("%s (%s)" % (g["t"], g.get("why") or "missing") for g in gaps[:6]), PIECES)
        for n in range(3):          # what can't be built is put right twice
            a = say(ask_, (), size(now))
            if a is None:
                return False
            q = read(a, now)
            if not q["_fixed"]:
                return False
            q["steps"], q["again"], _ = with_new(q, best[1]) if best[1].get("steps") else (q.get("steps"), q.get("again"), "")
            d = tempfile.mkdtemp(prefix="f%d-" % n, dir=work); exe, bad = build(q, d); log(event="app_fill", ok=bool(exe), gaps=[g["t"][:90] for g in gaps[:6]], faults=bad[:4])
            if exe:
                break
            now = q; ask_ = "%s\n\n---\nThe request:\n%s\n\nYour program:\n%s\n\nIt can't be built yet:\n- %s\n\n%s" % (guide(), words, shown(q), "\n- ".join(bad), PIECES)
        else:
            return False
        r = try_out(exe, q.get("steps") or [], q.get("again") or [], d, stop=stop)
        if r.get("tester") or stop():
            return False
        if old:
            r["faults"] = [f for f in r.get("faults") or [] if not f.startswith("FOREVER")]
            was = before_change(old, work, stop) if was is None else was
            if was:
                r["faults"] = (r.get("faults") or []) + older(exe, q, r, was, d, stop)
        r["aged"] = bool(old) and bool(was or "Store." not in old["code"]); r["kept"] = (any(s[0] == "see" for s in q.get("again") or []) or bool(r.get("rows"))) and not any(f.startswith("CHECK after") for f in r.get("faults") or [])
        if rank(r) < 20:
            r["faults"] = (r.get("faults") or []) + round_trip(exe, q, r, words, d, stop, old); r["trip"]["before"] = sorted(had_trip or [])
        m = rank(r); log(event="app_filled", rank=m, before=best[0], faults=(r.get("faults") or [])[:6])
        if m > best[0]:
            return False
        best = (m, q, exe, r); save(q, r.get("faults") or []); return True

    def compared():          # -> what is missing, None = nobody could say
        try:
            with open((best[3].get("pics") or [""])[0], "rb") as f:
                pic = "data:image/png;base64," + base64.b64encode(f.read()).decode()
        except OSError:
            pic = ""
        try:
            return check(best[1], best[3], pic)
        except K.StoppedByUser:
            raise
        except Exception as e:
            if stop():
                raise K.StoppedByUser()
            log(event="app_model_lost", why=type(e).__name__); return None
    if best and best[0] < 20:            # it opens, nothing crashed, its buttons work
        if pace.speed is None or pace.speed >= 25:          # a slow model would need minutes for it
            tell("comparing it with what was asked for"); gaps = compared() if check else None
            if gaps:
                tell("putting in what is still missing")
                try:
                    more = fill(gaps)
                except Blocked:
                    more = False
                if more:
                    tell("comparing it with what was asked for"); left_ = compared(); gaps = gaps if left_ is None else left_          # nobody could say: then it isn't called done
            best[1]["missing"] = [g["t"][:90] for g in gaps][:12] if gaps is not None else missing(say, words, best[1])
        best[1]["untried"] = (untried(best[1], old, best[3]) if old else []) + ((best[3].get("trip") or {}).get("open") or [])          # not tried is said, never called ready
        return {"ok": True, "p": best[1], "exe": best[2], "result": best[3], "folder": work, "rank": best[0]}
    return {"ok": False, "folder": work, "p": best[1] if best else few[0] if few else p, "result": best[3] if best else {}, "exe": best[2] if best else "", "built": bool(best), "faults": ((best[3].get("faults") or []) if best else few[1] if few else bad)[:8], "why": "stopped" if stop() else why or "it did not pass the try-out"}


def round_trip(exe, p, r, words, d, stop, old=None):
    """Used once like a person would: every box filled in, saved, changed, sorted, removed, closed, opened. -> the faults, one plain sentence each. What couldn't be tried stands in r["trip"]["open"]."""
    told = globals()["way"].of(p); way = core_trip.plan(told) if told else trip.plan(p, words); faults = [] if told else trip.by_source(p, old); r["trip"] = {"done": [], "open": []}
    if way:
        o = try_out(exe, [], [], d, stop=stop, way=way["steps"]); shots = {s["as"]: s for s in o.get("trip") or []}
        if o.get("tester") or not shots:          # it broke off: nobody knows, and that is said
            r["trip"]["open"] = ["what comes back after entering, changing and closing"]
        else:
            try:
                got = (core_trip if told else trip).judge(way, shots, words, bool(old))
            except Exception as e:          # the comparing itself failed: no fault of the program, but nothing is proven either
                got = {"faults": [], "done": [], "open": ["what comes back after entering, changing and closing"]}; r["trip"]["why"] = "%s: %s" % (type(e).__name__, str(e)[:120])
            if len(shots) < len(way["steps"]) and shots[list(shots)[-1]].get("ok") is not False:
                got["open"].append("the last steps of the try-out")
            faults = got["faults"] + faults; r["trip"].update(done=got["done"], open=got["open"])
    return faults


SMALL = {"CUT", "NOTHING", "LOOK", "HIDDEN", "FOREVER"}


def untried(p, old, r):
    """What a change put in and the try-out couldn't use: that is said, never called done. -> its words in the window"""
    had = set(names_of(old.get("xaml") or "")); used = set(r.get("used") or []); out = []
    for tag, rest in re.findall(r"<(Button|TextBox|ComboBox|CheckBox|RadioButton|DatePicker|Slider|ToggleButton)\b([^<>]*)>", p.get("xaml") or ""):
        n = re.search(r'Name="(\w+)"', rest); c = re.search(r'(?:Content|k:On\.Hint)="([^"{]+)"', rest); word = c.group(1).strip("_ ") if c else ""; n = n.group(1) if n else word
        if n and n not in had and (word or n) not in (old.get("xaml") or "") and n not in used and not (tag == "TextBox" and r.get("worked") and (re.search(r'\bText="[^"{]+"', rest) or n + ".Text = " in (p.get("code") or ""))) and not any(n in f or word and word in f for f in r.get("faults") or []):
            out.append(word or re.sub(r"(?<=[a-z])(?=[A-Z])", " ", re.sub(r"(Box|Button|Combo|Picker|Date|Check)$", "", n) or n))
    return out[:4]


def small(r):
    return {re.split(r"[ :]", f)[0] for f in r.get("faults") or []} <= SMALL


def usable(got, old=None, half=False):
    """It didn't pass everything, but it opens: then it is handed over, with what isn't right yet. A change only when it is no worse than the version they have. half = going on with one they have: what they typed into it must still be there."""
    r = got.get("result") or {}; kinds = {re.split(r"[ :]", f)[0] for f in r.get("faults") or []}
    if got.get("ok") or not got.get("exe") or r.get("tester") or not kinds or got.get("why") == "stopped":
        return False
    if half:
        return not kinds & {"NO", "EMPTY", "GONE", "OLD", "OLDER"} and bool(r.get("aged"))
    if old:          # a fault the version before had as well is said, but the change is handed over
        had = (r.get("trip") or {}).get("before") or []; return small({"faults": [f for f in r.get("faults") or [] if not (f.startswith("TRIP") and plain(f) in had)]})
    return not kinds & {"NO", "EMPTY", "GONE"}


README = """%s

Start it:      double-click %s.exe. It needs nothing installed and works without internet. You can copy the .exe to another Windows PC.
Your things:   what you type into it is kept in your user folder, under AppData\\Roaming\\%s.
Change it:     just tell KryoSuite in the same chat, for example "make the buttons bigger" or "add a search box".
Go back:       say "go back to the version before" in the same chat. The program and your entries from then come back together.
By hand:       the source is in the folder "source": MainWindow.xaml is what it looks like, MainWindow.xaml.cs is what it does.
"""


# ---- going back and forth. One picture: every version of a program is a state = the program and what was typed into it, put aside once and never written to again
# source\before\<date>\ holds the program of a state, state.json in it says its place in the order and which dated copy of the entries belongs to it.
# A switch prepares everything beside it, writes a note (source\switch.json), and from then on only renames. Cut off anywhere, _settle() finishes it the next time.
STAMP = "%Y-%m-%d %H%M%S"
_lock = threading.RLock()
_DATED = r"2[0-8][0-9]{2}-[0-9]{2}-[0-9]{2} [0-9]{6}"


def _place(ident):
    """The name of the folder where a program keeps what was typed into it."""
    return "".join(c for c in ident or "" if c not in '<>:"/\\|?*' and ord(c) > 31).strip()


def _root():
    return os.environ.get("APPDATA") or ""


# The notes beside a program can be written by anybody who may write there, a model too. So a name out of them is first looked at as a text, and only then on the drive.
def _bare(x):
    """One plain name of a file or folder: no path, no drive, no other PC, no device."""
    return isinstance(x, str) and 0 < len(x) <= 150 and x == x.strip() and not x.endswith(".") and not re.search(r'[<>:"/\\|?*\x00-\x1f]', x) and not re.fullmatch(r"(?i)(?:con|prn|aux|nul|conin\$|conout\$|(?:com|lpt)[0-9\u00b9\u00b2\u00b3])(?: *\..*)?", x)


def _when(x):
    """A date the way it is written here, and a real one."""
    try:
        return isinstance(x, str) and bool(re.fullmatch(_DATED, x)) and bool(time.strptime(x, STAMP))
    except ValueError:
        return False


def _link(p):
    """Does it lead somewhere else? Asked without following it, so another PC is never contacted. Not there = no; can't be told = yes."""
    try:
        return getattr(os.lstat(p), "st_reparse_tag", 0) in (0xA0000003, 0xA000000C)
    except (FileNotFoundError, NotADirectoryError):
        return False
    except (OSError, ValueError):
        return True


def _own(p, exe):
    """The name of the program's own place for what is typed in: "Books 1a2b", or the program's own name. Anything else in its note could be the folder of another program: "" """
    x = p.get("id") or p.get("name"); me = os.path.splitext(os.path.basename(exe or ""))[0].lower()
    return x if _bare(x) and (re.search(r" [0-9a-f]{4}$", x) or x.replace(" ", "-").lower() == me) else ""


def _noted(folder, t):
    """Is this note of a switch one of ours, word for word? Looks at the texts first; then that none of the places is a link."""
    s = os.path.join(folder, "source"); at, n, f = t.get("stamp"), t.get("n"), t.get("file"); names = lambda k: isinstance(t.get(k), list) and all(_bare(x) and x.lower() not in ("switch.json", "state.json", "before") for x in t[k])
    if not _when(at) or not _bare(n) or not _bare(f) or not f.lower().endswith(".exe") or not names("files") or not names("leave"):
        return False
    if t.get("kept") != "%s before %s" % (n, at) or t.get("new") not in ("", "%s next %s" % (n, at)):
        return False
    if t.get("twice") and not (isinstance(t["twice"], str) and t["twice"] == "%s before %s" % (n, t["twice"][-17:]) and _when(t["twice"][-17:]) and t["twice"] != t["kept"]):
        return False
    b, q = os.path.join(s, "before"), os.path.join(s, "next " + at); inside = [f] + t["files"] + t["leave"]
    if any(_link(x) for x in (folder, s, b, os.path.join(b, at), q, os.path.join(folder, f))) or any(_link(os.path.join(d, x)) for d in (s, q, os.path.join(b, at)) for x in inside + ["program.json"]):
        return False
    if not _root() or any(_link(os.path.join(_root(), x)) for x in (n, t["kept"], t["new"], t.get("twice")) if x):
        return False
    p = next((p for p in (_get(os.path.join(d, "program.json")) for d in (q, s, os.path.join(b, at))) if p), {})          # wherever the switch was cut off, one of them is there
    return _own(p, f) == n


def _drop(q, new, b, n, names):
    """A switch that never began leaves nothing behind. Only what it made itself goes; anything more in there stays."""
    if os.path.isdir(q) and set(os.listdir(q)) <= set(names):
        shutil.rmtree(q, ignore_errors=True)
    if os.path.isdir(b) and set(os.listdir(b)) <= {"state.json"}:
        shutil.rmtree(b, ignore_errors=True)
    if new and os.path.isdir(new):
        if any(_alike(os.path.join(_root(), x), new) for x in reversed(copies(n))):          # it was copied from one of these
            shutil.rmtree(new, ignore_errors=True)
        else:          # nobody else has this: it becomes a dated copy like the others
            os.rename(new, os.path.join(_root(), "%s before %s" % (n, _stamp(x[-17:] for x in copies(n)))))


def _here_already(s, b, file, twice):
    """Is there a version with these entries that is the same program, source and all?"""
    top = os.path.join(s, "before")
    return any(_when(x) and x != os.path.basename(b) and not _link(os.path.join(top, x)) and _get(os.path.join(top, x, "state.json")).get("data") == twice
               and all(os.path.isfile(os.path.join(top, x, f)) and os.path.isfile(os.path.join(b, f)) and filecmp.cmp(os.path.join(top, x, f), os.path.join(b, f), shallow=False) for f in (file, "MainWindow.xaml", "MainWindow.xaml.cs")) for x in os.listdir(top))


def copies(n, word="before", end=""):
    """The dated copies of it, oldest first."""
    return sorted(x for x in (os.listdir(_root()) if _bare(n) and os.path.isdir(_root()) else []) if re.fullmatch(re.escape("%s %s " % (n, word)) + _DATED + re.escape(end), x) and _when(x[:len(x) - len(end)][-17:]) and not _link(os.path.join(_root(), x)))


def _stamp(taken):
    """Now, but always later than the ones there are, also when the clock was put back."""
    now, top = time.strftime(STAMP), max(list(taken) + [""])
    return now if now > top else time.strftime(STAMP, time.localtime(time.mktime(time.strptime(top, STAMP)) + 1))


def _files(d):
    return {os.path.relpath(os.path.join(a, f), d): os.path.getsize(os.path.join(a, f)) for a, _, l in os.walk(d) for f in l if not f.startswith("window.json")}


def _alike(a, b):
    """The same things typed in?"""
    x = _files(a)
    return x == _files(b) and all(filecmp.cmp(os.path.join(a, f), os.path.join(b, f), shallow=False) for f in x)


def _many(d):
    """How many entries lie in such a folder. Only counted, nothing of it is kept. None = it can't be read"""
    n = 0
    for f in os.listdir(d):
        if re.search(r"\.json(?:\.next)*$", f) and f not in ("window.json", "look.json"):
            try:
                with open(os.path.join(d, f), encoding="utf-8-sig") as x:
                    v = json.load(x)
            except (OSError, ValueError):
                return None
            n += len(v) if isinstance(v, list) else sum(len(x) if isinstance(x, (list, dict)) else 1 for x in v.values()) if isinstance(v, dict) else 1
    return n


def _copy(n):
    """A dated copy of what the person typed in, right beside it; none when one like it is there already. The last ten stay, and each one that holds more than there is now. -> its name, "" = there is nothing, None = it could not be copied"""
    d = os.path.join(_root(), n)
    try:
        if not n or not _root():
            return ""
        if not _bare(n) or _link(d):
            return None
        if not os.path.isdir(d):
            return ""
        for x in copies(n, end=".part"):          # half ones, from a full drive or a power cut
            shutil.rmtree(os.path.join(_root(), x), ignore_errors=True)
        same_ = next((x for x in reversed(copies(n)) if _alike(os.path.join(_root(), x), d)), None)
        if same_:
            return same_
        if sum(_files(d).values()) >= 200 << 20:
            return None
        to = "%s before %s" % (n, _stamp(x[-17:] for x in copies(n)))
        shutil.copytree(d, os.path.join(_root(), to + ".part")); _patient(os.rename, os.path.join(_root(), to + ".part"), os.path.join(_root(), to))          # whole or not at all; asked again when another program is just reading it (B4)
        now = _many(d)
        for x in copies(n)[:-10]:
            had = _many(os.path.join(_root(), x))
            if had is not None and now is not None and had <= now:          # one that holds more than there is now may be the only place where it still is
                shutil.rmtree(os.path.join(_root(), x), ignore_errors=True)          # only the older copies made here
        return to
    except (OSError, shutil.Error) as e:
        K.run_log({}, {"event": "app_spare", "why": type(e).__name__}); return None


def spare(ident):
    """Before a changed version is opened for the first time. -> False when there is something and it could not be copied"""
    return _copy(_place(ident)) is not None


def _put(path, v):
    """Written whole or not at all."""
    with open(path + ".new", "w", encoding="utf-8") as f:
        json.dump(v, f, ensure_ascii=False, indent=1)
    os.replace(path + ".new", path)


def _get(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            v = json.load(f)
        return v if isinstance(v, dict) else {}
    except (OSError, ValueError):
        return {}


def states(exe, n):
    """The versions put aside, oldest first: {"dir", "place", "data"}. data = its copy of the entries, "" when there is none (any more)."""
    b = os.path.join(os.path.dirname(exe or ""), "source", "before"); out = []
    for x in sorted(os.listdir(b)) if not _link(os.path.dirname(b)) and not _link(b) and os.path.isdir(b) else []:
        if _when(x) and not _link(os.path.join(b, x)) and all(os.path.isfile(os.path.join(b, x, f)) for f in ("MainWindow.xaml", "MainWindow.xaml.cs", "program.json", os.path.basename(exe))):
            t = _get(os.path.join(b, x, "state.json")); c = t.get("data") if t else None
            if c is not None and not (isinstance(c, str) and _bare(n) and c == "%s before %s" % (n, c[-17:]) and _when(c[-17:])):          # not one of its own copies: there is none
                c = ""
            out.append({"dir": x, "place": t["place"] if _when(t.get("place")) else x, "data": c})
    # put aside by 0.2.18 or older: a copy belongs to the change right after it, and to no other
    free = [c for c in copies(n) if c not in [o["data"] for o in out]]; secs = lambda x: time.mktime(time.strptime(x, STAMP))
    for o in out:
        if o["data"] is None:
            mine = [c for c in free if secs(c[-17:]) <= secs(o["dir"]) + 2]; free = [c for c in free if c not in mine]
            o["data"] = mine[-1] if mine and secs(o["dir"]) - secs(mine[-1][-17:]) <= 600 else ""
        if not o["data"] or _link(os.path.join(_root(), o["data"])) or not os.path.isdir(os.path.join(_root(), o["data"])):
            o["data"] = ""
    return sorted(out, key=lambda o: (o["place"], o["dir"]))


def _which(exe, newer=False):
    """The state to go to, or None. Twice back is two steps back; when a version lies there twice, the one with the latest entries counts."""
    p = source_of(exe) or {}; at = p.get("from"); l = states(exe, _own(p, exe)) if p else []
    if newer:
        l = [o for o in l if at and o["place"] > at]; return [o for o in l if o["place"] == l[0]["place"]][-1] if l else None
    l = [o for o in l if not at or o["place"] < at]; return l[-1] if l else None


def _patient(do, *a):
    for i in range(4):
        try:
            return do(*a)
        except OSError:
            if i == 3:
                raise
            time.sleep(0.3)


def _settle(folder, start=False):
    """The program leaving its place is the first step; as long as it is still there, the switch never began and is taken back (start = now is the beginning). After that: does what the note says, only renames, each only when it isn't done yet. So it can be cut off anywhere and simply called again. -> True = nothing left to do"""
    s = os.path.join(folder, "source"); note = os.path.join(s, "switch.json")
    if not os.path.isfile(note):
        return True
    with _lock:
        if _link(folder) or _link(s) or _link(note):
            K.run_log({}, {"event": "app_note_not_ours", "what": "a link"}); return False
        try:
            with open(note, encoding="utf-8-sig") as f:
                t = json.load(f)
        except OSError:          # held for a moment: the next look reads it
            return False
        except (ValueError, RecursionError):
            t = None
        if not isinstance(t, dict) or not _noted(folder, t):          # not written here: nothing in it is followed. It is laid aside under another name, so it doesn't stand in the way for good
            K.run_log({}, {"event": "app_note_not_ours", "what": "its names"})
            try:
                os.replace(note, note + ".not-used")
            except OSError:
                return False
            return not start
        exe, b, q, d = os.path.join(folder, t["file"]), os.path.join(s, "before", t["stamp"]), os.path.join(s, "next " + t["stamp"]), os.path.join(_root(), t["n"]); kept, new = os.path.join(_root(), t["kept"]), os.path.join(_root(), t["new"] or "-")
        try:
            away = lambda a, f: _patient(os.replace, a, os.path.join(b, f)) if os.path.isfile(a) and not os.path.isfile(os.path.join(b, f)) else None
            if os.path.isfile(os.path.join(q, t["file"])) and os.path.isfile(exe) and not os.path.isfile(os.path.join(b, t["file"])):          # first of all: from here on there is nothing to open until everything is in its place
                try:
                    if not start:
                        raise OSError("never began")
                    away(exe, t["file"])
                except OSError:          # the person may have gone on working with it: it stays as it is
                    os.remove(note); _drop(q, new if t["new"] else "", b, t["n"], [t["file"]] + t["files"])
                    return not start
            if t["new"] and os.path.isdir(new):
                if os.path.isdir(d):
                    try:          # a program that is open sits in this folder, then Windows doesn't let it be renamed
                        _patient(os.rename, d, kept if not os.path.isdir(kept) else os.path.join(_root(), "%s before %s" % (t["n"], _stamp(x[-17:] for x in copies(t["n"])))))
                    except OSError:
                        if not os.path.isdir(kept):          # as if it had never begun
                            os.replace(os.path.join(b, t["file"]), exe); os.remove(note); _drop(q, new, b, t["n"], [t["file"]] + t["files"])
                        return False
                _patient(os.rename, new, d)
            for f in t["files"]:
                if os.path.isfile(os.path.join(q, f)):
                    away(os.path.join(s, f), f); _patient(os.replace, os.path.join(q, f), os.path.join(s, f))
            for f in t["leave"]:
                away(os.path.join(s, f), f)
            if os.path.isfile(os.path.join(q, t["file"])):
                _patient(os.replace, os.path.join(q, t["file"]), exe)
            os.remove(note)
        except OSError as e:
            K.run_log({}, {"event": "app_switch_waits", "why": type(e).__name__}); return False
        _made["key"] = None
        try:
            os.rmdir(q)          # everything in it is in its place now; if not, it stays
        except OSError:
            pass
        same_ = os.path.join(_root(), t.get("twice") or "-")
        if t.get("twice") and os.path.isdir(same_) and os.path.isdir(kept) and _alike(same_, kept) and _here_already(s, b, t["file"], t["twice"]):          # nothing was typed in since: this state is there already, with the same program and the same entries. Compared now, right before it goes
            shutil.rmtree(b, ignore_errors=True); shutil.rmtree(kept, ignore_errors=True)
        return True


def _switch(exe, fill, place, n, new="", data="", leave=(), twice="", now=""):
    """Puts the present state aside and another one in its place. fill(folder) writes the new program files, new = the folder with its entries (made ready before). -> done"""
    s = os.path.join(os.path.dirname(exe), "source"); q = os.path.join(s, "next " + now)
    for x in os.listdir(s):          # half ones that never got their note
        if x.startswith("next ") and _when(x[5:]) and not _link(os.path.join(s, x)) and all(os.path.isfile(os.path.join(s, x, f)) for f in os.listdir(os.path.join(s, x))):
            shutil.rmtree(os.path.join(s, x), ignore_errors=True)
    b = os.path.join(s, "before"); os.makedirs(b, exist_ok=True)
    for x in os.listdir(b):
        if _when(x) and not _link(os.path.join(b, x)) and os.listdir(os.path.join(b, x)) in ([], ["state.json"]):
            shutil.rmtree(os.path.join(b, x), ignore_errors=True)
    os.makedirs(q); fill(q); file = os.path.basename(exe); there = sorted(os.listdir(q))
    if file not in there:
        raise OSError("no program")
    os.makedirs(os.path.join(b, now)); _put(os.path.join(b, now, "state.json"), {"place": place or now, "data": "%s before %s" % (n, now) if new and os.path.isdir(os.path.join(_root(), n)) else data})
    _put(os.path.join(s, "switch.json"), {"stamp": now, "file": file, "n": n, "new": new, "kept": "%s before %s" % (n, now), "files": [f for f in there if f != file], "leave": [f for f in leave if f not in there], "twice": twice})
    return _settle(os.path.dirname(exe), True)


def _taken(exe, n):
    b = os.path.join(os.path.dirname(exe), "source", "before")
    return [x[-17:] for w in ("before", "next") for x in copies(n, w)] + [x for x in (os.listdir(b) if os.path.isdir(b) else []) if _when(x)]


def back(exe, newer=False, anyway=False):
    """Goes to an earlier state (or a newer one): the program and its entries together. The present one is put aside first. Nothing is touched while the program is open. -> (done, what to say, True = it is a question)"""
    with _lock:
        p = source_of(exe); name = (p or {}).get("name") or _named(exe); to = _which(exe, newer) if p else None; is_open = "\u201c%s\u201d is still open. Close it and then try again. Nothing was changed." % name
        if p and (not _own(p, exe) or any(_link(x) for x in (os.path.dirname(exe), os.path.join(os.path.dirname(exe), "source", "before"), os.path.join(_root(), _own(p, exe))))):
            return False, "Something beside \u201c%s\u201d leads to a place that isn\u2019t its own, so I left everything as it is." % name, False
        if p and os.path.isfile(os.path.join(os.path.dirname(exe), "source", "switch.json")):
            return False, "\u201c%s\u201d is still open. Close it, then I can finish what I began." % name, False
        if not to:
            return False, "There is no %s version of \u201c%s\u201d." % ("newer" if newer else "earlier", name), False
        n = _own(p, exe); d = os.path.join(_root(), n); had = os.path.isdir(d); s = os.path.join(os.path.dirname(exe), "source"); b = os.path.join(s, "before")
        day = lambda x: (lambda t: "%d %s, %s" % (t.tm_mday, time.strftime("%B", t), time.strftime("%H:%M", t)))(time.strptime(x, STAMP))
        if had and not to["data"] and not anyway:
            return False, "I still have the %s version of \u201c%s\u201d, but no copy of your entries from then. If I take it, it works with the entries you have now, and it may not show all of them. What you have now is put aside first. Shall I do it?" % ("newer" if newer else "earlier", name), True
        try:
            for x in [exe] + [os.path.join(b, x, os.path.basename(exe)) for x in (os.listdir(b) if os.path.isdir(b) else [])]:
                if os.path.isfile(x):
                    with open(x, "r+b"):          # Windows doesn't allow this while it runs
                        pass
        except OSError:
            return False, is_open, False
        now = _stamp(_taken(exe, n)); old = os.path.join(b, to["dir"]); new = "%s next %s" % (n, now) if to["data"] else ""
        try:
            for x in copies(n, "next"):          # half ones that never got their note
                shutil.rmtree(os.path.join(_root(), x), ignore_errors=True)
            data = "" if new or not had else _copy(n)
            if data is None:
                return False, "I couldn\u2019t put your entries aside, so I changed nothing. Is there room on the drive?", False
            if new:
                shutil.copytree(os.path.join(_root(), to["data"]), os.path.join(_root(), new))
            here = next((o for o in reversed(states(exe, n)) if o["place"] == p.get("from")), None); twice = here["data"] if (here and new and had and here["data"] and _alike(os.path.join(_root(), here["data"]), d) and filecmp.cmp(os.path.join(b, here["dir"], os.path.basename(exe)), exe, shallow=False)) else ""

            def fill(q):
                for f in os.listdir(old):
                    if f not in ("state.json", "program.json") and os.path.isfile(os.path.join(old, f)):
                        shutil.copy2(os.path.join(old, f), q)
                _put(os.path.join(q, "program.json"), dict(_get(os.path.join(old, "program.json")), **{"from": to["place"], "id": n}))
            done = _switch(exe, fill, p.get("from"), n, new, data, ("picture.png",), twice, now)
        except (OSError, shutil.Error) as e:
            K.run_log({}, {"event": "app_back_failed", "why": type(e).__name__}); return False, "That didn\u2019t work. Nothing was changed. Is there room on the drive?", False
        if not done:
            return False, "\u201c%s\u201d is still open. Close it, then I can finish what I began." % name if os.path.isfile(os.path.join(s, "switch.json")) else is_open, False
        K.run_log({}, {"event": "app_back", "newer": newer, "entries": bool(to["data"])})
        return True, "\u201c%s\u201d is %s%s What you had until now is put aside too: say \u201c%s\u201d to get it back." % (name, "the newer version again" if newer else "the version from before the change of %s again" % day(to["place"]), ", together with the entries from then." if to["data"] else ", with the entries you have now." if had else ".", "go back to the version before" if newer else "take the newer version again"), False


_POLITE = r"\W*(?:(?:please|bitte|ok(?:ay)?|no|nein|hm+|sorry|oh|actually|can (?:you|we|i)|could (?:you|we)|kannst du|k\u00f6nnen wir|i want to|i(?:'d| would) like to|let'?s|then|dann|just|mal) *[,.!]? *)*"
_OLD = r"(?:(?:the|my|its|die|der|zur|den|la|a la|\u00e0 la|alla) )?(?:(?:version|one) (?:from )?(?:before|vorher|davor)(?: (?:the|this|that) (?:last )?change)?|(?:previous|earlier|last|old|older|vorherige[nr]?|vorige[nr]?|letzte[nr]?|alte[nr]?|fr\u00fchere[nr]?|precedente|anterior|pr\u00e9c\u00e9dente) (?:version|versi\u00f3n|versione)|(?:previous|earlier|old|older) one|(?:version|versi\u00f3n|versione) (?:anterior|pr\u00e9c\u00e9dente|precedente|von vorher|davor))"
_NEW = r"(?:(?:the|die|zur|der|la|a la|\u00e0 la|alla) )?(?:new|newer|newest|latest|neue[nr]?|neuere[nr]?|neueste[nr]?|nueva|nouvelle|nuova) (?:version|versi\u00f3n|versione)"
_BACK_TO = r"(?:(?:go|switch|change|roll|get|take (?:me|it)|bring it|put it) back to |(?:bring|get|give me|put) back |(?:restore|revert to|return to|roll back to) |(?:geh\w*|wechsel\w*|kehr\w*)? ?zur\u00fcck (?:zu |auf )?|(?:vuelve|volver|vuelva) a |(?:reviens|revenir|retourne) \u00e0 |(?:torna|ritorna) a?)"
_WANT = r"(?:i want|i need|give me|get me|get|take|use|put|bring(?: me)?|hol\w*(?: mir)?|nimm|stell\w*|gib mir|ich will|ich m\u00f6chte) "
_AGAIN = r" (?:back|again|wieder(?: her| haben)?|zur\u00fcck(?: haben)?|wiederhaben|wiederherstellen)"
_END = r"(?:,? (?:of (?:it|this|the program|my program)|please|bitte|now|jetzt|and my entries|with my entries|mit meinen eintr\u00e4gen|und meine eintr\u00e4ge))*\W*"
BACK = re.compile("(?i)" + _POLITE + "(?:" + _BACK_TO.replace("(?:torna|ritorna) a?", "(?:torna|ritorna) ") + _OLD + "|" + _WANT + _OLD + _AGAIN + "|(?:undo|revert|take back|roll back) (?:that|this|it|(?:the|your|my) (?:last )?change)|mach\\w* (?:das|es|die (?:letzte )?\u00e4nderung) (?:wieder )?r\u00fcckg\u00e4ngig|nimm (?:das|die (?:letzte )?\u00e4nderung) zur\u00fcck|(?:make|put) it (?:back )?(?:like|the way|how) (?:it was )?before|mach\\w* es (?:wieder )?wie vorher)" + _END)
NEWER = re.compile("(?i)" + _POLITE + "(?:" + _BACK_TO.replace("(?:torna|ritorna) a?", "(?:torna|ritorna) ") + _NEW + "|" + _WANT + _NEW + _AGAIN + ")" + _END)
UNDO = re.compile("(?i)" + _POLITE + r"(?:undo|revert (?:that|this|it|the|your|my)|take back|roll back (?!to)|mach|nimm|make it|put it)\b")
ANYWAY = re.compile(r"(?i)\W*(?:yes|yep|yeah|ok(?:ay)?|sure|do it|go ahead|go back anyway|ja|mach das|trotzdem|s\u00ed|oui|s\u00ec)(?:[ ,]+(?:please|do it|go ahead|do that|anyway|bitte|mach das|go back))*\W*")


def way_back(chat, said):
    """"Go back to the version before", about the program of this chat and nothing else in the sentence. Only a clear wish: "the last one" can be the answer to a question. -> (its .exe, newer, although there are no entries from then) or None"""
    t = re.sub(r"\s+", " ", (said or "").replace("\u2019", "'")).strip(); ask_ = chat.get("_app_back_ask")
    if len(t) >= 120:
        return None
    if ask_ and ANYWAY.fullmatch(t) and os.path.isfile(ask_[0]):
        return ask_[0], ask_[1], True
    new = bool(NEWER.fullmatch(t))
    if not new and not BACK.fullmatch(t):
        return None
    exe = _mine(chat, said) or (meant_one(chat, said) if THE_ONE.search(t) else None); p = source_of(exe) if exe else None
    if not p or new and not p.get("from"):
        return None
    if not new and UNDO.match(t):
        last = next((str(m.get("content")) for m in reversed(chat.get("messages") or []) if m.get("role") == "tool" and str(m.get("name", "")).endswith("make_app")), "")
        if last.startswith("Not done"):          # that change was never handed over: there is nothing of it to undo
            return None
        if chat.get("_app_back") == exe and p.get("from"):          # right after going back, "undo that" means the going back
            new = True
    return exe, new, False


def before(chat, tools):
    """Before the model is asked: going back is done by the app itself. -> the step to do, or None"""
    last = (chat.get("messages") or [{}])[-1]; name = next((t["function"]["name"] for t in tools or [] if t["function"]["name"].endswith("make_app")), None)
    if last.get("role") != "user" or last.get("auto"):
        return None
    wish = K.whatfor.answered(chat, _text(last)) if name and hasattr(K, "whatfor") else None
    if wish and wish.startswith("make me a program: ") and len(_text(last)) < 400 and certain(chat, _text(last)):          # we asked what the program should do and were told. A small model wrote on by itself in half of the cases instead of starting the maker
        chat.pop("_app_back_ask", None); return [{"id": "wish" + uuid.uuid4().hex[:12], "type": "function", "function": {"name": name, "arguments": json.dumps({"words": wish}, ensure_ascii=False)}}]
    if not name or not way_back(chat, _text(last)):
        chat.pop("_app_back_ask", None); return None
    return [{"id": "back" + uuid.uuid4().hex[:12], "type": "function", "function": {"name": name, "arguments": json.dumps({"words": _text(last)[:200]}, ensure_ascii=False)}}]


def hand_over(got, root, home=None):
    """Puts the finished program where the person finds it. The version before is put aside with its entries, see states()."""
    p, name = got["p"], got["p"]["name"]; d, file = home, name.replace(" ", "-")       # no spaces: the app finds made things by their path in a text
    if not d:
        day = time.strftime("%Y-%m-%d"); d, i = os.path.join(root, file, day), 2
        while os.path.exists(d):
            d, i = os.path.join(root, file, "%s-%d" % (day, i)), i + 1
    s = os.path.join(d, "source"); os.makedirs(s, exist_ok=True); exe = os.path.join(d, file + ".exe")

    def fill(to):
        put = lambda f, t: open(os.path.join(to, f), "w", encoding="utf-8", newline="\r\n").write(t)
        put("MainWindow.xaml", p["xaml"]); put("MainWindow.xaml.cs", p["code"]); _put(os.path.join(to, "program.json"), {k: p.get(k) for k in ("name", "id", "icon", "color", "steps", "again", "keep")})
        for f in ("Frame.cs", "Core.cs", "CoreWindow.cs", "Theme.xaml", "app.manifest", "icon.ico"):
            if os.path.isfile(os.path.join(os.path.dirname(got["exe"]), f)):
                shutil.copy2(os.path.join(os.path.dirname(got["exe"]), f), to)
        pic = (got["result"].get("pics") or [None])[0]
        if pic:
            shutil.copy2(pic, os.path.join(to, "picture.png"))
    if home:
        with _lock:
            source_of(exe); n = _own(p, exe); data = _copy(n); got["no_copy"] = data is None

            def whole(to):
                fill(to); shutil.copy2(got["exe"], os.path.join(to, file + ".exe"))
            if not _switch(exe, whole, "", n, data=data or "", leave=("picture.png",), now=_stamp(_taken(exe, n))):          # works while it is open, too
                raise OSError("the program could not be put in its place")
    else:
        fill(s); shutil.copy2(got["exe"], exe)
    with open(os.path.join(d, "How to use and change it.txt"), "w", encoding="utf-8-sig", newline="\r\n") as f:
        f.write(README % (name, file, p.get("id") or name))
    return exe


def new_id(name):
    return "%s %s" % (name, uuid.uuid4().hex[:4])


def same(p, old):
    """Nothing but spaces and lines are different: it is still the same program."""
    even = lambda t: re.sub(r"\s+", "", t or ""); return all(even(p.get(k)) == even(old.get(k)) for k in ("xaml", "code"))


def _newer(exe):
    """The source was changed after the program was built: then building it is the change."""
    s = os.path.join(os.path.dirname(exe or ""), "source")
    try:
        return any(os.path.getmtime(os.path.join(s, f)) > os.path.getmtime(exe) + 2 for f in ("MainWindow.xaml", "MainWindow.xaml.cs"))
    except OSError:
        return False


def source_of(exe):
    """The program behind an .exe made here, or None."""
    s = os.path.join(os.path.dirname(exe or ""), "source")
    if _link(s) or any(_link(os.path.join(s, f)) for f in ("program.json", "MainWindow.xaml", "MainWindow.xaml.cs")):
        return None
    if os.path.isfile(os.path.join(s, "switch.json")):          # a switch was cut off: it is finished first
        _settle(os.path.dirname(exe))
    try:
        with open(os.path.join(s, "program.json"), encoding="utf-8-sig") as f:
            p = json.load(f)
        if not isinstance(p, dict):
            return None
        if p.get("name"):
            p["name"] = safe_name(p["name"])
        if p.get("id") and not _own({"id": p["id"]}, exe):          # not a place of its own
            p.pop("id")
        if p.get("from") and not _when(p["from"]):
            p.pop("from")
        for k, f in (("xaml", "MainWindow.xaml"), ("code", "MainWindow.xaml.cs")):
            with open(os.path.join(s, f), encoding="utf-8-sig") as x:
                p[k] = x.read()
        return p
    except (OSError, ValueError):
        return None


# ---------------------------------------------------------------- in a chat (magic_api calls these)
TOOL = {"type": "function", "function": {"name": "make__make_app", "description": "Make a real Windows program with its own window (an .exe to double-click: notes, timer, calculator, file renamer, tracker ...), or change the one made before in this chat. "
        "ALWAYS use this when the user wants a program, app or tool for their PC. Never write a web page or a script instead.", "parameters": {"type": "object", "properties": {
            "words": {"type": "string", "description": "What the user asked for, in their own words"}, "change": {"type": "boolean", "description": "true = change the program made before in this chat, false = a new program"}}, "required": ["words"]}}}
NOUN = r"(?:apps?|programm?[ae]?s?|software|tools?|utility|widget|anwendung|programa|aplicaci[o\u00f3]n|logiciel|application|applicazione)"
NEW_ONE = re.compile(r"(?i)\b(another|a new|a different|a second|ein(?:e|en)? (?:neue|andere|weitere)\w*|otr[ao]|un(?:e)? autre)\s+(?:\w+\s+){0,2}" + NOUN + r"\b")
A_NEW = re.compile(r"(?i)\b(an?|ein(?:e|en)?|une?|una|uma|some)\s+(?:[\w-]+\s+){0,6}?(?:" + NOUN + r"\b|[\w-]+ for (?:windows|my (?:pc|computer|laptop)))")
THE_ONE = re.compile(r"(?i)\b(the|this|that|my|your|der|die|das|den|dem|dein\w*|mein\w*|el|la|le)\s+(?:[\w-]+\s+)?" + NOUN + r"\b")
CHANGE = re.compile(r"(?i)^\W*(?:(?:please|bitte|ok|okay|now|jetzt|and|und|also|can you|could you|kannst du|i want you to|i'd like you to)\W+)*(?:(?:make|turn|set|put|move)\s+(?:the|it|its|this|that|all|every\w*|them|text|buttons?)\b|(?:add|remove|delete|change|rename|replace|swap|fix|repair|hide|enlarge|increase|move|improve|update|take out|get rid of)\b|mach\w*\s+(?:die|den|das|es|alle|sie|ihn)\b|f\u00fcg\w*|(?:\u00e4nder|entfern|l\u00f6sch|verschieb|tausch|reparier|vergr\u00f6\u00dfer)\w*|a\u00f1ad\w*|cambia\w*|quita\w*|pon\w*|ajout\w*|chang\w*|enl\u00e8v\w*|(?:it|the|there|es|der|die|das)\b.{0,50}\b(?:should|shouldn't|doesn't|does not|isn't|is too|are too|needs|soll\w*|ist zu|sind zu|geht nicht))")
LOOKS_LIKE = re.compile(r"(?i)\b(text|font|letters|buttons?|colou?rs?|window|dark|light|box(?:es)?|list|units?|row|column|menu|title|field|schrift|kn\u00f6pfe|knopf|farbe|fenster|dunkel|hell|liste|feld|bot[o\u00f3]n\w*|bouton\w*)\b")
SORRY = "I couldn\u2019t get this program to work this time. Nothing was changed. Try again?"
IS_PAGE = "This is a page that opens in your browser, not a program of its own."
THERE = "Your program can do that already: look for \u201c%s\u201d in its window. I changed nothing. If you meant something else, tell me once more in other words."
SAME = "Nothing in your program has changed this time. Could you tell me once more, in other words, what should be different?"
NOTHING = "No program was made or changed this time. If you wanted one, just try again."


_made = {"key": None, "at": 0.0, "all": {}, "rx": None}


def all_made():
    """{name: exe} of every program made here, newest first. Looked up again after a few seconds: this is asked at every step of every chat."""
    old, tops = os.path.join(K.create_api.OUT, "programs"), [os.path.join(filing.ROOT, "Programs")]
    try:
        tops += [os.path.join(filing.ROOT, filing.PROJECTS, x, "Programs") for x in os.listdir(os.path.join(filing.ROOT, filing.PROJECTS))]
    except OSError:
        pass
    where = []
    for t in [old] + tops:
        for x in os.listdir(t) if os.path.isdir(t) and not _link(t) else ():
            q = os.path.join(t, x)
            if os.path.isdir(q) and not _link(q):
                where += [(q, x)] if t == old else [(os.path.join(q, y), x) for y in os.listdir(q) if os.path.isdir(os.path.join(q, y)) and not _link(os.path.join(q, y))]
    key = tuple(where)
    if not where:
        return {}
    if _made["key"] == key and time.time() - _made["at"] < 20:
        return _made["all"]
    out = []
    for at_, d in where:
        if os.path.isfile(os.path.join(at_, "source", "switch.json")):
            _settle(at_)
        s = os.path.join(at_, "source", "program.json")
        exe = next((os.path.join(at_, f) for f in os.listdir(at_) if f.lower().endswith(".exe")), None) if os.path.isfile(s) else None
        if exe:
            out.append((os.path.getmtime(exe), d.replace("-", " "), exe))
    names = {n: e for _, n, e in sorted(out, reverse=True)}
    # one pattern for all names, the longest first; "to-do list" and "To Do List" are the same
    rx = "|".join(re.sub(r"(?:\\ )+", r"[ _-]+", re.escape(n)) for n in sorted(names, key=len, reverse=True))
    _made.update(key=key, at=time.time(), all=names, rx=re.compile(r"(?<!\w)(?:%s)(?!\w)" % rx) if rx else None, ref=re.compile(r"(?i)(?:\b(?:in|of|to|from|im|in der|in dem|von|en|dans)\s+(?:my|the|your|mein\w*|dein\w*|der|die|das|dem|mi|mon|ma)\s+|\b(?:my|the|your|mein\w*|dein\w*|der|die|das|dem|mi|el|la|mon|ma|le)\s+(?=(?:%s)\s+(?:app|program|programm|tool|programa|programme|application)\b))(?P<n>%s)(?!\w)" % (rx, rx)) if rx else None)
    return names


def _exe(name):
    k = lambda x: re.sub(r"[ _-]+", " ", x).lower(); return next((e for n, e in all_made().items() if k(n) == k(name)), None)


def is_new(said):
    return bool(NEW_ONE.search(said) or A_NEW.search(said) and not THE_ONE.search(said))


def is_change(said):
    """Words about something that is already there: "make the text bigger", "add a button", never "make me a timer"."""
    return bool(said) and not is_new(said) and bool(CHANGE.search(said))


WROTE_PAGE = re.compile(r"(?i)written: .+\.x?html?\b")


def surely(said):
    """A whole wish for a program, clear by its words alone."""
    return wanted(said) or not ELSE.search(said or "") and aim.look(said)[0] == "new" and aim.look(said)[1] is True


def wish(said):
    """Asks for a program, in so many words or in everyday ones ("something for my recipes, I want to find them by ...")."""
    return surely(said) or not ELSE.search(said or "") and aim.look(said)[0] == "new" and aim.look(said)[1] is not None and not re.match(r"(?i)\W*(?:also|and|plus|und|auch|au\u00dferdem|noch|then|dann)\b", said or "")          # "also a search box" goes on with the wish before


def aside(ms):
    """The places of pages the model wrote beside a program, for a message that asked for no page. They are there, but the talk goes on about the program."""
    out, turns, talk, last = set(), [], "", ""
    for i, m in enumerate(ms):
        if m.get("role") == "user" and not (m.get("auto") or m.get("app_push")):          # what comes by itself, and what they add in the middle, belongs to the message before
            if m.get("mid") and turns:
                turns[-1][0] += "\n" + _text(m)
            else:
                turns.append([_text(m), []])
        elif m.get("role") == "tool" and turns:
            n, c = str(m.get("name", "")), str(m.get("content"))
            if n.endswith("make_app") and re.match(r"Ready: |Changed: |Built, ", c):
                turns[-1][1].append((i, "app"))
            elif re.search(r"(?:write|edit)_file$", n) and re.match(r"(?i)(?:written|edited): .+\.x?html?\b", c):
                turns[-1][1].append((i, "page"))
    for said, did in turns[-40:]:          # further back nothing decides any more
        whole = said if len(said.split()) > 3 else last + "\n" + said          # "yes please": what they said yes to
        if len({k for _, k in did}) == 2 and not aim.page_asked(whole) and not (talk == "page" and aim.on_page(said)[0] == "page"):
            out |= {i for i, k in did if k == "page"}; did = [x for x in did if x[1] == "app"]
        talk = did[-1][1] if did else talk; last = said
    return out


def _made_last(chat, before=False):
    """The maker that made the last thing in this chat; what was refused made nothing. before = a page begun for this very message doesn't count, it was not what they asked for."""
    ms = chat.get("messages", []); at = _at(chat); no = aside(ms); ms = [m for i, m in enumerate(ms) if i not in no and not (before and i >= at and m.get("role") == "tool" and WROTE_PAGE.match(str(m.get("content"))))]
    return next((str(m.get("name", "")) for m in reversed(ms) if m.get("role") == "tool" and re.search(r"make_|write_file|edit_|split_work", str(m.get("name", ""))) and (str(m.get("name", "")).endswith("make_app") or not re.match(r"Not done(?!: it was stopped)|Set aside for the owner|Error\b|Blocked:|Not split|The user declined", str(m.get("content")))) and not own_source(chat, m)), "")


def _page_last(chat):
    """The last page or program made before this message was a page: what they write now is about that page."""
    ms = chat.get("messages", []); no = aside(ms)
    for m in reversed([m for i, m in enumerate(ms[:_at(chat)]) if i not in no]):
        if m.get("role") == "tool":
            n, c = str(m.get("name", "")), str(m.get("content"))
            if n.endswith("make_app") and re.match(r"Ready: |Changed: |Built, ", c):
                return False
            if re.search(r"(?:write|edit)_file$", n) and re.match(r"(?i)(?:written|edited): .+\.x?html?\b", c):
                return True
    return False


# "now make it a Windows program", "mach daraus ein Programm": the page itself is what is made into one, never "I like it, now make me a program for my books"
_PR = r"(?:program\w*|app|exe|application|software|programm)\b"; _PG = r"(?:it|this|that|(?:(?:this|that|the|my|our) )?(?:web ?)?(?:page|site|website))"
FROM_PAGE = re.compile(r"(?i)\b(?:make|turn|convert|change|have|want|need|get|give me|rebuild|build) " + _PG + r"\b(?: now)? (?:(?:in)?to |as |be )?(?:(?:an?|my) )?(?:[\w-]+ ){0,2}?" + _PR + r"(?! (?:for(?! (?:windows|(?:my|the|this|our) (?:pc|computer|laptop))\b)|that (?:counts|tracks)) )(?!.{0,20}\b(?:that|which|where)\b(?! i can (?:start|open|run)))|\b(?:" + _PR + r"|windows version) (?:out )?of " + _PG
                       + r"\b|\bdaraus\b[^.!?,\n]{0,20}" + _PR + r"|\b(?:das|es|dies|die (?:web)?seite)\b (?:\w+ )?(?:als|zu|in) (?:einem?|ein)?\s?(?:[\w-]+ )?" + _PR + r"|^\W*(?:(?:please|bitte|now|jetzt)\W+)*(?:as an?|als) (?:[\w-]+ )?" + _PR)


class _Reader(html.parser.HTMLParser):
    """What a person reads on a page, by its headings. Not what stands in the head, in scripts and on buttons."""
    NOT = ("script", "style", "head", "svg", "template", "button", "nav", "option", "title", "noscript"); FLOW = ("b", "i", "em", "strong", "span", "small", "u", "a", "sup", "sub", "mark", "font", "label")

    def __init__(self):
        super().__init__(convert_charrefs=True); self.out, self.off, self.head, self.line = [["", []]], [], 0, ""

    def end(self):
        s = " ".join(self.line.split()); self.line = ""
        if re.search(r"\w", s):
            self.out.append([s, []]) if self.head else self.out[-1][1].append(s)

    def handle_starttag(self, tag, attrs):
        if tag not in self.FLOW:
            self.end()
        if tag in self.NOT and tag != "head":
            self.off.append(tag)
        if tag == "footer":          # not part of the last chapter
            self.out.append(["", []])
        if re.fullmatch("h[1-6]", tag) and not self.off:
            self.head = 1

    def handle_endtag(self, tag):
        if tag in self.off:
            self.line = ""; del self.off[self.off.index(tag):]; return
        if tag not in self.FLOW:
            self.end()
        if re.fullmatch("h[1-6]", tag):
            self.head = 0

    def handle_startendtag(self, tag, attrs):
        if tag not in self.FLOW:
            self.end()

    def handle_data(self, data):
        if not self.off and len(self.line) < 4000:
            self.line += data


def page_parts(t):
    """-> [(heading, [lines])]"""
    r = _Reader()
    try:
        r.feed(re.sub(r"<!--(?:(?!-->)[\s\S]){0,20000}-->", " ", t[:300000]) if t.count("<!--") < 500 else t[:300000]); r.close()
    except (AssertionError, ValueError):          # a page that isn't one
        pass
    r.end(); return [(h, l) for h, l in r.out if h or l]


def _page_of(chat):
    """The page this chat made last, when the talk is about it. -> page_parts"""
    if not _page_last(chat):
        return []
    ms = chat.get("messages", []); no = aside(ms)
    for i in reversed(range(_at(chat))):
        m = ms[i]; c = re.match(r"(?i)(?:written|edited): (.+\.x?html?)\b", str(m.get("content"))) if i not in no and m.get("role") == "tool" and re.search(r"(?:write|edit)_file$", str(m.get("name", ""))) else None
        if c and nogo.far(c.group(1)):          # a page on another PC is never fetched for this
            return []
        if c:
            try:
                with open(c.group(1), encoding="utf-8", errors="replace") as f:
                    return page_parts(f.read(2000000))
            except OSError:
                return []
    return []


MONEY = re.compile(r"[$\u20ac\u00a3\u00a5]\s?\d|\d\s?(?:[$\u20ac\u00a3\u00a5]|(?:eur|euro|usd|dollars?|chf)\b)", re.I); CLOCK = re.compile(r"\b\d{1,2}(?::\d\d)?\s?(?:am|pm|a\.m\.|p\.m\.|uhr|h)\b|\b\d{1,2}:\d\d\b", re.I)
NOFACT = re.compile(r"(?i)\u00a9|copyright|all rights|alle rechte|\bversion\b|\bv\d|updated|aktualisiert|\bstand:|[$\u20ac\u00a3]\s?0(?:[.,]00?)?(?![\d.,])|^\W*\d\d:\d\d:\d\d\W*$")


def _numbers(s):
    """The numbers in a text by their value: 45.00, 45 and 45m are the same, 1,200 can be 1200. -> [set of values]"""
    out = []
    for n in re.findall(r"\d[\d.,]*", re.sub(r"(\d{1,2}):00\b", r"\1", s)):
        n = n.strip(".,"); v = set()
        for x in (n.replace(",", ""), n.replace(".", "").replace(",", ".")):
            try:
                v.add(float(x))
            except ValueError:
                pass
        out.append(v)
    return out


CONTROL = "Button|ToggleButton|RepeatButton|CheckBox|RadioButton|MenuItem|TabItem|TextBox|PasswordBox|ComboBox|DatePicker|Slider|ListBox|ListView|DataGrid|Expander"
WIPE = re.compile(r"(?i)\b(?:remov\w*|delet\w*|drop|get rid|take (?:\w+ ){0,4}(?:out|away|off)|without|instead|replac\w*|merg\w*|combin\w*|simpl\w+|fewer|start over|from scratch|weg|entfern\w*|l\u00f6sch\w*|ohne|statt\w*|einfacher)\b")


def controls(xaml):
    """Everything a person can press, tick or type into: [(kind, what stands on it, its names in the code)]"""
    out, x = [], re.sub(r"(?s)<!--.*?-->|<(?:\w+\.)?(?:Style|ControlTemplate)\b[^>]*(?<!/)>.*?</(?:\w+\.)?(?:Style|ControlTemplate)>", "", xaml or "")
    for m in re.finditer(r"""<(?:\w+:)?(%s)\b((?:[^<>"']|"[^"]*"|'[^']*')*?)(/>|>)""" % CONTROL, x):
        a = {k: v[1:-1] for k, v in re.findall(r"""([\w.:-]+)\s*=\s*("[^"]*"|'[^']*')""", m[2])}; inside = ""
        if m[3] == ">" and m[1] in ("Button", "ToggleButton", "CheckBox", "RadioButton"):          # its words stand between the brackets
            body = x[m.end():max(m.end(), x.find("</%s>" % m[1], m.end()))]; inside = " ".join(re.findall(r"""\bText\s*=\s*"([^"{]+)\"""", body)) or re.sub(r"<[^>]*>", " ", body)
        label = html.unescape(next((a[k] for k in ("Content", "Header", "AutomationProperties.Name", "ToolTip") if a.get(k) and not a[k].startswith("{")), "") or inside).strip()
        ids = {a[k] for k in ("x:Name", "Name", "Click", "Checked", "Command", "CommandParameter", "Tag") if a.get(k)} | {b for v in a.values() for b in re.findall(r"\{Binding\s+(?:Path=)?(\w+)", v)}
        out.append((m[1], label, frozenset(ids)))
    return out


def parts_gone(old, p, said):
    """0.2.24 (B3): what could be pressed or filled in before a change and can't any more, though nobody asked for that. Another word on the same button, or a new place for it, is no loss. -> like lead.judge"""
    was, now = controls((old or {}).get("xaml")), controls(p.get("xaml")); out = []; even = lambda t: re.sub(r"[\W_]+", " ", t).strip().casefold(); low = even(said or "")
    labels, ids = {even(l) for _, l, _ in now if l}, set().union(*[i for _, _, i in now]) if now else set(); code = p.get("code") or ""
    if WIPE.search(said or ""):          # something was to go: only what they named or could mean by it is left to the list of the wish
        return []
    many = [x for _, _, i in was for x in i]          # one name for many buttons, as on a calculator, says nothing about one of them
    for kind, label, own in was:
        own = {x for x in own if many.count(x) == 1}
        name = label or next((re.sub(r"(?<=[a-z])(?=[A-Z])", " ", re.sub(r"(?i)^(?:txt|btn|cmb|chk|dp|lst|tb|cb)(?=[A-Z])|(?:box|button|list|field|input|combo)$", "", x)) for x in sorted(own)), "")
        if not name or label and even(label) in labels or own & ids or label and len(label) > 2 and '"%s"' % label in code:
            continue
        if any(w in low.split() for w in even(name).split() if len(w) > 3):          # they talked about it
            continue
        what = "the field" if kind in ("TextBox", "PasswordBox", "ComboBox", "DatePicker", "Slider") else "the list" if kind in ("ListBox", "ListView", "DataGrid") else "the page" if kind == "TabItem" else "the choice" if kind in ("CheckBox", "RadioButton") else "the button"
        g = {"t": "%s \u201c%s\u201d" % (what, name.strip()), "why": "it was there before this change, and nobody asked to take it away", "said": True, "new": False}
        if g not in out:
            out.append(g)
    return out[:8]


def page_gaps(parts, p):
    """What stands on the page as a fact (prices and what they are for, opening hours, phone, address, e-mail) and nowhere in the program made from it. Other sentences may be put differently, they are never missed. -> like lead.judge"""
    code = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), p.get("code") or ""); prog = html.unescape(p.get("xaml") or "") + "\n" + code; low = prog.casefold()
    have = set().union(*_numbers(prog)); digits = re.sub(r"(?<=\d)[\s().\-/]+(?=\d)", "", re.sub(r"[()]", " ", prog)); out = []; words = lambda s: [w for w in re.findall(r"[^\W\d_]{4,}", s.casefold())]
    said = lambda s: not words(s) or any(w[:max(4, len(w) - 1)] in low for w in words(s)); also = lambda s, v: v | ({x + 12 for x in v if x < 12} if re.search(r"(?i)\d\s?p\.?m\b", s) else {x - 12 for x in v if 12 < x < 24} if re.search(r"\d:\d\d", s) else set()); known = lambda s: all(also(s, v) & have for v in _numbers(s))
    for head, lines in parts:
        lost = []; menu = sum(bool(MONEY.search(l)) for l in lines) > 1
        for i, l in enumerate(lines):
            if len(l) > 120 or NOFACT.search(l):
                continue
            mail = re.search(r"[\w.+-]+@[\w-]+\.\w+", l); tel = re.sub(r"\D", "", l)
            if mail:
                gone = mail.group(0).casefold() not in low
            elif MONEY.search(l) or CLOCK.search(l):
                gone = not known(l) or not said(l)
            elif 7 <= len(tel) <= 15 and re.search(r"\d[\s()./-]+\d", l) and not re.search(r"[^\W\d_]{3,}.*[^\W\d_]{3,}", l):
                gone = tel not in digits and tel[-7:] not in digits
            elif re.search(r"\b(?:(?!19|20)\d{4}|\d{5})\b", l) and len(words(l)) > 1 or re.search(r"(?i)\b\d+\w? [\w ]*(?:street|st|road|rd|avenue|ave|lane|drive)\b|(?:stra\u00dfe|str\.|weg|platz) \d", l):
                gone = not known(l) or not said(l)
            else:          # the name of what the price below belongs to
                gone = menu and len(l.split()) < 7 and any(MONEY.search(x) and not words(x) for x in lines[i + 1:i + 3]) and not said(l)
            if gone:
                lost.append(l)
        if lost:
            out.append({"t": ("%s: %s" % (head, ", ".join(dict.fromkeys(lost))) if head else ", ".join(dict.fromkeys(lost)))[:300], "why": "it stands on the page this program is made from", "said": True, "new": False})
    return out[:8]


def _mine(chat, said):
    """The program of this chat, as long as the talk is still about it: nothing else was made since, or it is named."""
    exe = chat.get("_app"); last = _made_last(chat, True)
    return exe if exe and os.path.isfile(exe) and (not last or last.endswith("make_app") or THE_ONE.search(said or "") or (meant_one(chat, said) == exe and _named(exe).lower() in re.sub(r"[ _-]+", " ", said or "").lower())) else None


def _named(exe):
    return re.sub(r"[ _-]+", " ", os.path.splitext(os.path.basename(exe or ""))[0])


def _note(chat, rec):
    """A line for the log. A note that can't be written never ends an answer."""
    try:
        K.run_log(chat, rec)
    except Exception:
        pass


def _last_lines(chat):
    """The last lines before this message, short: "yes, like that one" means nothing without them."""
    l = [("They: " if m["role"] == "user" else "You: ") + " ".join(_text(m).split())[-300:] for m in chat.get("messages", [])[:_at(chat)] if m.get("role") in ("user", "assistant") and not m.get("auto") and not m.get("draft") and _text(m)]
    return "\n".join(l[-4:])


def _aim(chat, said, ask=False):
    """-> (kind, sure) of this message. Found out once and then kept for this message: also when the program is there in the middle of the answer."""
    key = [_at(chat), (said or "")[:200]]; c = chat.get("_app_aim") or {}; said = K.whatfor.answered(chat, said) or said if hasattr(K, "whatfor") else said          # the answer to "What should it do?"
    if c.get("key") == key and (c.get("asked") or c.get("sure") is True or not ask):
        return c["kind"], c["sure"]
    exe = _mine(chat, said); page = not exe and _page_last(chat); kind, sure = aim.on_page(said) if page else aim.look(said, bool(exe), _named(exe))
    if page and is_new(said) and wanted(said) and kind == "page" or not page and kind != "page" and sure is not True and (wanted(said) if not exe else is_new(said) and wanted(said)):          # the other languages
        kind, sure = "new", True
    if sure is True and kind in ("new", "change") and aim.job(said):          # "sort the files in my Downloads folder": the model is asked first
        sure = False
    asked = clear = False
    if ask and sure is not True and hasattr(K, "quick"):
        asked = True
        try:
            p = source_of(exe) if exe else None
            kind, clear = aim.ask(lambda q: K.quick(K.answer_model(chat), q, 8, temp=0, limit=45), said, bool(exe), _named(exe), built(p) if p else "", _last_lines(chat), page); sure = False
        except K.StoppedByUser:
            raise
        except Exception as e:          # no answer: the program
            kind = "page" if page else kind or ("change" if exe else "new"); _note(chat, {"event": "app_aim_lost", "why": type(e).__name__})
    if ask:          # what was decided and by whom, never what was said
        _note(chat, {"event": "app_aim", "kind": kind or "other", "by": "model" if asked else "words", "app": bool(exe)})
        chat["_app_aim"] = {"key": key, "kind": kind, "sure": sure, "asked": asked, "clear": clear}
    return kind, sure


def settle(chat, said):
    """Before the answer begins: is it about a program? Asked only when the words leave it open."""
    chat.pop("_app_else", None)          # left over from an answer that was stopped
    if not compiler() or not (said or "").strip() or ELSE.search(said) or chat.get("_app_ask") or GO_ON.search(said) or left(chat, said):
        return
    kind, sure = _aim(chat, said)
    _aim(chat, said, ask=True) if sure is True or sure is False and (chat.get("plain") or _mine(chat, said)) else None


def meant_one(chat, said=""):
    """The program that is meant: one that is clearly named ("in my Calendar", "the Calendar app"), else the one of this chat, else the last one named here."""
    if not all_made():
        return None
    said = (said or "")[:1500]; m = _made["ref"].search(said)
    own = chat.get("_app"); own = own if own and os.path.isfile(own) else None
    if m and (not own or re.match(r"(?i)\s+(?:app|program|programm|tool|programa|programme|application)\b", said[m.end():]) or re.match(r"(?i)\W*(?:in|im|en|dans) (?:my|mein\w*|mi|mon|ma)\b", said) and m.start() < 4):
        return _exe(m.group("n"))          # in a program's own chat "next to the calendar" is a part of its window, "the Calendar app" is the other one
    if own:
        return own
    texts = [said] + [(m.get("content") if isinstance(m.get("content"), str) else " ".join(x.get("text", "") for x in m.get("content") or [] if isinstance(x, dict))) or "" for m in chat.get("messages", [])[-24:][::-1] if not m.get("auto") and m.get("role") in ("user", "assistant")][:12]
    for t in texts:
        hit = [m.group(0) for m in _made["rx"].finditer(t[-4000:])]
        if hit:
            return _exe(hit[-1])
    return None


def asked_one(chat, said):
    """The answer to "Which program do you mean ...?": the program, or None when the message is about something else."""
    names, w = [n for n in chat.get("_app_names") or list(all_made())[:4] if _exe(n)], re.sub(r"[ _-]+", " ", said or "").lower().strip(" .!?")
    if not names or len(w) > 120:
        return None
    hit = [n for n in names if re.search(r"(?<!\w)%s(?!\w)" % re.escape(re.sub(r"[ _-]+", " ", n).lower()), w)]
    if not hit and len(w.split()) <= 6:
        order = next((i for i, rx in enumerate((r"\b(first|1st|erste\w*|primer\w*|premi\w*|latest|newest)\b|^1$", r"\b(second|2nd|zweite\w*|segund\w*|deuxi\w*)\b|^2$", r"\b(third|3rd|dritte\w*|tercer\w*|troisi\w*)\b|^3$", r"\b(fourth|4th|vierte\w*)\b|^4$")) if re.search(rx, w)), None)
        if order is not None and order < len(names):
            return _exe(names[order])
        if re.search(r"\b(last|letzte\w*)\b", w):
            return _exe(names[-1])
        if len(names) == 1 and re.match(r"(yes|yep|yeah|ja|genau|s\u00ed|oui|that one|this one|the one)\b", w):
            return _exe(names[0])
        hit = [n for n in names if any(len(x) > 3 and re.search(r"\b%s\b" % re.escape(x), w) for x in re.sub(r"[ _-]+", " ", n).lower().split())]
    return _exe(hit[0]) if len(hit) == 1 else None


def since(chat):
    """Everything after the user's last message."""
    msgs = chat.get("messages", []); at = max((i for i, m in enumerate(msgs) if m.get("role") == "user" and not m.get("auto") and not m.get("mid")), default=0)
    return msgs[at:]


GO_ON = re.compile(r"(?i)^\W*(?:please |bitte )?(?:continue|carry on|go on|keep going|try again|once more|finish it|weiter|mach weiter|versuch(?:'s| es)? (?:noch ?mal|nochmal)|noch ?mal|sigue|contin\u00faa|otra vez|continue[rz]?|encore|r\u00e9essaie|continua|riprova)(?: (?:please|bitte|with it|damit|por favor))?\W*$")


def left(chat, said):
    """The unfinished program of this chat, when it is asked for again (Try again, "carry on"). Short words like "continue" or "yes please" only count right after it: after a story they mean the story."""
    u = chat.get("_app_left"); said = (said or "").strip()
    if not u or not said:
        return None
    if said == u.get("said") and len(said.split()) > 3:
        return u
    ms = chat.get("messages") or []; at = _at(chat); at = at if at < len(ms) and said in _text(ms[at]) else len(ms)          # where this message stands
    before = next((i for i in range(at - 1, -1, -1) if ms[i].get("role") == "user" and not ms[i].get("auto") and not ms[i].get("mid")), -1)
    last = next((_text(m) for m in reversed(ms[:at]) if m.get("role") == "assistant" and _text(m)), "")
    near = at == u.get("at") or (last == u["end"] if u.get("end") else before >= 0 and before == u.get("at"))          # sent again, or right after its last words, or right after it was cut off
    return u if near and (said in (u.get("said"), u.get("mine")) or GO_ON.search(said)) else None


def _text(m):
    c = m.get("content")
    return (" ".join(x.get("text", "") for x in c if isinstance(x, dict)) if isinstance(c, list) else str(c or "")).strip()


DECIDE = re.compile(r"(?i)^\W*(?:(?:just|ok(?:ay)?|yes|well|please|then)\W+)*(?:you (?:can )?(?:decide|choose|pick)|(?:make|take) (?:all |all of )?the decisions?|decide (?:it |that |all |everything )?(?:for )?yourself|your (?:choice|call)|do (?:it|that|whatever)|up to you|surprise me|start|begin|yes|ja|entscheide?\b|mach (?:einfach|es)|d\u00e9cide|decide t\u00fa)\b.{0,80}$")
MISSES = re.compile(r"(?i)\b(?:you |it |has |hast |du )?(?:forgot|forgotten|vergessen|left out|missed)\b|\b(?:is|are|'s|still) missing\b|\bi (?:can't|cannot|can\u2019t|don't|don\u2019t|do not) (?:see|find)\b(?!\s+(?:why|how|what|when|who|if|whether|that|out|the (?:point|sense|difference|reason)|any (?:reason|point|sense))\b)|\b(?:there is|there's|there\u2019s|there are|it has|has) (?:no|not any|not a)\b|\b(?:doesn't|doesn\u2019t|does not) (?:have|show|let|save|keep)\b|\bfehl(?:t|en)\b|\bes gibt kein|\bfalta\b|\bno (?:hay|veo)\b|\bil manque\b|\bil n'y a pas\b")
IT = re.compile(r"(?i)\bit(?:['\u2019]s| is| has| had| does| doesn| can| still| needs| lacks| won| forgot| only)\b|\b(?:in|on|with) it\b|\byou (?:have |'ve )?(?:forgot|forgotten|left out|missed)\b|\bdu hast\b.*\bvergessen\b|\b(?:es|sie) (?:hat|fehlt|kann)\b|\bdarin\b")
PART = re.compile(r"(?i)\b(export|import|search|sort\w*|filter\w*|totals?|sum|option|settings?|feature|function|dark mode|suche|summe|einstellung\w*)\b")
COMMON = set("make made want need please could would should that this with have from your what when where which there their they them then than also some more about just like into program programs application windows something everything into write build create give show each every other only very much many does dont".split())


def _spoken(chat, said):
    """[(place, words)] of the person's messages since the last finished program, the newest last; the present one is always there."""
    ms = chat.get("messages") or []; at = _at(chat); here = at < len(ms) and _text(ms[at]) and _text(ms[at]) in said or at < len(ms) and said in _text(ms[at]); end = at if here else len(ms); out = [(end, said)]
    for i in range(end - 1, -1, -1):
        m = ms[i]
        if m.get("role") == "tool" and str(m.get("name", "")).endswith("make_app") and re.match(r"Ready: |Changed: |Built, ", str(m.get("content"))):
            break
        if m.get("role") == "user" and not m.get("auto") and m.get("source") != "companion":
            w = str(m.get("said") or "").strip() if m.get("mid") else _text(m)
            if w:
                out.insert(0, (i, w))
    return out


def pending(chat, said):
    """A program was asked for a little earlier and has not been made yet."""
    return any(wish(w) for _, w in _spoken(chat, said)[:-1][-4:])


def told(chat, said, order="", room=24000):
    """Everything the person said for this wish, oldest first, word for word: a wish can be spread over some messages. Where it begins: at the last message that asks for a program, and before that as far as they speak of the same thing (two words in common at least), never past another whole wish."""
    l = [w for _, w in _spoken(chat, said)]; at = len(l) - 1
    if is_new(said) and NEW_ONE.search(said):
        return [said]
    if not surely(said):
        new = wish(said)          # an open wish with a thing of its own ("a packing checklist") begins at itself, any other goes back to a sure one, at most four messages
        if not new or not (aim.A_THING.search(said) or aim.A_PROG.search(said) or aim.SOME.search(said)):
            at = next((i for i in range(len(l) - 2, max(-1, len(l) - 5) if new else -1, -1) if surely(l[i])), at if new else next((i for i in range(len(l) - 2, -1, -1) if wish(l[i])), at))
    key = lambda s: {w[:5] for w in re.findall(r"[^\W\d_]{4,}", s.lower()) if w not in COMMON}; pool = key(order).union(*(key(w) for w in l[at:])); i = at - 1; whole = surely(l[at])
    while i >= 0 and at - i <= 3 and not (whole and surely(l[i])):          # up to two messages about something else in between
        if len(key(l[i]) & pool) > 1:
            at = i; pool |= key(l[i])
        i -= 1
    out = []
    for w in reversed(l[at:]):          # only if it is far too long for the model the oldest go
        if out and len(w) > room:
            break
        out.insert(0, w); room -= len(w)
    return out


def space(model):
    """How many letters of the person's words fit beside the guide, the program and the answer: a quarter of what this model can hold."""
    try:
        n = int(K.ctx_of(model) or 0)
    except Exception:
        n = 0
    return max(3000, min(60000, n * 3 // 4)) if n else 24000


def _at(chat):
    """Where the person's last message stands."""
    return len(chat.get("messages") or []) - len(since(chat))


def misses(chat, said):
    """Something is missing in the program, and not a cat or a file: the same part of the sentence speaks of the program, of a part of it, or to the one who made it."""
    name = re.sub(r"[ _-]+", " ", os.path.splitext(os.path.basename(chat.get("_app") or ""))[0]).lower()
    for s in re.split(r"(?<=[.!?,;])\s+|\n", said or ""):
        if MISSES.search(s) and not re.search(r"(?i)" + _PATH, s) and (IT.search(s) or LOOKS_LIKE.search(s) or PART.search(s) or THE_ONE.search(s) or name and name in re.sub(r"[ _-]+", " ", s).lower()):
            return True
    return False


def _page(chat):
    """The last answer offered a page because no program can be made here: a "yes" means the page."""
    ms = chat.get("messages") or []; last = next((_text(m) for m in reversed(ms[:_at(chat)]) if m.get("role") == "assistant" and _text(m)), "") or next((_text(m) for m in reversed(ms) if m.get("role") == "assistant" and _text(m)), "")
    return bool(re.search(r"(?i)\bas a (?:web ?)?page\b", last[-600:])) or not compiler()


def own_source(chat, m):
    """This step wrote into the source of the program of this chat: that is still about the program, and the program itself is as it was."""
    w = re.match(r"(?:edited|written): (.+)", str(m.get("content"))); d = os.path.join(os.path.dirname(chat.get("_app") or ""), "source")
    return bool(w and chat.get("_app") and os.path.normcase(os.path.normpath(w.group(1).strip())).startswith(os.path.normcase(os.path.normpath(d)) + os.sep))


def unbuilt(chat, m):
    """...and the program wasn't built after it, by nobody."""
    if not own_source(chat, m):
        return False
    try:
        return os.path.getmtime(re.match(r"(?:edited|written): (.+)", str(m.get("content"))).group(1).strip()) > os.path.getmtime(chat["_app"])
    except OSError:
        return True


def about_it(chat, said):
    """Is this message about a program: "new", "change" or ""? Only when nothing else was made in between."""
    if chat.get("_app_ask"):
        if asked_one(chat, said):
            return "change"
        chat.pop("_app_ask", None); chat.pop("_app_names", None)          # they talk about something else now
    if left(chat, said):
        return "new"
    if (GO_ON.search(said or "") or DECIDE.search(said or "")) and not chat.get("_app_left") and not _page(chat) and not _page_last(chat) and any(wish(w) for _, w in _spoken(chat, said)[-2:-1]):          # the wish stands right before it
        return "new"
    said = said if len(said or "") < 1500 else said[:400]
    if ELSE.search(said or ""):
        return ""
    kind, sure = _aim(chat, said)
    if kind == "page":
        return ""
    if _mine(chat, said):
        if sure is True or (chat.get("_app_aim") or {}).get("key") == [_at(chat), said[:200]]:
            return kind
        return "change" if is_change(said) or misses(chat, said) else ""          # open, and nobody was asked yet
    if is_change(said) and (_made_last(chat).endswith("make_app") or not _made_last(chat) and LOOKS_LIKE.search(said) and meant_one(chat, said)):
        return "change"
    if is_change(said):
        return ""
    if sure is not True and (chat.get("_app_aim") or {}).get("key") != [_at(chat), said[:200]]:          # open, and nobody was asked yet
        return ""
    return kind


def lines(chat, said):
    """Extra words for the system prompt."""
    if chat.get("_app_else"):
        return [AS_PAGE]
    kind = about_it(chat, said); exe = meant_one(chat, said) if kind == "change" or chat.get("_app") else None
    if not kind and _page_last(chat) and not _mine(chat, said):
        return ["The last thing made in this chat is a PAGE. When this message is about how something looks or what it says, it is about that page: change its file."]
    if kind == "change" or exe:
        p = source_of(exe) if exe else None
        if p:
            p["missing"] = ((chat.get("_app_wish") or {}).get(p.get("id")) or {}).get("missing")
        real = "\nWHAT IS REALLY IN IT (read from the finished program): %s.%s\nAnswer questions about it only from this list, not from what was talked about or ordered. When they ask for or miss something that is not in the list, never say it is there: say that it isn't in it yet and put it in with make_app." % (built(p), " Asked for, but not in it: " + "; ".join(p["missing"]) + "." if p.get("missing") else "") if p else ""
        return ["THE PROGRAM you made is \u201c%s\u201d. When the user wants anything about it changed, added or repaired, your only step is make_app with change=true and their words. Don't write code yourself, don't look for files." % (os.path.splitext(os.path.basename(exe))[0].replace("-", " ") if exe else "one of those made before") + real]
    if kind == "new" and not certain(chat, said):
        return ["This may be a request for a WINDOWS PROGRAM: something they will use themselves on this PC. If so, call make_app with the user's own words instead of writing a page or a script. If they want something else, just do that."]
    if kind == "new":
        return ["This request is for a WINDOWS PROGRAM. Your first step is make_app, with the user's own words. Do not write a page or a script for it, and don't ask first."]
    return []


def elsewhere(chat, said):
    """Another language, a script, a path, a project that is there already: then files are the right way. In doubt the model is left alone."""
    if ELSE.search(said or "") or MAYBE.search(said or ""):
        return True
    try:
        return bool(chat.get("project") and (K.projects().get(chat["project"]) or {}).get("folder"))
    except Exception:
        return bool(chat.get("project"))


AS_PAGE = "THE PROGRAM did not work out this time. A page is better than nothing: make the same thing now as ONE .html file (write_file) that works without internet and keeps what is typed in (localStorage). Don't call make_app again. Say plainly that it is a page and not the program."
A_PAGE = re.compile(r"(?i)\.x?html?$")


def certain(chat, said):
    """Is it certain that they want a program (made or changed)? Only then is a step turned back. What is only likely is suggested, never forced: a file, a command and a page go through."""
    if chat.get("_app_ask") or left(chat, said):
        return True
    if GO_ON.search(said or "") or DECIDE.search(said or ""):          # "go on": as certain as the wish right before it
        return any(surely(w) for _, w in _spoken(chat, said)[-2:-1])
    kind, sure = _aim(chat, (said or "")[:400] if len(said or "") >= 1500 else said)
    return kind in ("new", "change") and (sure is True or bool((chat.get("_app_aim") or {}).get("clear")))


def _veto(chat, said):
    """The words sound like the program, but the model says clearly: something else. Asked once, and only before a step would be turned back."""
    c = chat.get("_app_aim") or {}
    if "veto" not in c:
        exe = _mine(chat, said); c["veto"] = False
        if (exe or not aim.A_PROG.search(said)) and not c.get("asked") and hasattr(K, "quick"):
            try:
                p = source_of(exe) if exe else None; c["veto"] = aim.ask(lambda q: K.quick(K.answer_model(chat), q, 8, temp=0, limit=45), said, bool(exe), _named(exe), built(p) if p else "", _last_lines(chat)) == ("", True)
            except K.StoppedByUser:
                raise
            except Exception:
                pass
            if c["veto"]:
                _note(chat, {"event": "app_aim_other"})
    return c["veto"]


def at_work(chat):
    """This message's job has written files or run commands already: then it is another job, and nothing is turned back any more."""
    return any(m.get("role") == "tool" and re.search(r"(?:write_file|edit_file|run_command|split_work)$", str(m.get("name", ""))) and not re.match(r"Not done|Error\b|Not split", str(m.get("content"))) for m in since(chat))


def _is_page(name, args):
    a = args or {}; return name.endswith("write_file") and bool(A_PAGE.search(str(a.get("path") or "").strip()) or re.match(r"(?i)\s*(?:<!doctype html|<html)", str(a.get("content") or "")))


def pages(chat):
    """A page was written since the person's last message."""
    return any(m.get("role") == "tool" and str(m.get("name", "")).endswith("write_file") and WROTE_PAGE.match(str(m.get("content"))) for m in since(chat))


OWN_SOURCE = r"\.(?:cs|csproj|sln|xaml|pyw?|ps1|bat|cmd|vbs|ahk|exe)\b"          # a program written by hand
WRITES_ONE = re.compile(r"(?i)(?:>|\b(?:set-content|add-content|out-file|new-item|writealltext|tee(?:-object)?)\b)[^\n|;]{0,300}?(\.x?html?\b|" + OWN_SOURCE + r")")
BUILDS_ONE = re.compile(r"(?i)\b(?:csc(?:\.exe)?\s+\S|dotnet\s+(?:new|build|publish)\b|msbuild\b|pyinstaller\b|ps2exe\b|add-type\b[^\n]{0,200}-outputassembly\b)")


def starts_what(name, args):
    """What this step itself would begin: "page", "program" (source written or built by hand) or "" (everything else: reading, moving, notes, tables, pictures ...). Only a page or such a source can be the wrong thing."""
    a = args if isinstance(args, dict) else {}; path = str(a.get("path") or "").strip()
    if name.endswith("write_file"):
        if re.match(r"[A-Za-z]:[\\/]", path) and os.path.exists(path):          # it is there already: nothing new begins
            return ""
        return "page" if _is_page(name, a) else "program" if re.search(OWN_SOURCE + "$", path, re.I) else ""
    if name.endswith("run_command"):
        w = str(a.get("command") or ""); m = WRITES_ONE.search(w)
        return "program" if BUILDS_ONE.search(w) else "" if not m else "page" if "htm" in m.group(1).lower() else "program"
    return ""


def instead(chat, name, said, args=None):
    """A program is certainly wanted and this very step begins a page or a hand-written program instead: it is sent to the maker, once a message. Then the model does what it has decided. -> the words for it, or nothing
    What the step does comes first: any other step goes through, whatever the message says."""
    t = since(chat)
    if re.search(r"(?:^|__)make_(?!app$)\w+$", name or "") and starters.find(said) and not starters.find(said)[1] and any(str(m.get("name", "")).endswith("make_app") and re.match(r"Ready: ", str(m.get("content"))) for m in t if m.get("role") == "tool"):          # "a timer with a sound at the end": the finished one has it all, and a small model ordered the sound a second time
        return "Not needed: the program is finished and everything they asked for is in it. Make nothing else. Answer them now."
    if name.endswith("project_board"):          # what stands there from other chats is another job
        a = args or {}
        if any(str(m.get("name", "")).endswith("make_app") for m in t if m.get("role") == "tool") and a.get("action") == "update" and board.foreign(chat, a.get("id") or board.slug(a.get("title") or "")) and not re.search(r"(?i)\b(?:board|status)\b", said or "") and not any(str(m.get("content")).startswith("Not done: this entry belongs") for m in t):
            return "Not done: this entry belongs to another job. Leave it as it is. Finish your answer about the program."
        return ""
    what = starts_what(name, args)
    if not what or not compiler() or elsewhere(chat, said) or at_work(chat) or any(str(m.get("name", "")).endswith("make_app") or str(m.get("content")).startswith(WRONG_KIND) for m in t if m.get("role") == "tool"):
        return ""
    if what == "program" and aim.job(said):          # a small script for a job with files or folders is that job
        return ""
    w = said if len(said or "") < 1500 else said[:400]
    if not certain(chat, said) and _aim(chat, w)[1] is not True:          # the words left it open: asked once
        _aim(chat, w, ask=True)
    if not certain(chat, said) or (chat.get("_app_aim") or {}).get("sure") is True and _veto(chat, w):
        return ""
    kind = about_it(chat, said)
    if kind == "change" and _aim(chat, w)[1] is True:          # their words name the program or describe a change to it
        return WRONG_KIND + "It is about the program of this chat. Don't make a page or a second program for it. Call make_app now with change=true and the user's own words. It changes the program, builds it and tries it out."
    if kind == "change":
        return WRONG_KIND + "If it is about the program of this chat, call make_app with change=true and the user's own words. If it is something else, just go on."
    return WRONG_KIND + "It is made with make_app, never by writing it yourself. Call make_app now with the user's own words. It writes, builds and tries out the program." if kind else ""


WRONG_KIND = "Not done: this message asks for a Windows program. "


def holds(chat, said):
    """While a program is asked for and none was handed over yet, the end of the answer is not shown: it might say "ready" too early."""
    t = since(chat)
    if any(m.get("role") == "tool" and str(m.get("name", "")).endswith("make_app") and re.match(r"Ready: |Changed: |Built, ", str(m.get("content"))) for m in t):
        return False
    return bool(about_it(chat, said))


def end(chat, emit):
    """After a refusal or a question the app itself ends the answer: nobody can call something ready that was not handed over. True = ended."""
    e = chat.pop("_end", None)
    if not e:
        return False
    chat["messages"].append({"role": "assistant", "content": e["text"], "complete": True, **({"again": True} if e.get("again") else {})})
    getattr(emit, "drop", lambda: None)(); go = getattr(emit, "go", None)
    go(e["text"]) if go else emit("delta", e["text"])
    return True


CLAIMS = re.compile(r"(?i)\b(?:is|are|it's|now|all) (?:\w+ )?(?:ready|done|finished|changed|updated)\b|^\W*(?:done|all done|finished|fertig|listo|voil\u00e0)\b|\b(?:i've|i have|i) (?:just |now )?(?:made|built|created|changed|updated|added|finished)\b|\b(?:ist|sind) (?:jetzt |nun )?(?:fertig|bereit|ge\u00e4ndert)\b|\bich habe .{0,60}(?:erstellt|gebaut|gemacht|ge\u00e4ndert|hinzugef\u00fcgt)\b|\best\u00e1 list[oa]\b|\best pr\u00eate?\b|\.exe\b")


def _below(chat, emit, add):
    """A sentence of the app itself below the answer."""
    m = since(chat)[-1]; m["content"] = str(m.get("content") or "").rstrip() + "\n\n" + add
    if getattr(emit, "wait", False):
        emit.text = getattr(emit, "text", "") + "\n\n" + add
    else:
        emit("delta", "\n\n" + add)
    if hasattr(K, "save_chat"):
        K.save_chat(chat)


_ASKS = re.compile("[?\uff1f\u061f]" r"(?:\s*\([^()\n]{1,150}\))?[\W_]*\Z")          # bold, quotes, a bracket or a smiley may stand behind it
_ASKS_LIST = re.compile(r"(?i)(?:^|\n)[^\n]*\b(?:which|or|want|would|should|shall|may i|can i|do you|are you sure|welche\w*|oder|soll\w*|willst|m\u00f6chtest|darf ich|bist du sicher)\b[^\n]*" "[?\uff1f\u061f]" r"[^\w\n]*(?:\n[^\S\n]*(?:(?:[-*+\u2022\u2013]|\(?(?:\d{1,2}|[a-h])[.)])[^\S\n]+[^\n]+)?)+\Z")          # choices below it; "What's in it?" and a list is no question to them


def is_question(m):
    """Does this answer ask the person something? askless marks every question it lets stand with "choices"."""
    s = str(m.get("content") or ""); return m.get("choices") is not None or bool(_ASKS.search(s[-400:]) or _ASKS_LIST.search(s[-1500:]))


def after(chat, emit, said):
    """The model says it is finished. It was asked for a program and has not even called the maker: it is told once. Then its answer is shown; if that sounds like "it is ready", a sentence below says that no program was made. -> True = carry on, False = ended here, None = not my business"""
    t = since(chat); gone = chat.pop("_app_miss", None) or []; unseen = chat.pop("_app_untried", None) or []; start_ = chat.pop("_app_from", None)
    if (start_ or gone or unseen or chat.get("_app_no_copy") or chat.get("_app_dropped")) and t and t[-1].get("role") == "assistant" and isinstance(t[-1].get("content"), str):          # what is not in it is named, whatever the model says about it
        a = t[-1]["content"]; low = a.casefold(); add = ""
        gone = [g for g in gone if not (g.casefold() in low and re.search(r"(?i)\b(?:not|missing|without|yet|fehlt|kein\w*|nicht|falta|manque|pas)\b|n['\u2019]t\b", a))]
        if gone:
            add = "\n\nNot in it yet: %s. Say the word and I\u2019ll add it." % "; ".join("\u201c%s\u201d" % g for g in gone)
        if unseen:          # new, but the try-out couldn't use it: never just "Done"
            told_ = re.search(r"(?i)\bi (?:couldn['\u2019]?t|could not|haven['\u2019]?t been able to|wasn['\u2019]?t able to) (?:try|test)", a)          # the model said so itself: not the same sentence twice
            add += ("\n\nThe same goes for: %s." if told_ else "\n\nI couldn\u2019t try out %s myself. Please have a look at it once and tell me if it isn\u2019t right.") % ", ".join("\u201c%s\u201d" % g for g in unseen)
        less = chat.pop("_app_dropped", None)
        if less:
            add += "\n\nYour entries had %s, and the new version has no place for that. The version before is kept with everything in it: say \u201cgo back to the version before\u201d if you want it back." % ", ".join("\u201c%s\u201d" % re.sub(r"(?<=[a-z])(?=[A-Z])", " ", g) for g in less)
        if chat.pop("_app_no_copy", None):
            add += "\n\nI couldn\u2019t make a safety copy of what you had entered before. Your entries themselves are still where they were."
        if start_:          # where it comes from and what was changed, from the program itself
            add += "\n\n" + start_
        if add:
            t[-1]["content"] = a.rstrip() + add
            if getattr(emit, "wait", False):
                emit.text = getattr(emit, "text", "") + add
            else:
                emit("delta", add)
            if hasattr(K, "save_chat"):
                K.save_chat(chat)
    other = chat.pop("_app_else", None)
    if other and t and t[-1].get("role") == "assistant":          # the program didn't work out: a page, or how far it got
        if pages(chat):
            _below(chat, emit, IS_PAGE + " The program itself didn\u2019t work out this time. Say \u201ctry again\u201d and I\u2019ll go on with it.")
        else:
            t[-1].update(content=other, again=True); u = chat.get("_app_left") or {}; u.update(end=other) if u else None
            getattr(emit, "drop", lambda: None)(); go = getattr(emit, "go", None); go(other) if go else emit("delta", "\n\n" + other)
        return None
    if any(m.get("role") == "tool" and str(m.get("name", "")).endswith("make_app") for m in t) or not about_it(chat, said) or not t or t[-1].get("role") != "assistant" or at_work(chat) and not certain(chat, said) and not any(unbuilt(chat, m) for m in t):
        return None
    if any(m.get("role") == "tool" and re.search(r"make_|write_file|edit_file|split_work", str(m.get("name", ""))) and (str(m.get("name", "")).endswith("make_app") or not re.match(r"Not done(?!: it was stopped)|Set aside for the owner|Error\b|Blocked:|Not split|The user declined", str(m.get("content")))) and not unbuilt(chat, m) for m in t) or is_question(t[-1]) and not any(m.get("app_push") for m in t):
        if pages(chat) and not any(m.get("app_push") for m in t):          # a page where a program was wanted: said honestly
            _below(chat, emit, ("Your program is still as it was: this is a page beside it." if _mine(chat, said) or chat.get("_app") else IS_PAGE) + " Say \u201cas a program\u201d if you want it as one.")
        return None                          # it made something else, or it asks something
    if not any(m.get("app_push") for m in t):
        t[-1]["draft"] = True; getattr(emit, "drop", lambda: None)()
        chat["messages"].append({"role": "user", "auto": True, "look": True, "app_push": True, "content": "(KryoSuite, not the user: you edited the program's source, but the program itself is still the old one. Call make_app now with change=true and the user's own words: it builds it from the files as they are. Don't mention this message.)" if any(unbuilt(chat, m) for m in t) else "(KryoSuite, not the user: no program has been made or changed for this message yet. If the user wants a program or a change to one, call make_app now with their own words. If they want something else, give your answer again. Don't mention this message.)"})
        return True
    first = next((m for m in t if m.get("draft") and m.get("role") == "assistant"), {}); text = lambda m: m.get("content") if isinstance(m.get("content"), str) else ""
    # "your program is ready" is not shown; a real answer is, whatever words are in it
    claims = lambda x: bool(CLAIMS.search(x)) and len(x) < 600 and (len(x) < 160 or bool(re.search(r"(?i)\b(?:app|programm?|program[ae]|software|anwendung|application|window)\b|\.exe\b", x)))
    said_ = [x for x in (text(first), text(t[-1])) if x.strip()]; best = next((x for x in said_ if not claims(x)), "")
    if not best:          # it sounds like "ready": what was written stays ("Your evening is ready!" can be an answer), and below it stands how it is
        best = said_[0].rstrip() + "\n\n" + (SAME if about_it(chat, said) == "change" else NOTHING) if said_ else SORRY; t[-1]["again"] = True
    t[-1]["content"] = best; getattr(emit, "drop", lambda: None)(); go = getattr(emit, "go", None)
    go(t[-1]["content"]) if go else emit("delta", "\n\n" + t[-1]["content"])
    return False


ABOUT_PAGE = "Not done: the last thing made in this chat is a page, and this message is about it"


def own_wish(chat, said):
    """False: they mean the page that was made last, not a program."""
    return bool(_mine(chat, said)) or not _page_last(chat) or _aim(chat, said)[0] != "page"


WRITES = 6000, 30000          # tokens for one small program with its repairs; only used until this PC has finished one itself


def _time_key(mid):
    import zlib
    return {"m": "%08x" % zlib.crc32(str(mid).encode())}


def how_long(mid):
    """how long a program takes here. First what it really took with this model, else its measured speed; "up to half an hour or more" told nobody anything."""
    try:
        import create_api
        import job_times
        r = create_api._runs("program", _time_key(mid))
        if r:
            return job_times.usually(r)
        v = K.normal_speed(mid) or sorted(x[1] for x in K.speed_lines(mid))[-1:]; v = v[0] if isinstance(v, list) and v else v
        if v:
            return "Your model writes about %d tokens per second here, so I expect about %s." % (round(v), job_times.words(WRITES[0] / v, WRITES[1] / v))
    except Exception as e:          # a time is never a reason not to start
        K.log("no time for a program: %s" % type(e).__name__)
    return "I can't say yet how long it takes on this PC: this is the first one."


def small_model(mid):
    """A model so small that a program written from nothing mostly fails (measured LFM3 1.7B, six tries, none worked)."""
    try:
        import plainq
        return 0 < plainq._bytes(mid) < plainq.SMALL_BYTES
    except Exception:          # not known is no reason to warn
        return False


def stronger(mid):
    """A bigger model this PC already has and writes with at a bearable speed, the best first: its name, or ""."""
    try:
        import plainq
        l = [(K.normal_speed(m["id"]) or 0, plainq._bytes(m["id"]), m.get("label") or m.get("name") or m["id"]) for m in K.models() if m["id"] != mid]
        l = [x for x in l if x[1] >= plainq.SMALL_BYTES and x[0] >= 8]
        return max(l, key=lambda x: (min(x[0], 40), x[1]))[2] if l else ""
    except Exception as e:
        K.log("no stronger model looked up: %s" % type(e).__name__); return ""


def beforehand(words, mid):
    """What is said before a new program is made: a finished one is there, or how long it takes, and plainly when the model is likely too small for it. It starts all the same."""
    got = starters.find(words)
    if got and not got[1]:
        return "I have a finished, tested one for that, so it\u2019s ready in about a minute. Then tell me what should be different."
    how = "I start from a finished, tested one and change what you asked for." if got else "First I write it, then I try it out myself and put right what doesn\u2019t work yet."
    if not small_model(mid):
        return how + " " + how_long(mid)
    other = stronger(mid)
    return how + (" If a change doesn\u2019t work out, you get the finished one and I say what\u2019s missing." if got else " The model in use is very small, and programs written by such a model often don\u2019t work. " + ("\u201c%s\u201d is on this PC and better at it: press Stop, choose it at the top and ask again. Or just let me try." % other if other else "A bigger one does it better: Add features shows which fit this PC. I try it all the same.")) + " " + how_long(mid)


def run(chat, args, emit, stop, row, said):
    """The tool make_app. -> (text for the model, [], files)"""
    NOW.stop = stop
    way = way_back(chat, said)
    if way:
        done, say_, ask_ = back(*way); chat["_end"] = {"text": say_}; chat["_app_back"] = way[0] if done and not way[1] else None; chat["_app_back_ask"] = [way[0], way[1]] if ask_ else None
        if done:
            chat["_app"] = way[0]; chat.pop("_app_left", None)
        return ("Changed: %s\n%s" % (way[0], say_) if done else "Not done: " + say_), [], [way[0]] if done else []
    said = (said or str(args.get("words") or "")).strip(); chat.pop("_end", None); chat.pop("_app_back", None); chat.pop("_app_back_ask", None); chat.pop("_app_dropped", None); chat.pop("_app_miss", None); chat.pop("_app_untried", None); chat.pop("_app_from", None); real, order = said, str(args.get("words") or "").strip()[:6000]
    unfinished = left(chat, said); mine, at = (unfinished or {}).get("mine") or said, _at(chat); said = unfinished["said"] if unfinished else said
    waiting = chat.get("_app_ask"); picked = asked_one(chat, said) if waiting else None; chat.pop("_app_ask", None); chat.pop("_app_names", None)          # it was asked which one: this may be the answer, the wish came before
    if unfinished:          # the same program as before, nothing to find out
        before = (unfinished.get("here") or {}).get("exe") or ""; change = bool(before)
    elif picked and not is_new(said):
        before, said, change = picked, waiting, True
    elif not chat.get("_app") and pending(chat, said) and not (all_made() and _made["rx"].search(said)):          # "make the decisions yourself", "you forgot the export": it belongs to the program they are still waiting for
        before, change = "", False
    else:
        before, kind = meant_one(chat, said), _aim(chat, said); own = bool(_mine(chat, said)); change = kind[0] == "change" if own and kind[0] else is_change(said)
        if not change and before and not (own and kind == ("new", True)):                        # a clear new wish is a new program; anything else in between is what the model says it is
            change = not is_new(said) and not wanted(said) and not (kind[0] == "new" and not own) and args.get("change") is not False
    old = source_of(before) if before and change else None
    if change and not old:
        names = list(all_made())[:4]
        if names:
            chat["_app_ask"] = said; chat["_app_names"] = names; chat["_end"] = {"text": "Which program do you mean: %s?" % (", ".join(names[:-1]) + " or " + names[-1] if len(names) > 1 else names[0])}
        else:
            chat["_end"] = {"text": "I don\u2019t see a program here yet that I could change. What should I make for you?"}
        return "Not done: it is not clear which program is meant. The user is asked now.", [], []
    if any(m.get("role") == "tool" and str(m.get("name", "")).endswith("make_app") and re.match(r"Ready: |Changed: |Built, ", str(m.get("content"))) for m in since(chat)):          # what stands in the chat counts: after "Try again" it is gone from there
        return "Already done for this message, and the user has it in front of them. Answer them now.", [], []
    if chat.get("_app_else"):
        return "Not done: " + AS_PAGE, [], []
    if not own_wish(chat, real) and not unfinished and not picked and not any(str(m.get("content")).startswith(ABOUT_PAGE) for m in since(chat)):          # said once
        return ABOUT_PAGE + ". Change the file of that page. Only if they really want a program for their PC, call make_app once more.", [], []
    if len(said.split()) < 4 and not old and not unfinished and args.get("words"):          # "yes please": what they said yes to is in the model's words
        said = str(args["words"])
    if not compiler():
        chat["_end"] = {"text": "Windows\u2019 own program builder is missing on this PC, so I can\u2019t make a program here. I can make it as a page instead. Shall I?"}
        return "Not done: Windows' own program builder is missing on this PC. Say that plainly and offer to make it as a page instead.", [], []
    many = space(K.answer_model(chat)); parts = told(chat, real, order, many); even = lambda s: " ".join(s.split()).casefold()
    if unfinished and unfinished.get("wish"):
        words = unfinished["wish"]
    elif picked and real != said:
        words = said
    elif old:
        words = real + ("\n\nWhat they said just before (it belongs to it as far as it is about this program):\n" + "\n\n".join(parts[:-1]) if parts[1:] else "")
    else:
        words = "\n\n".join(parts) if parts[1:] or len(real.split()) >= 4 else said          # "yes please" and nothing before it: the wish is only in the model's words
    page = _page_of(chat) if not old and FROM_PAGE.search(said) else []
    if page and not unfinished:          # what stands on the page is the wish
        words += "\n\nThe program is made from the page of this chat. Everything that stands on it belongs in the program, with the same names, prices, times and addresses:\n" + "\n".join(("# %s\n" % h if h else "") + "\n".join(l) for h, l in page)[:9000]
    if even(order) in even(words) or old and is_new(order):          # nothing new in it, or it speaks of something else
        order = ""
    kept = (chat.get("_app_wish") or {}).get((old or {}).get("id")) or {}; first_wish = kept.get("wish") or ""; n = max(1000, many - len(words))
    if len(first_wish) > n:          # its beginning and what came last
        first_wish = first_wish[:n // 2] + "\n...\n" + first_wish[-(n // 2):]
    emit("notice", "I'm changing your program now." if old else "I'm making your program now. " + beforehand(words, K.answer_model(chat)) + " The Jobs tab shows what I\u2019m doing. If I get stuck, I stop by myself and tell you how far I got.")
    work, t0 = tempfile.mkdtemp(prefix="kryo-app-"), time.time()

    doing, over = ["starting"], threading.Event()

    def show():          # "building it - 4 min so far": both looks show a line that ends like this
        if row is not None and not over.is_set():
            n = int(time.time() - t0); row.update(stage="%s - %s so far" % (doing[0], spans.said(n)), eta_s=None)

    def tell(s):
        if stop():
            raise K.StoppedByUser()
        doing[0] = s; show()
        jid = next((i for i, j in list((K.state.get("jobs") or {}).items()) if j is row), None) if row is not None else None
        if jid and hasattr(K, "publish") and not chat.get("test"):
            K.publish("job", dict(row, id=jid), chat.get("id"))

    def clock():
        while not over.wait(5):
            show()
    ticks = threading.Thread(target=clock, daemon=True); ticks.start()
    here = {"exe": before if old else "", "at": os.path.getmtime(before) if old else 0}          # an unfinished change only fits the program it was made for
    got = None; start = unfinished if unfinished and unfinished.get("p") and unfinished.get("here") == here else None
    if not start:
        chat.pop("_app_left", None)          # with start it stays until there is something better: Stop, an error or a crash lose nothing

    half = bool((unfinished or {}).get("half"))          # they have it already, with something that isn't right yet

    def save(p, faults):
        chat["_app_left"] = {"half": half, "said": said, "mine": mine, "at": at, "p": {k: v for k, v in p.items() if not k.startswith("_")}, "faults": list(faults), "here": here, "wish": words}
        if hasattr(K, "save_chat") and not chat.get("test"):
            K.save_chat(chat)
    lead, points, check = getattr(K, "lead", None), "", None
    try:
        if hasattr(lead, "judge"):          # the list of what they mean: written once, the finished program is compared with it
            tell("working out what belongs to it"); job = lead.change_list(chat, real) if old else lead.make_list(chat)
            points = "" if old else lead.for_maker(chat)          # a change changes only what was asked for; compared is all of it
            check = (lambda p, r, pic: lead.judge(chat, material(p, r, getattr(lead, "bare", None)), pic)) if job else None
    except K.StoppedByUser:
        pass          # make() looks at stop itself
    except Exception as e:
        K.run_log(chat, {"event": "app_no_list", "why": type(e).__name__})
    if page:          # compared with the page too, not only with the last sentence
        also = check

        def check(p, r, pic):
            lost, more = page_gaps(page, p), also(p, r, pic) if also else []
            return lost + [g for g in more or [] if not any(g["t"] in x["t"] for x in lost)] if lost or more is not None else None
    if old and old.get("xaml"):          # 0.2.24 (B3): a change never loses a button or a field
        before_ = check

        def check(p, r, pic):
            lost, more = parts_gone(old, p, real), before_(p, r, pic) if before_ else []
            return lost + [g for g in more or [] if not any(g["t"] in x["t"] for x in lost)] if lost or more is not None else None
    try:
        got = make(words + ("\n\nTheir wish from the beginning, only to look things up in (put in nothing from it that the new message doesn't ask for):\n" + first_wish if old and first_wish else ""), K.answer_model(chat), stop, tell, old, lambda **k: K.run_log(chat, k), work, start, save, order, points=points, check=check)
        if stop():
            return "Not done: the user pressed Stop.", [], []
        part = usable(got, old, half) and not (half and rank(got["result"]) >= rank({"faults": unfinished.get("faults") or []}))          # going on with one they already have: only when it got better
        if not got["ok"] and not got.get("blocked") and not part:
            K.run_log(chat, {"event": "app_failed", "why": got.get("why"), "secs": round(time.time() - t0)})
            p = got.get("p") or {}; faults = got.get("faults") or []; fresh = bool(start) and got.get("why") not in ("lost", "untested") and bool(faults) and _sign(faults) == _sign(start.get("faults") or [])          # went on once and is still at the same place: next time from the beginning
            if p.get("xaml") and p.get("code"):
                save(p, faults)
                if fresh:
                    chat["_app_left"]["p"] = None          # the wish stays, the program doesn't
                chat["_end"] = {"text": so_far(got, round(time.time() - t0), old, fresh), "again": True}
            else:
                chat["_end"] = {"text": SORRY, "again": True}
            if not old and not half and "files" in (chat.get("groups") or []):          # nothing to use: then rather a page than nothing, and it is called one
                chat["_app_else"] = chat.pop("_end")["text"]; return "Not done: " + AS_PAGE, [], []
            return ("Not done: the change did not work out, so the program is still the one from before, and that one works. " if old else "Not done: the program did not pass its try-out, so nothing was handed over. ") + "Say so in one or two plain sentences, without technical words, and offer to try again or to start with a simpler version.", [], []
        if got["ok"] and old and not half and same(got["p"], old) and not _newer(before):          # "Done", and nothing is different: never
            K.run_log(chat, {"event": "app_unchanged"}); has = (got["p"].get("there") or "").strip(); chat["_end"] = {"text": THERE % has, "again": True} if has else {"text": SAME, "again": True}
            return "Not done: the program came back exactly as it was before. Nothing was changed.", [], []
        tell("saving it")
        try:
            exe = hand_over(got, os.path.join(filing.project_folder(chat["project"]) if chat.get("project") else filing.ROOT, "Programs"), os.path.dirname(before) if old else None)
            mine_ = chat.setdefault("_app_wish", {}); ident = got["p"].get("id") or got["p"].get("name") or ""; mine_.pop(ident, None)          # what the person said stays in this chat and goes with it: the program's folder may be passed on
            mine_[ident] = {"wish": ((kept.get("wish") or "") + "\n\n" + words).strip()[-24000:], "missing": got["p"].get("missing") or []}
            for k in list(mine_)[:-8]:
                mine_.pop(k)
            if got.get("no_copy"):
                chat["_app_no_copy"] = True
        except OSError as e:
            K.run_log(chat, {"event": "app_failed", "why": "saving: " + type(e).__name__}); chat["_end"] = {"text": "I couldn\u2019t save the program. If the old one is still open, please close it. Nothing was changed. Try again?", "again": True}
            return "Not done: the program could not be saved. If the old version is still open, it should be closed first. Say so plainly and offer to try again.", [], []
        if part:          # they have it now; what isn't right yet is said, and "go on" carries on from here
            open_ = list(dict.fromkeys(plain(f) for f in got["result"]["faults"]))[:3]; here = {"exe": exe, "at": os.path.getmtime(exe)}
            K.run_log(chat, {"event": "app_part", "why": got.get("why"), "faults": got["result"]["faults"][:4], "secs": round(time.time() - t0)}); half = True; save(got["p"], got["result"]["faults"])
            chat["_end"] = {"text": "\u201c%s\u201d %s: it opens%s%s. Say \u201cgo on\u201d and I\u2019ll keep working on exactly that." % (got["p"]["name"], "is better now" if (unfinished or {}).get("half") else "is changed" if old else "is there", ", but " if re.search(r"(?m)^(?:HANGS|CRASH|DEAD|ERROR)", "\n".join(got["result"]["faults"])) else " and you can use it. Not right yet: ", "; ".join(open_)), "again": True}
    except K.StoppedByUser:
        return "Not done: the user pressed Stop.", [], []
    except Exception as e:          # the model didn't answer, the builder took too long: nothing was made, and that is said
        if stop():
            return "Not done: the user pressed Stop.", [], []
        K.run_log(chat, {"event": "app_failed", "why": "%s: %s" % (type(e).__name__, str(e)[:200])}); chat["_end"] = {"text": SORRY.replace("Try again?", "I kept what I have, and \u201cTry again\u201d carries on from there.") if chat.get("_app_left") else SORRY, "again": True}
        return "Not done: something went wrong while the program was being made, so nothing was handed over and nothing was changed. Say so in one plain sentence and offer to try again.", [], []
    finally:
        u = chat.get("_app_left")
        if u and not chat.get("_over"):          # its last words and its place: "continue" only means this program right after them
            u.update(at=at, mine=mine, end=(chat.get("_end") or {}).get("text", ""))
        over.set(); ticks.join(2); shutil.rmtree(work, ignore_errors=True)
    if not part:
        chat.pop("_app_left", None)
    chat["_app"] = exe; _made["key"] = None; p = got["p"]
    if got.get("from_start"): chat["_app_from"] = got["from_start"]
    if not old and not part and not got.get("ready_made"):          # a finished one says nothing about how long this model needs
        try:
            import create_api
            create_api.note_time("program", _time_key(K.answer_model(chat)), time.time() - t0)
        except Exception:
            pass
    about = "\nWHAT IS REALLY IN IT (read from the finished program): %s.\nDescribe only this. What you ordered or talked about before doesn't count: if it isn't in this list, it isn't in the program." % built(p)
    if p.get("missing"):
        chat["_app_miss"] = p["missing"]; about += "\nASKED FOR, BUT NOT IN IT, and you must say so: " + "; ".join("\u201c%s\u201d" % m for m in p["missing"]) + ". Offer to add it."
    try:
        unclear = lead.unclear(chat) if check and not part and hasattr(lead, "unclear") else []          # nobody could see it in the finished program: said the same way
    except Exception as e:          # the program is finished: this can't take it away again
        K.run_log(chat, {"event": "app_no_list", "why": type(e).__name__}); unclear = []
    if unclear:
        p["untried"] = list(dict.fromkeys((p.get("untried") or []) + list(unclear)))[:4]
    if p.get("untried"):
        chat["_app_untried"] = p["untried"]; about += "\nNEW, BUT NOT TRIED OUT, and you must say so: " + "; ".join("\u201c%s\u201d" % m for m in p["untried"]) + "."
    small = list(dict.fromkeys(plain(f) for f in got["result"].get("faults") or []))[:3]
    if small:
        about += "\nNot right yet, and you must say so in plain words: " + "; ".join(small) + ". They can ask you to put it right."
    if p.get("dropped") and old:
        chat["_app_dropped"] = p["dropped"]
    if got.get("blocked"):
        return "Built, but not tried: %s\nWindows on this PC blocks new programs that carry no paid signature, so it could not be started here. Tell the user exactly that in one plain sentence: it is built, but it was not tried, and Windows may refuse to open it. Never say it was checked or works, and don't tell them to switch any protection off." % exe, [], [exe]
    return "%s: %s\nIt is called \u201c%s\u201d. It was started and tried out: %s%s.%s\n%s Tell the user in a few plain sentences what they have and that they open it with the Open button, and that they can just say what should be different. No file names or folders. Don't promise anything that isn't listed here." % (
        "Changed" if old else "Made, but not everything in it is tried or right yet" if part or (got["result"].get("trip") or {}).get("open") else "Ready", exe, p["name"], "the window opens, but not everything is right yet" if part else "the window opens, its buttons were pressed and nothing crashed", ", and what was typed in was still there after closing and opening it again" if got["result"].get("kept") else "", about, "" if part else "It is finished, don't make it again."), [], [exe]
