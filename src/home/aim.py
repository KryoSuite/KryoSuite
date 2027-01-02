# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""what is a message after: a new program, a change to the one of this chat, a page, or something else?
A program is the default for everything a person uses, types into or keeps things in. A page only when it is a page they want: for the internet, to send around, for the phone, or a sheet of paper.
In a chat with a program every message that could be about it changes that program. The words decide first; only what they leave open is asked of the model, once, and without an answer the program counts.

look(said, app, name) -> (kind, sure)   kind: "new", "change", "page" or "" (something else)
sure: True, False = the words leave it open, None = hardly anything speaks for it (only asked when a page is begun)"""
import re

_i = lambda s: re.compile(r"(?i)" + s)
PROG = r"(?:apps?|(?<!job )(?<!loan )(?<!visa )applications?(?! (?:for an? \w+$|letter|form))|programs?|programme?|progr?amm?s?|softwares?|anwendung(?:en)?|[a-z\u00e4\u00f6\u00fc]{4,}programm|progr\u00e4mmchen|exe)"
# what a person uses again and again; also as the end of a word (Haushaltsbuch, Einheitenrechner)
THING = r"(?:[\w-]*(?:tracker|calculator|calc|timer|stop ?watch|counter|converter|organi[sz]er|reminder|planner|renamer|sorter|finder|logger|log ?book|cash ?book|ledger|note ?pad|address ?book|phone ?book|inventory|register|database|to-?do(?: ?list)?|check ?list|generator|trainer|quiz ?maker|alarm clock|rechner|z\u00e4hler|umrechner|planer|merker|erinnerung|stoppuhr|wecker|k\u00fcchenuhr|haushaltsbuch|kassenbuch|fahrtenbuch|notizbuch|adressbuch|verwaltung|vokabeltrainer|trainer|checkliste))"
WANT = r"(?:\b(?:make|build|create|write|code|develop|program|design|give|do|need|want|like|love|mak|mache?|baue?|bastle?|erstell\w*|programmier\w*|schreibe?|brauche?|br\u00e4uchte|m\u00f6chte|will|h\u00e4tte|h\u00e4tt|w\u00fcnsche?)\b|\b(?:can|could|cud|would|will) (?:you|u|ya)\b|\b(?:kannst|k\u00f6nntest|kansst|magst) (?:du|mir)\b|\b(?:please|pls|plz|bitte|for me|f\u00fcr mich)\b|\bwould be (?:great|nice|good|cool|lovely)\b|\bw\u00e4re (?:toll|sch\u00f6n|super|gut|nett)\b)"
# ---- a page is what they want
PAGE = _i(r"\b(?:web ?-?(?:page|site|app|seite)s?|website|homepage|home ?page|landing ?page|internetseite|internetauftritt|html5?|blog)\b|\b(?:as|als|like|into|to) (?:an? |eine? )?(?:page|seite)\b|\b(?:an?|one|eine|the) (?:\w+ ){0,2}(?:page|seite)\b(?! ?(?:number|zahl|of|break|of my))|\b(?:put|post|publish|have) (?:it|this|that|them) online\b|\b(?:put|get|post|show|want|bring)\b[^.!?\n]{0,60}\bonline\b|\bonline (?:stellen|page|seite)\b|\bins? (?:internet|netz)\b|\bon the (?:internet|web)\b")
PHONE = _i(r"\b(?:on|for|with|in|from|auf|f\u00fcr|am|vom|mit) (?:my |our |the |his |her |their |mein\w* |dem |das |unser\w* )?(?:cell ?|smart ?|mobile ?|i)?(?:phones?|handys?|android|iphone|ipad|tablets?|mobile)\b|\b(?:android|iphone|ios|ipad|mobile|phone|handy)[ -]?(?:app|programm?)\b")
SEND = _i(r"\b(?:send|share|forward|text|e-?mail|give|show|hand)\b (?:it |this |them |that |out )?(?:around |out )?(?:to |with )(?:my |our |the |all |all my |all our |every)?\s?(?:friends?|family|guests?|clients?|customers?|parents|neighbou?rs|everyone|everybody|others|people|group|team|class|relatives|colleagues|co-?workers|grandparents|grandma|mom|mum|dad|boss)\b|\b(?:schick\w*|verschick\w*|teilen|weiterschick\w*|weitergeb\w*)\b|\bthat (?:others|people|my (?:friends|guests|customers|clients|family)) can (?:open|see|look at|read)\b")
PAPER = r"(?:plans?|price ?lists?|preisliste|schedules?|itinerar(?:y|ies)|flyers?|flier|leaflets?|posters?|invitations?|invites?|cards?|menus?|signs?|certificates?|worksheets?|colou?ring (?:page|sheet)s?|sheets?|calendars?|labels?|handouts?|brochures?|newsletters?|programme|booklets?|templates?|forms?|charts?|\w*plan|\w*pl\u00e4ne|einladung(?:en)?|flugblatt|aushang|speisekarte|men\u00fckarte|\w*karten?|urkunden?|schilder|schild|plakat|arbeitsbl\u00e4tter|arbeitsblatt|kalender|vorlage|formular|ausmalbild\w*|zettel)"
PRINT = _i(r"\bprint(?:s|ed|able|ing)?\b|\b(?:hang|stick|put) (?:it |them |that )?(?:up )?(?:on|at) the (?:fridge|wall|door)\b|\b(?:aus)?(?:ge)?drucken\b|\bausdruck\w*\b|\baufh\u00e4ngen\b|\ban den k\u00fchlschrank\b")
PAPER_ = _i(r"\b" + PAPER + r"\b")
# ---- something else is what they want: a text, a picture, advice ... (the thing right behind the wish)
MEDIA = (r"(?:letters?|complaints?|beschwerde|k\u00fcndigung|e-?mails?|mails?|messages?|replies|reply|answers?|poems?|stor(?:y|ies)|tales?|essays?|speech|toast|songs?|lyrics|jokes?|riddles?|texts?|paragraphs?|articles?|posts?|captions?|slogans?|names?|title|ideas?|tips?|advice|suggestions?|recommendations?|opinion|help|hand|summar(?:y|ies)|translations?|explanations?|overview|comparison|table|reports?|reviews?|advert|ad|resume|cv|cover letter|job|developer|"
         r"pictures?|images?|photos? of|drawings?|logos?|icons?|wallpapers?|paintings?|videos?|clips?|movies?|films?|music|melody|beat|sounds?|voice|3d ?models?|models?|figures?|statues?|part|holder|bracket|recipe for|recipes? (?:with|using)|recipe|presentation|slides?|powerpoint|games?|spreadsheet|excel \w+|script|"
         r"briefe?|nachricht|antwort|gedichte?|geschichten?|m\u00e4rchen|aufsatz|reden?|lied(?:er)?|witze?|r\u00e4tsel|artikel|namen|ideen?|tipps?|rat|vorschl\u00e4ge?|zusammenfassung|\u00fcbersetzung|erkl\u00e4rung|tabelle|bericht|bewerbung|lebenslauf|bild(?:er)?|zeichnung|foto von|videos?|musik|3d[ -]?modell|halter|halterung|rezepte? (?:f\u00fcr|mit|zum)|pr\u00e4sentation|\w*spiel|spr\u00fcche?|hilfe|entschuldigung)")
OTHER = _i(r"(?:\b(?:make|build|create|write|draw|paint|design|give|tell|send|need|want|like|suggest|recommend|find|show|get|generate|compose|sing|print|mach\w*|erstell\w*|schreib\w*|mal\w*|zeichne|gib|gebt|erz\u00e4hl\w*|sag|zeig\w*|such\w*|brauche?|m\u00f6chte|will|h\u00e4tte gern\w*)\b)\s+(?:(?:to|me|us|you|mir|uns|bitte|mal|doch|please|up|out|down|have|get|write|make|draw|create|do)\s+)*(?:(?:an?|the|some|my|our|another|two|three|\d+|few|eine?[nrms]?|die|der|das|den|ein paar|mein\w*|noch)\s+)*(?:(?!where\b|that\b|which\b|with\b|for\b|about\b|to\b|wo\b|die\b|mit\b)[\w'\u2019-]+\s+){0,2}?" + MEDIA + r"\b(?![ -]?(?:" + PROG + "|" + THING + r"|" + r"tools?|manager|collection|book|list|sammlung|liste)\b)")
TALK = _i(r"^\W*(?:thanks?|thank you|thx|ty|cool|nice|great|awesome|perfect|wow|lol|haha\w*|ok(?:ay)?|good|super|danke\w*|klasse|toll|prima|perfekt|gut|passt|hi|hey|hello|hallo|moin|good (?:morning|night|evening)|guten \w+|bye|tsch\u00fcss|love it|works|it works|that works|klappt|l\u00e4uft)\b[^?]{0,40}$")
ADVICE = _i(r"^\W*(?:(?:hey|hi|hello|ok|so|and|but|hallo|sag mal|du|und|aber|also)\W+)*(?:how (?:do|can|would|should|does|did|much|many|long|old|far|is|are|to)\b|what(?:'s|\u2019s|s| is| are| does| do| did| was| would| should| kind| time)\b|who\b|whose\b|where(?:'s|\u2019s| is| are| do| does| can)\b|when\b|which\b|is there\b|are there\b|do (?:i|you|we|they)\b|did (?:i|you|we)\b|does (?:the|a|an|my|anyone|this|it)\b|should i\b|have you\b|are you\b|do you know\b|tell me (?:about|how|why|what|if)\b|(?:(?:can|could) you )?explain\b|(?:kannst du (?:mir )?)?erkl\u00e4r\w*\b|wie \w+ (?:ich|man)\b|wie (?:kann|geht|mache?|viel|lange|alt|hei\u00dft|ist|sind|funktioniert|wird|w\u00fcrde)\b|was (?:ist|sind|macht|kostet|hei\u00dft|bedeutet|kann|hilft|soll)\b|wer\b|wo (?:ist|sind|finde|kann|sehe|steht|stehen)\b|wann\b|welche\w*\b|gibt es\b|gibts\b|soll ich\b|kennst du\b|hast du\b|bist du\b|wei\u00dft du\b)")
KNOW = _i(r"\b(?:want|need|like|will|m\u00f6chte) (?:to know|to learn|wissen,?) (?:how to|which|what|if|why|was|wie man|welche\w*|ob|warum)\b|\bich will wissen\b|^\W*(?:open|start|launch|run|close|\u00f6ffne|starte) (?:the|my|die|den|das)\b|\blike that cost\b|\btool ?box|\b(?:recommend|suggest|download|existing|empfiehl\w*|empfehlen|herunterlad\w*|runterlad\w*|install|uninstall|kaufen|buy)\b|\b(?:poem|story|song|letter|email|essay|article|review|slogan|logo|advert|text|gedicht|geschichte|brief|lied|bewerbung) (?:about|for|to|of|\u00fcber|f\u00fcr|an)\b|\b(?:how|wie) (?:to|i|man|ich) \w+ (?:an? |eine? )?" + PROG)
# "a program" can also be a plan or a leaflet
EVENT = _i(r"\b(?:workout|training|fitness|exercise|weight[ -]?loss|muscle|study|diet|wedding|school|concert|conference|festival|funeral|ceremony|evening|party|recital|graduation|reunion|theat(?:er|re)|exchange|degree|hochzeit\w*|\w*(?:abend|feier|fest)|schul\w*|konzert\w*|abnehm\w*)\b")
DRAW = _i(r"^\W*(?:(?:please|pls|can you|could you|bitte|kannst du)\W+)*(?:draw|paint|sing|sketch|zeichne\w*|male?\b|sing\w*)\b|\bthank[ -]?you (?:note|card|letter)|\bdankesch\w+\b")
DO = _i(r"\b(?:make|build|create|write|code|give|need|want|put|add|show|change|remove|delete|round|sort|move|can (?:you|it|u)|could (?:you|it)|mach\w*|bau\w*|brauche?|m\u00f6chte|will|zeig\w*|kannst|kann|f\u00fcg\w*|\u00e4nder\w*|l\u00f6sch\w*)\b")
STRONG = _i(r"^\W*(?:(?:oh|ok(?:ay)?|and|also|now|please|pls|und|auch|jetzt|bitte)\W+)*(?:let me\b|(?:can|could) it\b|(?:put|add|show|round|sort|give (?:each|every|it|the)|f\u00fcg\w*|zeig\w*|sortier\w*)\b(?! me an?\b)|(?:i|we)(?:'d like| (?:also )?want| (?:also )?need) to (?:add|see|choose|pick|change|write|type|enter|print|sort)\b)")
GAME = _i(r"\b(?:snake|tetris|pong|platformer|shooter|racing game|jump and run|minesweeper|sudoku|chess|schach|memory game|video ?games?|\w*spiel)\b|\b(?:make|build|create|want|need|code|mach\w*|bau\w*)\b[^.!?\n]{0,30}\bgames?\b(?! ?(?:night|evening|day|collection|scores?|list))")
# ---- how one talks about something one uses
USE = (r"(?:\bi (?:can )?(?:type|enter|put in|write (?:in|down)|note|tick|check off|add|click|choose|pick|log|save|keep|search|look up|see|mark)\b|\b(?:my|our) (?:\w+ )?(?:kids?|children|son|daughter|wife|husband|family|mom|dad) can\b|\b(?:it|that|which|and) (?:shows?|tells?|says?|reminds?|counts?|keeps?|adds?|works? out|calculates?|sorts?|names?|renames?|finds?|warns?|beeps?|saves?|picks?|makes?|converts?|should|must)\b|\bkeep(?:s|ing)? track\b|\blose track\b|\bwrite (?:it |them |that )?down\b|\blog\b|\btrack\b|\bremind\b|\bsearch\b|\bfind (?:them|it|one)\b|\btick\b|\btype in\b|\bhow (?:much|many|long)\b|\bwho got what\b|\bwhich ones?\b|\bname,|\btotals?\b|"
       r"\b(?:ich|man|wir) (?:\w+ ){0,5}(?:eintrag\w*|eingeb\w*|eintipp\w*|speicher\w*|abhak\w*|such\w*|aufschreib\w*|notier\w*|ausw\u00e4hl\w*|anklick\w*|seh\w*|kann|k\u00f6nnen)\b|\b(?:der|die|das|es) (?:mir |uns |mich |dann |alle\w* )?(?:\w+ ){0,4}(?:zeigt|anzeigt|sagt|erinnert|z\u00e4hlt|rechnet|ausrechnet|speichert|sortiert|merkt|piept|umbenennt|umrechnet|findet)\b|\bden \u00fcberblick\b|\b\u00fcbersicht\b|\beintragen\b|\beingeben\b|\bmerken\b|\babhaken\b|\bwie ?viele?\b|\bausrechnen\b)")
USE_ = _i(USE)
MY_PC = _i(r"\b(?:for|on|to) (?:my |our |the |a |this |mein\w* )?(?:windows ?)?(?:pc|computer|laptop|desktop|notebook)\b|\bf\u00fcr (?:meinen|den|unseren|n|'n) (?:pc|computer|laptop|rechner)\b|\b(?:auf|am) (?:meinem|dem|unserem|m) (?:pc|computer|laptop|rechner)\b|\bwindows (?:app|program\w*|tool)\b|\.exe\b|\bfor windows\b|\bf\u00fcr windows\b")
SOME = _i(r"\b(?:something|smth|sth|somthing|sumthing|anything|a thing|thingy|a way|a little helper|etwas|irgendwas|irgendetwas|was (?:f\u00fcr|zum|womit|wo|das|mit dem)|so was|sowas|n? ?ding)\b")
A_PROG = _i(r"\b(?:an?|one|another|some|little|small|simple|tiny|easy|kleine?s?|einfache?s?|eine?n?|n|'n|nen|ne|so)\s+(?:(?!about\b|for\b|\u00fcber\b)[\w'-]+\s+){0,5}?" + PROG + r"\b(?!\s+(?:developer|company|idea|store|note|review|entwickler|firma))|\bwith (?:an?|the) " + PROG + r"\b|\bmit (?:einem|'?nem) " + PROG + r"\b|^\W*(?:\w+ ){0,2}" + PROG + r"\b,? (?:where|that|which|for|to|with|wo|das|die|der|f\u00fcr|zum|mit|womit)\b")
A_THING = _i(r"\b" + THING + r"\b")
TOOL = _i(r"\b(?:an?|some|little|small|simple|kleines?|einfaches?|ein|n) (?:[\w-]+ ){0,3}?(?:tool|utility|widget|helper|werkzeug|helferlein)\b")
WANT_ = _i(WANT)
# the word is there, but maybe only as what a text is about, as a file of another program, or as a part of another word: "the best budget apps", "a planner in Word", "a trainer handbook"
DOUBT = _i(r"\b(?:in|with|using|as|for|to|als|mit|f\u00fcr) (?:an? |eine? )?(?:microsoft |ms |google )?(?:word|excel|docs?|sheets?|pdf|powerpoint|notion|onenote|text|texts|plain text|libreoffice|outlook)\b|\b(?:word|excel|pdf)[ -]?(?:file|doc\w*|template|datei|vorlage|tabelle)\b|\b(?:lists? of|best|top|cheap(?:est)?|free|good|popular|which|recommend\w*|reviews?|comparison|compare|difference|alternatives?|liste (?:der|von|mit)|beste\w*|kostenlose\w*)\b[^.!?\n]{0,40}\b(?:apps|programs|programme|softwares?|tools|trackers|planners|calculators|" + PROG + r")\b|\b" + THING + r"[ -](?:templates?|handbooks?|books?|manuals?|guides?|sheets?|pages?|cards?|posters?|course|job|vorlage|handbuch|buch)\b|\b(?:e-?mails?|letters?|messages?|sms|texts?|friendly|mail|brief) (?:\w+ )?" + THING + r"\b|\b(?:check ?list|checkliste)s? (?:for|f\u00fcr|to|zum|zur)\b")
_WORK = r"(?:write|put|type|keep|log|track|note|enter|record|count|save|store|organi[sz]e|sort|manage|collect|remember|calculate|figure out|work out|see|know|check|rename|find|practi[sc]e|learn)"
LAMENT = _i(r"\b(?:i|we) (?:always |keep |often |never |constantly |just )?(?:forget\w*|los(?:e|ing) track|can(?:'t|\u2019t|not|t) (?:keep track|remember|find)|keep (?:forgetting|killing|losing|missing))\b|\b(?:i|we) (?:want|need|would like|wanna|have)(?: to| 2)? (?:\w+ )?" + _WORK + r"\b|\b(?:nobody|no one) (?:knows|remembers|can)\b|\bich (?:vergesse|verliere|verlege|muss|m\u00f6chte|will|w\u00fcrde gerne?) (?:\w+ ){0,6}(?:aufschreiben|eintragen|notieren|merken|z\u00e4hlen|verwalten|sortieren|ausrechnen|\u00fcberblick|immer|st\u00e4ndig|wissen|sehen)\b|\bich (?:vergesse|verliere|verlege) (?:immer|st\u00e4ndig|dauernd)\b|\bimmer vergess\w*\b")
# ---- in a chat with a program: what sounds like a change to it
CHANGE = _i(r"^\W*(?:(?:oh|ok(?:ay)?|and|also|now|please|pls|plz|hey|hmm+|yes|cool|nice|great|good|but|und|auch|jetzt|bitte|noch|ach|aber|super|toll|gut|btw|one more thing|noch was)\W+)*(?:"
            r"(?:can|could|cud|would|kan|cant|can't)\s+(?:it|you|u|i|we|the|this|that|there|each|every|they)\b|let (?:me|it|us|them|the)\b|(?:i|we)(?:'d|\u2019d)? (?:also |still |really |just )*(?:want|need|would like|like|wanna|miss|wish)\b|(?:i|we) (?:can(?:'t|\u2019t|not|t)|don(?:'t|\u2019t|t)) (?:see|find|read|click|change|delete|remove|type|enter|open|get)\b|(?:it|that|this|the \w+(?: \w+)?|there|some \w+|every \w+|each \w+|they|all \w+) (?:should|must|needs?|has to|have to|is|are|isn(?:'t|\u2019t|t)|does|doesn(?:'t|\u2019t|t)|didn(?:'t|\u2019t|t)|shows?|goes|went|keeps?|crash\w*|forgets?|forgot|lost|won(?:'t|\u2019t|t)|can(?:'t|\u2019t|not|t)|could|looks?|counts?|only|stops?)\b|"
            r"(?:make|put|give|show|add|remove|delete|take|round|sort|change|rename|replace|fix|repair|hide|move|use|turn|set|keep|save|count|split|group|colou?r|mark|highlight|start|stop|ask|allow|bring|get rid|enlarge|increase|undo|swap|reset|include|combine|print|export|import|translate|get|have|do)\b|why (?:is|isn|does|doesn|can|did|didn|are|do|won|cant)\b|what about\b|how about\b|what if\b|"
            r"(?:bigger|smaller|larger|darker|brighter|more|less|another|with|without|instead|only|same|a|an|one)\b|"
            r"(?:kannst|k\u00f6nntest|kann|k\u00f6nnte|k\u00f6nnen)\s+(?:du|man|ich|es|das|wir|sie|die|der)\b|ich (?:m\u00f6chte|will|brauche|h\u00e4tte|w\u00fcrde|kann|sehe|finde|vermisse)\b|(?:es|das|die|der|den|dem|da|jede\w*|alle\w*|man|dann) .{0,60}?\b(?:soll\w*|muss|m\u00fcsste|k\u00f6nnte|fehlt|geht|ist|sind|wird|zeigt|kann|w\u00e4re|passt|stimmt|klappt)\b|"
            r"(?:mach\w*|zeig\w*|f\u00fcg\w*|gib|\u00e4nder\w*|l\u00f6sch\w*|entfern\w*|sortier\w*|rund\w*|nimm|setz\w*|stell\w*|bau\w*|tu|pack\w*|lass\w*|speicher\w*|schreib\w*|verschieb\w*|tausch\w*|repariere?|gr\u00f6\u00dfer|kleiner|heller|dunkler|mehr|weniger|noch ein\w*|mit|ohne|lieber|statt|warum (?:ist|geht|zeigt|kann|wird|sind)|wie w\u00e4r\w*|was ist mit|geht (?:das|es|auch))\b)")
NEW = _i(r"\b(?:another|a new|a different|a second|a separate|one more|neues?|anderes?|zweites?|weiteres?|extra)\s+(?:(?!field|box|button|column)[\w-]+\s+){0,3}?" + "(?:" + PROG + "|" + THING + r"|tools?)\b|^\W*(?:(?:ok|and|now|next|also|great|thanks|cool|und|jetzt|super)\W+)*(?:something|smth|sth|etwas|was) (?:for|f\u00fcr) my\b|\b(?:now|next|also) (?:i )?(?:need|want|make|build)\b[^.!?\n]{0,30}\b" + PROG + r"\b")


# a job with files or folders of the PC, not a thing to use: then the words alone are never enough
JOB = _i(r"\b(?:folders?|director(?:y|ies)|downloads|my documents|ordner|verzeichnis\w*|dateien)\b|\b(?:in|into|as|to|als) (?:an? |eine? )?(?:\w+ )?(?:file|datei)\b|\bfiles? (?:with|in|from|on)\b|\b[\w-]+\.(?:txt|csv|md|json|docx?|xlsx?|pdf|py|js|html?)\b|\b(?:tests|backup|back ?up)\b|\binstalled on\b|\bmy project\b")
A_PROG_FOR = _i(r"\b(?:an?|one|eine?n?) (?:(?!(?:of|from|with|to|in|on|for|and)\b)[\w-]+ ){0,3}?" + PROG + r"\b(?! (?:folder|file|ordner|datei))")


def job(said):
    return bool(JOB.search(said or "")) and not A_PROG_FOR.search(said or "")


def look(said, app=False, name=""):
    """What the words say. The kind is what counts when the model has no answer, either."""
    s = " ".join((said or "").split())
    if len(s) > 1500:          # something pasted in: the wish stands at its beginning or its end
        s = s[:400] + " . " + s[-400:]
    if len(s) < 3 or TALK.search(s) and not DO.search(s) and not re.search(r"(?i)\b(?:but|aber|n[o']t|n\u2019t|nicht|kein\w*|also|auch|too|zu)\b", s):
        return "", True
    prog, thing, some, use, pc = bool(A_PROG.search(s)), bool(A_THING.search(s)), bool(SOME.search(s)), bool(USE_.search(s)), bool(MY_PC.search(s))
    tool = bool(TOOL.search(s))
    page = _page(s, prog or thing or tool and use)
    if app:
        return _with_app(s, page, prog, thing, some, use, name)
    if page:
        return "page", True
    if re.search(r"(?i)\bmy (?:\w+ )?(?:program|app|software|computer|pc|laptop|browser) (?:crash|does|won|is|keeps|stopped|freez|can)", s):          # one that isn't from here
        return "", True
    if ADVICE.search(s):
        return "", not (pc or some and use)
    clear = not (use or pc or LAMENT.search(s))          # it sounds like something to use as well: then the words alone don't decide it
    if KNOW.search(s):
        return "", clear
    if DRAW.search(s):
        return "", clear
    if re.search(r"(?i)\bprogram(?:me?)?\b", s) and EVENT.search(s) and not (use or pc) or re.search(r"(?i)\b(?:training|workout|fitness|exercise|diet) program(?:me)?\b", s) and not pc:
        return "", False
    if prog and (WANT_.search(s) or use):
        return ("", clear) if OTHER.search(s) and not use else ("new", not DOUBT.search(s))
    if GAME.search(s) or OTHER.search(s):
        return "", clear
    if (thing or tool) and WANT_.search(s) or thing and len(s.split()) < 5 or re.match(r"(?i)\W*[a-z\u00e4\u00f6\u00fc]{4,}programm\b", s) and not EVENT.search(s):
        return "new", bool(use or pc or thing) and not DOUBT.search(s)
    if (some or pc) and use and (WANT_.search(s) or some):
        return "new", True
    if some and pc:
        return "new", True
    if thing and re.match(r"(?i)\W*(?:an? |eine?n? )?(?:[\w-]+ )?" + THING, s) or LAMENT.search(s) or some and WANT_.search(s) or prog:
        return "new", False
    if WANT_.search(s) or use:
        return "new", False if use and WANT_.search(s) else None
    return "", None


def page_asked(said):
    """Do these words ask for a page or a sheet of paper, too? "a program for my books, and a flyer I can print": yes. "it saves the bill as a file I can print": no."""
    s = " ".join((said or "").split())[:3000]
    if PAGE.search(s) or PHONE.search(s) or look(s)[0] == "page":
        return True
    return any(_page(x, bool(A_PROG.search(x) or A_THING.search(x))) and PAPER_.search(x) for x in re.split(r"[.!?;,\n]+|\b(?:and|und)\b", s))


def on_page(said):
    """In a chat whose last made thing is a page: a change to that page ("bluer please"), unless they clearly ask for a program. What could be a new wish is asked about, and without a clear answer it is the page."""
    s = " ".join((said or "").split())[:1500]; kind, sure = look(said); own = bool(A_PROG.search(s) or re.search(r"(?i)\b(?:as|als|into|zu[mr]?) (?:an? |eine?[nmr]? )?" + PROG + r"\b", s) or MY_PC.search(s) and re.search(PROG, s, re.I))
    if kind == "" and sure is True and not own:
        return "", True
    if re.search(r"(?i)^\W*(?:(?:please|also|and|now|bitte|auch|und|jetzt|can you|could you|kannst du)\W+)*(?:add|put|show|f\u00fcg\w*|zeig\w*)\b|\b(?:on|to|in|into) (?:it|the page|the site|my (?:page|site))\b(?! \w+ \w*program)", s) and not re.search(r"(?i)\b(?:into|as|in|zu|als) (?:an? |eine?[nm]? )(?:\w+ ){0,3}" + PROG + r"\b|\badd (?:an?|another) (?:\w+ )?" + PROG + r" (?:for|where|to)\b", s):
        return "page", True          # "add a link to an app", "put a calculator on it"
    if own and not DOUBT.search(s) and not EVENT.search(s):
        return "new", True
    return ("new", False) if own or kind == "new" and sure is not None and not STRONG.search(s) else ("page", True)


def _page(s, prog):
    if PAGE.search(s) or PHONE.search(s):
        return True
    if prog:          # "a program that saves the bill as a file I can print": still a program
        return False
    return bool(SEND.search(s) or PRINT.search(s) and PAPER_.search(s) or re.search(r"(?i)^\W*(?:(?:please|can you|could you|i need|i want|make|write|create|design|mach\w*|erstell\w*|ich brauche|me|us|mir|uns|bitte|an?|eine?n?)\s+)+(?:[\w'-]+\s+){0,4}?" + PAPER + r"\b(?! ?(?:where|wo ich))", s) and not USE_.search(s))


def _with_app(s, page, prog, thing, some, use, name):
    own = bool(name) and re.sub(r"[ _-]+", " ", name).lower() in re.sub(r"[ _-]+", " ", s).lower()
    change = bool(CHANGE.search(s))
    the = own or bool(re.search(r"(?i)\b(?:the|this|that|my|your|das|dem|im|dein\w*|mein\w*) (?:\w+ )?" + PROG + r"\b|\b(?:in|to|on) it\b", s))
    if NEW.search(s) and not own:
        return "page" if page else "new", True
    if PAGE.search(s) and not re.search(r"(?i)\b(?:first|second|last|next|start|front|erste|zweite|letzte|start) ?(?:page|seite)\b", s) or PHONE.search(s) and not the:
        return "page", True
    if prog and not the and re.search(WANT, s, re.I) and re.search(r"(?i)\b(?:an?|eine?n?|n|'n|nen) (?:[\w'-]+ ){0,4}?" + PROG + r"\b", s):
        return "new", True
    if STRONG.search(s):
        return "change", True
    if DRAW.search(s) and not the:
        return "", True
    if re.match(r"(?i)\W*(?:and|also|but|und|auch|aber)\b", s) and ADVICE.search(s):
        return "change", False
    if (KNOW.search(s) or OTHER.search(s) and not re.match(r"(?i)\W*(?:(?:please|pls|and|now|also|can you|could you|bitte|kannst du)\W+)*(?:make|turn|set|show|get|print|give|find|mach\w*|zeig\w*|gib) (?:the|it|this|that|them|all|every\w*|each|der|die|das|den|dem|es|alle\w*)\b", s) or GAME.search(s)) and not the:          # a picture, a letter ... unless it is meant for the program
        asked = re.search(r"(?i)\b(?:" + MEDIA + r")\b", s)
        return ("", True) if not (change and re.search(r"(?i)\b(?:each|every|box|button|field|column|list|entry|entries|person|also|feld|knopf|spalte|liste|jede\w*|auch|dazu)\b", s)) or not asked else ("change", False)
    if ADVICE.search(s) and not re.search(r"(?i)\b(?:it|the) (?:doesn|isn|won|can)", s):
        return "", True
    if some and not change and use:
        return "new", False
    if change or the:
        return "change", the
    return "change", False


NEW_Q = """A person wrote this in a chat that can make things for their Windows PC:
\u201c%s\u201d%s
What are they after? Answer with one word.
PROGRAM = something they will use themselves: type into it, click, keep things in it, count, track, calculate, practise, plan, be reminded, sort or rename files
PAGE = they say they want a web page or website, something to send to other people, something for the phone, or a document, plan or card to print
OTHER = an answer, advice, talk, a text, a picture, a video, music, a game, a 3D object
If you are not sure: PROGRAM"""
CHANGE_Q = """In this chat a program was made for a person. It is called \u201c%s\u201d%s.
Now they write:
\u201c%s\u201d%s
What is that about? Answer with one word.
CHANGE = it could be about this program: what it should do, show, keep, allow or look like, or what is wrong with it
NEW = clearly a different program, for something else
OTHER = clearly nothing to do with the program: talk, a question about the world, a text, a picture
If you are not sure: CHANGE"""


PAGE_Q = """In this chat a web page was made for a person.
Now they write:
\u201c%s\u201d%s
What is that about? Answer with one word.
CHANGE = it could be about this page: how it looks, what it says or does, what is wrong with it
PROGRAM = clearly something else and new that they want to use on their PC
OTHER = clearly nothing to do with the page: talk, a question about the world, a text, a picture
If you are not sure: CHANGE"""


def ask(quick, said, app=False, name="", inside="", before="", page=False):
    """One short question for what the words leave open. -> (kind, was the answer clear?) No clear answer: the program (or the page that is there). That is what is suggested; it never turns anything back."""
    said = said if len(said) < 1600 else said[:800] + " ... " + said[-800:]
    before = "\nThe last lines of the chat before that (only to understand it; what counts is the message above):\n" + before if before else ""
    q, means, rest = (PAGE_Q % (said, before), {"PROGRAM": "new", "CHANGE": "page", "OTHER": ""}, "page") if page else (CHANGE_Q % (name, " (%s)" % inside[:400] if inside else "", said, before), {"CHANGE": "change", "NEW": "new", "OTHER": ""}, "change") if app else (NEW_Q % (said, before), {"PROGRAM": "new", "PAGE": "page", "OTHER": ""}, "new")
    a = quick(q) or ""; m = {w for w in re.findall(r"[A-Z]+", a.upper()) if w in means}          # clear = exactly one of the words that were offered, without a doubt
    if len(m) != 1 or re.search(r"(?i)\b(?:not|unsure|maybe|perhaps|or|unclear)\b", a):
        return rest, False
    return means[m.pop()], True
