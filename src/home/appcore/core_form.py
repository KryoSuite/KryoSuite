# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""From a checked description to what apps.build() takes: the window (xaml), the few lines of code that start the core, and the try-out (CHECK and AGAIN) worked out from the description itself.
make(d) -> {"name", "icon", "color", "xaml", "code", "steps", "again", "describe"}. CoreWindow.cs finds everything by the names given here: names() is the one place where they are made."""
import json
from xml.sax.saxutils import quoteattr as Q
import core_ref as R

DE = {"seconds": "Sekunden", "Rounds": "Runden", "Add": "Hinzuf\u00fcgen", "Cancel": "Abbrechen", "Change": "\u00c4ndern", "Remove": "Entfernen", "Search": "Suchen", "Start": "Start", "Reset": "Zur\u00fccksetzen", "Name": "Name", "Own minutes": "Eigene Minuten", "Set": "\u00dcbernehmen", "min": "Min.", "Choose folder": "Ordner w\u00e4hlen", "New name": "Neuer Name", "First number": "Erste Zahl", "Rename now": "Jetzt umbenennen", "Undo": "R\u00fcckg\u00e4ngig", "Timer": "Timer", "Rename": "Umbenennen"}
big = lambda i: "".join(x[:1].upper() + x[1:] for x in i.split("_"))
BOX = {"date": "Date", "yesno": "Check", "stars": "Choice", "choice": "Choice", "pick": "Choice"}
def names(area, f): return big(area) + big(f["id"]) + BOX.get(f["kind"], "Box")

def box(area, f):
    n, k = names(area, f), f["kind"]; label = f["label"] + (" (%s)" % f["unit"] if f.get("unit") else ""); hint = " k:On.Hint=%s" % Q(f["hint"]) if f.get("hint") else ""
    if k == "yesno": return '<CheckBox x:Name="%s" Content=%s Margin="0,22,14,10" VerticalAlignment="Center"/>' % (n, Q(label))
    c = '<DatePicker x:Name="%s" Width="150"/>' if k == "date" else '<ComboBox x:Name="%s" Width="170"/>' if k in BOX else '<TextBox x:Name="%s" Width="330" Height="76" AcceptsReturn="True" TextWrapping="Wrap" VerticalScrollBarVisibility="Auto"' + hint + "/>" if k == "long" else '<TextBox x:Name="%s" Width="' + ("120" if k in ("number", "amount", "time") else "220") + '"' + hint + "/>"
    return '<StackPanel Margin="0,0,14,10"><TextBlock Text=%s Style="{StaticResource Hint}" Margin="0,0,0,3"/>%s</StackPanel>' % (Q(label), c % n)

def area(p, T):
    k = p["part"]
    if k == "once": return '<WrapPanel DockPanel.Dock="Top">%s</WrapPanel>' % "".join(box("once", f) for f in p["fields"])
    if k == "list":
        a = big(p["id"]); find = p.get("find") or p["filter"]; long = any(f["kind"] == "long" for f in p["fields"])
        return ('<DockPanel><WrapPanel x:Name="{a}Big" DockPanel.Dock="Top"/><TextBlock x:Name="{a}Remind" DockPanel.Dock="Top" FontSize="17" FontWeight="SemiBold" TextWrapping="Wrap" Foreground="{{DynamicResource Bad}}" Margin="0,0,0,12" Visibility="Collapsed"/>{lot}'
                '<Border DockPanel.Dock="Top" Style="{{StaticResource Card}}" Margin="0,0,0,12"><StackPanel><WrapPanel>{boxes}</WrapPanel><StackPanel Orientation="Horizontal"><Button x:Name="{a}AddButton" Content={add} Style="{{StaticResource Primary}}"/><Button x:Name="{a}CancelButton" Content={cancel} Style="{{StaticResource Quiet}}" Margin="8,0,0,0" Visibility="Collapsed"/><TextBlock x:Name="{a}Say" Style="{{StaticResource Hint}}" TextWrapping="Wrap" MaxWidth="480" VerticalAlignment="Center" Margin="14,0,0,0"/></StackPanel></StackPanel></Border>'
                '{find}<StackPanel DockPanel.Dock="Bottom" Margin="0,12,0,0"><WrapPanel>{acts}<Button x:Name="{a}ChangeButton" Content={change} Margin="0,0,8,8"/><Button x:Name="{a}RemoveButton" Content={remove} Style="{{StaticResource Danger}}" Margin="0,0,8,8"/></WrapPanel><ScrollViewer MaxHeight="116" VerticalScrollBarVisibility="Auto"><WrapPanel x:Name="{a}Totals"/></ScrollViewer></StackPanel>'
                '{detail}<Grid><ListView x:Name="{a}List" MinHeight="190" k:On.Empty=""/><TextBlock x:Name="{a}Empty" Style="{{StaticResource Hint}}" TextWrapping="Wrap" HorizontalAlignment="Center" VerticalAlignment="Center" Margin="24" IsHitTestVisible="False"/></Grid></DockPanel>').format(
            lot='<StackPanel DockPanel.Dock="Top" Orientation="Horizontal" Margin="0,0,0,12"><Button x:Name="%sDrawButton" Content=%s Style="{StaticResource Primary}"/><TextBlock x:Name="%sDrawn" FontSize="30" FontWeight="SemiBold" TextTrimming="CharacterEllipsis" VerticalAlignment="Center" Margin="18,0,0,0" Visibility="Collapsed"/></StackPanel>' % (a, Q(p["draw"][0]["label"]), a) if p.get("draw") else "", a=a, boxes="".join(box(p["id"], f) for f in p["fields"]), add=Q(T("Add")), cancel=Q(T("Cancel")), change=Q(T("Change")), remove=Q(T("Remove")), acts="".join('<Button x:Name="%sDo%d" Content=%s%s Margin="0,0,8,8"/>' % (a, i, Q(x["label"]), ' Style="{StaticResource Primary}"' if x.get("new") else "") for i, x in enumerate(p["actions"])),
            find='<WrapPanel DockPanel.Dock="Top" Margin="0,0,0,8">%s%s</WrapPanel>' % ('<TextBox x:Name="%sSearch" Width="260" Margin="0,0,10,0" k:On.Hint=%s/>' % (a, Q(T("Search"))) if p.get("find") else "", "".join('<StackPanel Orientation="Horizontal" Margin="0,0,14,0"><TextBlock Text=%s Style="{StaticResource Hint}" VerticalAlignment="Center" Margin="0,0,6,0"/><ComboBox x:Name="%sOnly%s" Width="150"/></StackPanel>' % (Q(next(f["label"] for f in p["fields"] if f["id"] == x)), a, big(x)) for x in p["filter"])) if find else "",
            detail='<Border DockPanel.Dock="Right" Width="300" Style="{StaticResource Card}" Margin="12,0,0,0"><ScrollViewer VerticalScrollBarVisibility="Auto"><TextBlock x:Name="%sDetail" TextWrapping="Wrap"/></ScrollViewer></Border>' % a if long else "")
    if k == "reckoner": return '<ScrollViewer VerticalScrollBarVisibility="Auto"><StackPanel><Border Style="{StaticResource Card}" Margin="0,0,0,16"><WrapPanel>%s</WrapPanel></Border><TextBlock x:Name="ReckonSay" Style="{StaticResource Hint}" TextWrapping="Wrap" Margin="0,0,0,10"/><WrapPanel>%s</WrapPanel></StackPanel></ScrollViewer>' % ("".join(box("in", f) for f in p["inputs"]), "".join('<StackPanel Margin="0,0,34,14"><TextBlock Text=%s Style="{StaticResource Hint}"/><TextBlock x:Name="Out%s" FontSize="%d" FontWeight="SemiBold" Text="\u2013"/></StackPanel>' % (Q(r["label"]), big(r["id"]), 26) for r in p["results"] if not r.get("hidden")))
    if k == "timer" and p.get("phases"):
        put = lambda n, label: '<StackPanel Margin="0,0,14,10"><TextBlock Text=%s Style="{StaticResource Hint}" Margin="0,0,0,3"/><TextBox x:Name="%s" Width="120"/></StackPanel>' % (Q(label), n)
        return ('<ScrollViewer VerticalScrollBarVisibility="Auto"><StackPanel HorizontalAlignment="Center"><TextBlock x:Name="TimerTitle" FontSize="34" FontWeight="SemiBold" Foreground="{DynamicResource Accent}" HorizontalAlignment="Center" TextWrapping="Wrap"/><TextBlock x:Name="TimerText" FontSize="120" FontWeight="SemiBold" HorizontalAlignment="Center" Text="0:00"/><TextBlock x:Name="TimerSay" FontSize="20" HorizontalAlignment="Center" TextWrapping="Wrap" Margin="0,0,0,16"/>'
            '<StackPanel Orientation="Horizontal" HorizontalAlignment="Center" Margin="0,0,0,24"><Button x:Name="TimerStartButton" Content=%s Style="{StaticResource Primary}" MinWidth="120"/><Button x:Name="TimerResetButton" Content=%s Margin="10,0,0,0"/></StackPanel><WrapPanel HorizontalAlignment="Center">%s</WrapPanel></StackPanel></ScrollViewer>'
            % (Q(T("Start")), Q(T("Reset")), "".join(put("TimerPhase%dBox" % i, "%s (%s)" % (f["label"], T("seconds"))) for i, f in enumerate(p["phases"])) + put("TimerRoundsBox", T("Rounds"))))
    if k == "timer": return ('<ScrollViewer VerticalScrollBarVisibility="Auto"><StackPanel HorizontalAlignment="Center"><TextBlock x:Name="TimerTitle" FontSize="28" HorizontalAlignment="Center" TextWrapping="Wrap"/><TextBlock x:Name="TimerText" FontSize="120" FontWeight="SemiBold" HorizontalAlignment="Center" Text="0:00"/><TextBlock x:Name="TimerSay" FontSize="24" FontWeight="SemiBold" Foreground="{DynamicResource Accent}" HorizontalAlignment="Center" Margin="0,0,0,10"/>'
        '<StackPanel Orientation="Horizontal" HorizontalAlignment="Center" Margin="0,0,0,14">%s</StackPanel><StackPanel Orientation="Horizontal" HorizontalAlignment="Center" Margin="0,0,0,18"><Button x:Name="TimerStartButton" Content=%s Style="{StaticResource Primary}" MinWidth="120"/><Button x:Name="TimerResetButton" Content=%s Margin="10,0,0,0"/></StackPanel><WrapPanel HorizontalAlignment="Center">%s<TextBox x:Name="TimerOwnBox" Width="140" Margin="0,0,10,8" k:On.Hint=%s/><Button x:Name="TimerSetButton" Content=%s Margin="0,0,0,8"/></WrapPanel></StackPanel></ScrollViewer>'
        % ("".join('<Button x:Name="TimerMin%d" Content=%s Margin="5,0"/>' % (i, Q((p["buttons"][i]["label"] + "  " if p.get("buttons") else "") + "%s %s" % (m, T("min")))) for i, m in enumerate(p["minutes"])), Q(T("Start")), Q(T("Reset")), "" if p.get("buttons") else '<TextBox x:Name="TimerNameBox" Width="200" Margin="0,0,10,8" k:On.Hint=%s/>' % Q(T("Name")), Q(T("Own minutes")), Q(T("Set"))))
    return ('<DockPanel><Border DockPanel.Dock="Top" Style="{StaticResource Card}" Margin="0,0,0,12"><StackPanel><WrapPanel><Button x:Name="RenameFolderButton" Content=%s Margin="0,0,14,10"/><TextBlock x:Name="RenameFolderText" Style="{StaticResource Hint}" VerticalAlignment="Center" TextWrapping="Wrap" Margin="0,0,0,10"/></WrapPanel><WrapPanel><StackPanel Margin="0,0,14,10"><TextBlock Text=%s Style="{StaticResource Hint}" Margin="0,0,0,3"/><TextBox x:Name="RenameNameBox" Width="220"/></StackPanel><StackPanel Margin="0,0,14,10"><TextBlock Text=%s Style="{StaticResource Hint}" Margin="0,0,0,3"/><TextBox x:Name="RenameFirstBox" Width="100"/></StackPanel></WrapPanel></StackPanel></Border>'
            '<DockPanel DockPanel.Dock="Bottom" Margin="0,12,0,0"><Button x:Name="RenameNowButton" DockPanel.Dock="Right" Content=%s Style="{StaticResource Primary}" Margin="10,0,0,0"/><Button x:Name="RenameUndoButton" DockPanel.Dock="Right" Content=%s Margin="10,0,0,0"/><TextBlock x:Name="RenameSay" Style="{StaticResource Hint}" TextWrapping="Wrap" VerticalAlignment="Center"/></DockPanel><ListView x:Name="RenameList"/></DockPanel>' % tuple(Q(T(x)) for x in ("Choose folder", "New name", "First number", "Rename now", "Undo")))

def xaml(d):
    T = (lambda s: DE.get(s, s)) if d["language"] == "de" else (lambda s: s); once = "".join(area(p, T) for p in d["parts"] if p["part"] == "once"); rest = [p for p in d["parts"] if p["part"] != "once"]
    title = lambda p: p.get("title") or T({"timer": "Timer", "rename": "Rename"}.get(p["part"], d["name"]))
    body = area(rest[0], T) if len(rest) == 1 else '<TabControl x:Name="Pages">%s</TabControl>' % "".join('<TabItem Header=%s><Grid Margin="0,14,0,0">%s</Grid></TabItem>' % (Q(title(p)), area(p, T)) for p in rest) if rest else "<Grid/>"
    return '<Window x:Class="KryoApp.MainWindow" xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation" xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml" xmlns:k="kit" Title=%s Width="940" Height="%d" MinWidth="520" MinHeight="%d">\n<DockPanel Margin="20">\n%s\n%s\n</DockPanel>\n</Window>' % (Q(d["name"]), *((400, 300) if [p["part"] for p in d["parts"]] == ["reckoner"] else (760, 420)), once, body.replace("><", ">\n<"))

SAMPLE = {"text": ["Sample one", "Sample two"], "long": ["First line of it", "Another line"], "number": ["1234.5", "7"], "amount": ["1234.56", "5.25"]}
def value(f, i):
    k = f["kind"]
    if k in ("number", "amount"):
        lo, hi = (float(f[x]) if x in f else None for x in ("least", "most")); good = lambda v: (lo is None or float(v) >= lo) and (hi is None or float(v) <= hi)
        return next((v for v in (["17", "7"] if f.get("whole") or f.get("unit") == "%" else [SAMPLE[k][i]]) + ["17", "3", "0.5"] if good(v) and not (f.get("whole") and "." in v)), str(f.get("least", f.get("most"))))
    return "no" if k == "yesno" else "2026-01-1%d" % (5 + i) if k == "date" else "1%d:45" % (3 + i) if k == "time" else "\u2605" * (3 + i) + "\u2606" * (2 - i) if k == "stars" else f["choices"][i] if k == "choice" else SAMPLE["text"][i] if k == "pick" else SAMPLE[k][i]

def tryout(d):
    """-> (steps, again): every kind of field goes in once, one entry is changed, and what was typed has to be there after closing and opening. Lists others pick from come first."""
    steps, again = [], []; lists = [p for p in d["parts"] if p["part"] == "list"]; tabs = sum(p["part"] != "once" for p in d["parts"]) > 1; lists.sort(key=lambda p: any(f["kind"] == "pick" for f in p["fields"]))
    for p in d["parts"]:
        if p["part"] == "once":
            for f in p["fields"]:
                if f["kind"] == "text": steps.append(["type", names("once", f), "Sample start"])
        if p["part"] == "reckoner":
            for f in p["inputs"]:
                if f["kind"] not in ("yesno",): steps.append(["type", names("in", f), value(f, 0)])
            o, _ = R.reckon(p, {f["id"]: value(f, 0) for f in p["inputs"]}, R.Book(d)); n = [x for r in p["results"] for x in ["".join(c for c in o[r["id"]] if c.isdigit() or c in ".,")] if not r.get("hidden") and len(x.strip("0.,")) > 2]; steps += [["see", n[-1]]] if n else []
        if p["part"] == "timer" and p.get("phases"):          # it really goes on to the next step by itself, and what was changed is there again
            L = [f["label"] for f in p["phases"]]; line = lambda r, i: ("Runde %d von 3: %s" if d["language"] == "de" else "Round %d of 3: %s") % (r, L[i])
            steps += [["see", L[0]], ["type", "TimerRoundsBox", "3"], ["type", "TimerPhase0Box", "2"], ["see", line(1, 0)], ["press", "TimerStartButton"], ["wait", "2"], ["see", line(*((1, 1) if len(L) > 1 else (2, 0)))], ["press", "TimerStartButton"], ["press", "TimerResetButton"], ["see", line(1, 0)]]; again += [["see", line(1, 0)]]
        elif p["part"] == "timer" and p.get("buttons"): steps += [x for i, b in enumerate(p["buttons"]) for x in (["press", "TimerMin%d" % i], ["see", b["label"]], ["wait", "1"], ["press", "TimerStartButton"])] + [["type", "TimerOwnBox", "7"], ["press", "TimerSetButton"], ["see", "7:00"]]
        elif p["part"] == "timer": steps += [["press", "TimerMin0"], ["see", "%s:00" % p["minutes"][0]], ["type", "TimerNameBox", "Eggs"], ["see", "Eggs"], ["press", "TimerStartButton"], ["wait", "1"], ["press", "TimerStartButton"]] if float(p["minutes"][0]).is_integer() else []
        if p["part"] == "rename": steps += [["press", "RenameFolderButton"], ["type", "RenameNameBox", "Beach"], ["type", "RenameFirstBox", "5"], ["see", "Beach 5.jpg"], ["see", "Beach 6.jpg"], ["press", "RenameNowButton"]]
    for p in lists:
        a = big(p["id"])
        if tabs: steps.append(["press", p["title"]])
        for f in p["fields"]:
            if f["kind"] != "yesno": steps.append(["type", names(p["id"], f), value(f, 0)])
        steps.append(["press", a + "AddButton"]); see = [f for f in p["fields"] if f["kind"] in ("text", "choice")] or p["fields"][:1]
        for f in see[:3]:
            if f["kind"] not in ("date", "time"): steps.append(["see", value(f, 0)]); again += [["press", p["title"]]] * (tabs and ["press", p["title"]] not in again) + [["see", value(f, 0)]]
        # what was typed as a number has to stand there with every one of its digits, also after opening again
        for f in [f for f in p["fields"] if f["kind"] in ("amount", "number")][:4]:
            v = R.group(R.N(value(f, 0))); steps.append(["see", v]); again += [["press", p["title"]]] * (tabs and ["press", p["title"]] not in again) + [["see", v]]
    return steps, again

def make(d):
    js = json.dumps(d, ensure_ascii=True).replace('"', '""')
    code = 'using System.Windows;\n\nnamespace KryoApp\n{\n    public partial class MainWindow : Window\n    {\n        const string Description = @"%s";\n        public MainWindow()\n        {\n            InitializeComponent();\n            CoreWindow.Start(this, Description);\n        }\n    }\n}\n' % js
    if d.get("own"): code = code.rstrip()[:-1] + d["own"] + "\n}\n"          # its class Own with Start(MainWindow, CoreWindow): only for what the description can't say
    if d.get("own"): code = code.replace("CoreWindow.Start(this, Description);", "Own.Start(this, CoreWindow.Start(this, Description));")
    s, a = tryout(d); return {"name": d["name"], "icon": d.get("icon", ""), "color": d.get("color", ""), "xaml": xaml(d), "code": code, "steps": s, "again": a, "describe": d}
