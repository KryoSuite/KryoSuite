// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// Tries a finished program out where nobody sees it: on a desktop of its own, in a box that ends everything it started,
// without the right to change any of the person's files (it may only write in the throwaway folder). It looks at the window, presses the buttons and tells what happened.
// Tester.exe run spec.json result.json      Tester.exe icon X #RRGGBB file.ico
using System; using System.Collections.Generic; using System.Diagnostics; using System.Globalization; using System.IO; using System.Linq; using System.Runtime.InteropServices; using System.Text; using System.Threading; using System.Web.Script.Serialization; using System.Windows; using System.Windows.Automation; using System.Windows.Media; using System.Windows.Media.Imaging;

static class Tester
{
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)] struct SI { public int cb; public string r, desk, title; public int x, y, w, h, cx, cy, fill, flags; public short show, r2; public IntPtr r3, i, o, e; }
    [StructLayout(LayoutKind.Sequential)] struct PI { public IntPtr p, t; public int pid, tid; }
    [StructLayout(LayoutKind.Sequential)] struct BASIC { public long t1, t2; public uint flags; public UIntPtr min, max; public uint active; public UIntPtr aff; public uint prio, sched; }
    [StructLayout(LayoutKind.Sequential)] struct EXT { public BASIC b; public ulong i1, i2, i3, i4, i5, i6; public UIntPtr pmem, jmem, pp, pj; }
    [StructLayout(LayoutKind.Sequential)] struct LABEL { public IntPtr sid; public uint attr; }
    [DllImport("user32", CharSet = CharSet.Unicode, SetLastError = true)] static extern IntPtr CreateDesktopW(string n, IntPtr a, IntPtr b, int f, uint access, ref SA s);
    [StructLayout(LayoutKind.Sequential)] struct SA { public int n; public IntPtr sd; public int inh; } [DllImport("advapi32", CharSet = CharSet.Unicode, SetLastError = true)] static extern bool ConvertStringSecurityDescriptorToSecurityDescriptorW(string s, int rev, out IntPtr sd, IntPtr n);
    [DllImport("kernel32", CharSet = CharSet.Unicode, SetLastError = true)] static extern bool CreateProcessW(string a, StringBuilder c, IntPtr p, IntPtr t, bool inh, uint f, IntPtr env, string dir, ref SI si, out PI pi);
    [DllImport("advapi32", CharSet = CharSet.Unicode, SetLastError = true)] static extern bool CreateProcessAsUserW(IntPtr tok, string a, StringBuilder c, IntPtr p, IntPtr t, bool inh, uint f, IntPtr env, string dir, ref SI si, out PI pi);
    [DllImport("kernel32", SetLastError = true)] static extern IntPtr CreateJobObjectW(IntPtr a, IntPtr n);
    [DllImport("kernel32", SetLastError = true)] static extern bool SetInformationJobObject(IntPtr j, int c, ref EXT e, int n);
    [DllImport("kernel32", SetLastError = true)] static extern bool SetInformationJobObject(IntPtr j, int c, ref uint e, int n);
    [DllImport("kernel32", SetLastError = true)] static extern bool AssignProcessToJobObject(IntPtr j, IntPtr p);
    [DllImport("kernel32")] static extern uint ResumeThread(IntPtr t); [DllImport("kernel32")] static extern bool TerminateProcess(IntPtr p, uint c); [DllImport("kernel32")] static extern bool TerminateJobObject(IntPtr p, uint c); [DllImport("kernel32")] static extern uint WaitForSingleObject(IntPtr h, uint ms); [DllImport("kernel32")] static extern bool GetExitCodeProcess(IntPtr p, out uint c); [DllImport("kernel32")] static extern bool CloseHandle(IntPtr h); [DllImport("kernel32")] static extern IntPtr GetCurrentProcess(); [DllImport("kernel32")] static extern uint GetCurrentThreadId();
    [DllImport("advapi32", SetLastError = true)] static extern bool OpenProcessToken(IntPtr p, uint a, out IntPtr t); [DllImport("advapi32", SetLastError = true)] static extern bool DuplicateTokenEx(IntPtr t, uint a, IntPtr s, int lvl, int typ, out IntPtr n); [DllImport("advapi32", CharSet = CharSet.Unicode, SetLastError = true)] static extern bool ConvertStringSidToSidW(string s, out IntPtr sid); [DllImport("advapi32", SetLastError = true)] static extern bool SetTokenInformation(IntPtr t, int c, ref LABEL l, int n); [DllImport("advapi32")] static extern int GetLengthSid(IntPtr s);
    delegate bool EnumProc(IntPtr h, IntPtr l); [DllImport("user32")] static extern bool EnumDesktopWindows(IntPtr d, EnumProc f, IntPtr l); [DllImport("user32")] static extern uint GetWindowThreadProcessId(IntPtr h, out int pid); [DllImport("user32")] static extern bool IsWindowVisible(IntPtr h); [DllImport("user32")] static extern bool IsWindowEnabled(IntPtr h); [DllImport("user32", CharSet = CharSet.Unicode)] static extern int GetWindowTextW(IntPtr h, StringBuilder s, int n); [DllImport("user32", CharSet = CharSet.Unicode)] static extern int GetClassNameW(IntPtr h, StringBuilder s, int n); [DllImport("user32")] static extern bool PostMessageW(IntPtr h, uint m, IntPtr w, IntPtr l); [DllImport("user32")] static extern IntPtr SendMessageTimeoutW(IntPtr h, uint m, IntPtr w, IntPtr l, uint f, uint ms, out IntPtr r);
    [StructLayout(LayoutKind.Sequential)] struct RECT { public int l, t, r, b; } [DllImport("user32")] static extern bool GetWindowRect(IntPtr h, out RECT r);

    static readonly JavaScriptSerializer J = new JavaScriptSerializer { MaxJsonLength = int.MaxValue };
    static Dictionary<string, object> spec; static string dir; static readonly List<string> faults = new List<string>(), notes = new List<string>(); static readonly Dictionary<string, object> res = new Dictionary<string, object>();

    [STAThread]
    static int Main(string[] a)
    {
        try
        {
            if (a[0] == "icon") return Icon(a[1], a[2], a[3]);
            if (a[0] == "run")
            {
                string desk = "KryoTry" + Process.GetCurrentProcess().Id; var sa = new SA(); sa.n = Marshal.SizeOf(sa); ConvertStringSecurityDescriptorToSecurityDescriptorW("D:(A;;GA;;;" + System.Security.Principal.WindowsIdentity.GetCurrent().User.Value + ")S:(ML;;NW;;;LW)", 1, out sa.sd, IntPtr.Zero);      // a program with fewer rights may open its window here, too
                if (CreateDesktopW(desk, IntPtr.Zero, IntPtr.Zero, 0, 0x10000000, ref sa) == IntPtr.Zero) throw new Exception("desktop " + Marshal.GetLastWin32Error());
                IntPtr job = Job(0, 3000, false); var si = new SI { desk = desk }; si.cb = Marshal.SizeOf(si); PI pi; string me = System.Reflection.Assembly.GetExecutingAssembly().Location;
                if (!CreateProcessW(null, new StringBuilder("\"" + me + "\" inside \"" + a[1] + "\" \"" + a[2] + "\" " + desk), IntPtr.Zero, IntPtr.Zero, false, 0x08000004, IntPtr.Zero, null, ref si, out pi)) throw new Exception("start " + Marshal.GetLastWin32Error());
                AssignProcessToJobObject(job, pi.p); ResumeThread(pi.t); uint w = WaitForSingleObject(pi.p, 170000); TerminateJobObject(job, 1); return w == 0 ? 0 : 5;
            }
            spec = J.Deserialize<Dictionary<string, object>>(File.ReadAllText(a[1], Encoding.UTF8)); dir = (string)spec["folder"];
            var t = new Thread(() => { try { Inside(a[3]); } catch (Exception e) { res["tester"] = e.ToString(); } }); t.SetApartmentState(ApartmentState.MTA); t.Start(); t.Join(160000);
            res["faults"] = faults; res["notes"] = notes; File.WriteAllText(a[2], J.Serialize(res), Encoding.UTF8); return 0;
        }
        catch (Exception e) { try { File.WriteAllText(a[a.Length > 2 ? 2 : 1], J.Serialize(new { tester = e.ToString() }), Encoding.UTF8); } catch (Exception) { } return 4; }
    }

    static IntPtr Job(uint programs, int mb, bool closed)
    {
        IntPtr j = CreateJobObjectW(IntPtr.Zero, IntPtr.Zero); var e = new EXT(); e.b.flags = 0x2000 | 0x200 | (programs > 0 ? 8u : 0); e.b.active = programs; e.jmem = (UIntPtr)((ulong)mb << 20); SetInformationJobObject(j, 9, ref e, Marshal.SizeOf(e));
        if (closed) { uint ui = 0x2 | 0x4 | 0x8 | 0x10 | 0x40 | 0x80; SetInformationJobObject(j, 4, ref ui, 4); }      // no clipboard, no Windows settings, no switching or closing of desktops
        return j;
    }

    static IntPtr proc, wjob; static int pid; static string desktop;
    static void Launch()
    {
        IntPtr tok, low, sid; if (!OpenProcessToken(GetCurrentProcess(), 0x2 | 0x8 | 0x1 | 0x80, out tok) || !DuplicateTokenEx(tok, 0x2000000, IntPtr.Zero, 0, 1, out low)) throw new Exception("token " + Marshal.GetLastWin32Error());
        ConvertStringSidToSidW("S-1-16-4096", out sid); var l = new LABEL { sid = sid, attr = 0x20 }; if (!SetTokenInformation(low, 25, ref l, Marshal.SizeOf(l) + GetLengthSid(sid))) throw new Exception("level " + Marshal.GetLastWin32Error());
        Environment.SetEnvironmentVariable("KRYO_TEST", dir); Environment.SetEnvironmentVariable("TEMP", dir); Environment.SetEnvironmentVariable("TMP", dir);
        wjob = Job(1, 1500, true); var si = new SI { desk = desktop }; si.cb = Marshal.SizeOf(si); PI pi;
        if (!CreateProcessAsUserW(low, null, new StringBuilder("\"" + spec["exe"] + "\""), IntPtr.Zero, IntPtr.Zero, false, 0x4 | 0x4000, IntPtr.Zero, dir, ref si, out pi)) throw new Exception("program " + Marshal.GetLastWin32Error());
        AssignProcessToJobObject(wjob, pi.p); ResumeThread(pi.t); proc = pi.p; pid = pi.pid;
    }
    static bool Gone(uint ms = 0) { return WaitForSingleObject(proc, ms) == 0; }
    static List<IntPtr> Windows() { var o = new List<IntPtr>(); EnumDesktopWindows(IntPtr.Zero, (h, l) => { int p; GetWindowThreadProcessId(h, out p); if (p == pid && IsWindowVisible(h)) { var c = new StringBuilder(200); GetClassNameW(h, c, 200); RECT r; GetWindowRect(h, out r); if (c.ToString().StartsWith("HwndWrapper") && r.r - r.l > 60 && r.b - r.t > 40) o.Add(h); } return true; }, IntPtr.Zero); return o; }
    static string Title(IntPtr h) { var s = new StringBuilder(300); GetWindowTextW(h, s, 300); return s.ToString(); }
    static bool Answers(IntPtr h, uint ms = 6000) { IntPtr r; return SendMessageTimeoutW(h, 0, IntPtr.Zero, IntPtr.Zero, 2, ms, out r) != IntPtr.Zero; }
    static string[] Lines(string f) { for (int i = 0; i < 5; i++) try { f = Path.Combine(dir, Path.GetFileName(f)); return File.Exists(f) ? File.ReadAllLines(f, Encoding.UTF8) : new string[0]; } catch (IOException) { Thread.Sleep(50); } return new string[0]; }
    static int errs; static string NewErrors() { var l = Lines("errors.txt"); if (l.Length <= errs) return null; string s = string.Join(" | ", l.Skip(errs).Distinct().Take(3)); errs = l.Length; return s; }

    class Item { public AutomationElement e; public string id, name, type, value; public bool on; public Rect r; public string Say { get { return "\"" + (name != "" ? name : id) + "\""; } } }
    static List<Item> All(IntPtr w)
    {
        var o = new List<Item>(); var q = new CacheRequest(); foreach (var a in new AutomationProperty[] { AutomationElement.AutomationIdProperty, AutomationElement.NameProperty, AutomationElement.HelpTextProperty, AutomationElement.ItemStatusProperty, AutomationElement.ControlTypeProperty, AutomationElement.IsEnabledProperty, AutomationElement.IsOffscreenProperty, AutomationElement.BoundingRectangleProperty, ValuePattern.ValueProperty, TogglePattern.ToggleStateProperty, RangeValuePattern.ValueProperty, SelectionItemPattern.IsSelectedProperty }) q.Add(a);
        AutomationElementCollection found = null; for (int again = 0; found == null; again++) try { using (q.Activate()) found = AutomationElement.FromHandle(w).FindAll(TreeScope.Descendants, System.Windows.Automation.Condition.TrueCondition); } catch (ElementNotAvailableException) { return o; } catch (COMException) { if (again >= 5) throw; Thread.Sleep(200); }      // everything in one go: asking for each thing by itself takes seconds
        foreach (AutomationElement e in found) try
            {
                var c = e.Cached; string v = ""; foreach (var a in new AutomationProperty[] { ValuePattern.ValueProperty, TogglePattern.ToggleStateProperty, RangeValuePattern.ValueProperty, SelectionItemPattern.IsSelectedProperty }) { object x = e.GetCachedPropertyValue(a, true); if (x != AutomationElement.NotSupported && x != null) v += Convert.ToString(x, CultureInfo.InvariantCulture); }
                if (c.AutomationId == "PART_Button" || c.AutomationId == "PART_TextBox" && c.ControlType == ControlType.Edit) continue; string kind = c.ControlType.ProgrammaticName.Replace("ControlType.", ""); if (kind == "DataGrid") kind = "List"; if (kind == "DataItem") kind = "ListItem";          // the inside of a date box; a table is a list too
                if (kind == "List" && !string.IsNullOrEmpty(c.HelpText)) o.Add(new Item { e = e, id = "", name = c.HelpText, type = "Text", value = "", r = Rect.Empty });
                if (kind == "Text" && !string.IsNullOrEmpty(c.ItemStatus)) o.Add(new Item { e = e, id = "", name = c.ItemStatus, type = "Text", value = "", r = Rect.Empty });          // the own words of the program, before the frame made "1 chore" of "1 chores"
                o.Add(new Item { e = e, id = c.AutomationId ?? "", name = c.Name ?? "", type = kind, value = v, on = c.IsEnabled && !c.IsOffscreen, r = c.BoundingRectangle }); if (o.Count > 700) break;
            }
            catch (ElementNotAvailableException) { }
        return o;
    }
    static string State() { var s = new StringBuilder(); foreach (var w in Windows()) { s.Append("[" + Title(w) + "]"); foreach (var i in All(w)) s.Append(i.type + i.id + i.name + "=" + i.value + (i.on ? "+" : "-") + (i.r.IsEmpty ? 0 : (int)i.r.Width) + ";"); } foreach (var f in Directory.EnumerateFiles(dir, "*", SearchOption.AllDirectories)) { string n = Path.GetFileName(f); if (n != "picture.ask" && !n.EndsWith(".png") && n != "errors.txt" && !n.StartsWith("do.")) { var x = new FileInfo(f); s.Append(n + x.Length + x.LastWriteTimeUtc.Ticks); } } return s.ToString(); }
    static readonly Dictionary<string, string> typed = new Dictionary<string, string>();       // what was typed into a box does not count as shown by the program
    static string Seen() { var s = new StringBuilder(); foreach (var w in Windows()) { s.Append(Title(w) + "\n"); foreach (var i in All(w)) { string own; if (typed.TryGetValue(i.id, out own) && own == i.value && i.type == "Edit") continue; s.Append(i.name + "\n" + i.value + "\n"); } } s.Append(string.Join("\n", Lines("said.txt"))); return s.ToString(); }

    static void Picture(string name) { string to = Path.Combine(dir, name); if (File.Exists(to)) return; File.WriteAllText(Path.Combine(dir, "picture.ask.new"), name); try { File.Move(Path.Combine(dir, "picture.ask.new"), Path.Combine(dir, "picture.ask")); } catch (IOException) { return; } for (int i = 0; i < 40 && !File.Exists(to) && !Gone(); i++) Thread.Sleep(100); }
    // The title of the window often has the same words as a tab: what can be pressed comes first.
    static bool Named(Item i, string key) { return string.Equals(i.name.Trim('_', ' ', '.', '\u2026'), key.Trim('_', ' ', '.', '\u2026'), StringComparison.OrdinalIgnoreCase); }
    static Item Get(string key) { key = key.Trim(); var all = Windows().SelectMany(w => IsWindowEnabled(w) ? All(w) : new List<Item>()).ToList(); return all.FirstOrDefault(i => i.id == key) ?? all.FirstOrDefault(i => i.type == "TabItem" && Named(i, key)) ?? all.FirstOrDefault(i => i.type == "Button" && Named(i, key)) ?? all.FirstOrDefault(i => i.type != "Text" && Named(i, key)) ?? all.FirstOrDefault(i => string.Equals(i.name, key, StringComparison.OrdinalIgnoreCase)); }

    static bool Inside2(string what, Item i, string text = "")       // the frame does it from the inside; false = it couldn't, then from the outside
    {
        return !i.r.IsEmpty && Tell(string.Format(CultureInfo.InvariantCulture, "{0} {1:0.#} {2:0.#} {3}", what, i.r.X + i.r.Width / 2, i.r.Y + i.r.Height / 2, text)) == "yes";
    }
    static string Tell(string all)
    {
        string ask = Path.Combine(dir, "do.ask"), done = Path.Combine(dir, "do.done"); try { File.Delete(done); File.WriteAllText(ask + ".new", all, Encoding.UTF8); File.Move(ask + ".new", ask); } catch (IOException) { return ""; }
        for (int n = 0; n < 100 && !Gone(); n++) { if (File.Exists(done)) try { return File.ReadAllText(done, Encoding.UTF8); } catch (IOException) { } Thread.Sleep(20); } try { File.Delete(ask); } catch (IOException) { } return "";
    }
    static readonly HashSet<string> cut = new HashSet<string>();
    [DllImport("user32")] static extern uint GetDpiForWindow(IntPtr h);
    static int measured; static void Whole(string when, string how)          // is everything in the window to be seen completely?
    {
        string said = Tell(how); if (!said.StartsWith("yes")) { if (Windows().Count == 1) notes.Add("could not be measured " + when); return; } measured++; RECT q; var ws = Windows(); if (ws.Count > 0 && GetWindowRect(ws[0], out q)) { double k = 1; try { k = GetDpiForWindow(ws[0]) / 96.0; } catch (EntryPointNotFoundException) { } res["size"] = new[] { (int)((q.r - q.l) / k), (int)((q.b - q.t) / k) }; } res["measured"] = measured;
        var l = said.Split('\n').Skip(1).Where(x => x.Trim() != "" && cut.Add(x)).ToList(); if (l.Count > 0) (how == "small" ? notes : faults).Add("CUT " + when + ": not completely visible, cut off by the window or by what is around it: " + string.Join(" | ", l));
    }
    static bool compared; static HashSet<string> Files() { string d = Path.Combine(dir, "sample folder"); try { return new HashSet<string>(Directory.Exists(d) ? Directory.EnumerateFiles(d, "*", SearchOption.AllDirectories).Select(Path.GetFileName) : new string[0], StringComparer.OrdinalIgnoreCase); } catch (IOException) { return new HashSet<string>(); } }
    static bool Press(Item i)
    {
        var had = compared ? new HashSet<string>() : Files(); if (had.Count == 0) return Press_(i); var seen = Seen().Split('\n').Select(x => x.Trim()).ToList(); if (!had.Any(h => seen.Any(x => x.IndexOf(h, StringComparison.OrdinalIgnoreCase) >= 0))) return Press_(i);          // the old names stand there too
        var said = seen.Where(x => x.Split(' ').Length < 7 && !had.Any(h => x.IndexOf(h, StringComparison.OrdinalIgnoreCase) >= 0) && Match(x, @"^[^\\/:*?""<>|]{1,80}\.(jpg|txt)$") && !had.Contains(x)).Distinct(StringComparer.OrdinalIgnoreCase).ToList(); bool did = Press_(i); if (said.Count < 2) return did;
        var now = Files(); for (int k = 0; k < 6 && now.SetEquals(had); k++) { Thread.Sleep(150); now = Files(); } if (now.SetEquals(had)) return did; Thread.Sleep(300); now = Files();          // it may take a moment
        var made = now.Where(x => !had.Contains(x)).ToList(); var gone = had.Where(x => !now.Contains(x)).ToList(); var other = made.Where(x => !said.Contains(x, StringComparer.OrdinalIgnoreCase)).ToList(); var not = said.Where(x => !now.Contains(x)).ToList();
        if (gone.Count > 0 && other.Count > 0 && not.Count > 0) { compared = true; faults.Add("PREVIEW: before " + i.Say + " was pressed the window showed \"" + not[0] + "\", but in the folder the file is now called \"" + other[0] + "\""); }
        return did;
    }
    static bool Press_(Item i)
    {
        if (Inside2("press", i)) { Thread.Sleep(250); return true; }
        object p; bool did = false; var t = new Thread(() => { try { if (i.e.TryGetCurrentPattern(InvokePattern.Pattern, out p)) { ((InvokePattern)p).Invoke(); did = true; } else if (i.e.TryGetCurrentPattern(TogglePattern.Pattern, out p)) { ((TogglePattern)p).Toggle(); did = true; } else if (i.e.TryGetCurrentPattern(SelectionItemPattern.Pattern, out p)) { ((SelectionItemPattern)p).Select(); did = true; } else if (i.e.TryGetCurrentPattern(ExpandCollapsePattern.Pattern, out p)) { ((ExpandCollapsePattern)p).Expand(); did = true; } } catch (Exception) { } }); t.IsBackground = true; t.Start(); t.Join(4000); Thread.Sleep(350); return did;
    }
    static bool Type(Item i, string text)
    {
        if (i.id != "") used.Add(i.id); if (i.type == "Edit" && Inside2("type", i, text)) { Thread.Sleep(100); return true; }
        object p; try
        {
            if (i.e.TryGetCurrentPattern(ValuePattern.Pattern, out p) && !((ValuePattern)p).Current.IsReadOnly) { DateTime day; if (i.type != "Edit" && DateTime.TryParse(text, CultureInfo.InvariantCulture, DateTimeStyles.None, out day)) text = day.ToString("yyyy-MM-dd"); ((ValuePattern)p).SetValue(text); Thread.Sleep(120); return true; }
            if (i.e.TryGetCurrentPattern(RangeValuePattern.Pattern, out p)) { double v; var r = (RangeValuePattern)p; if (double.TryParse(text, NumberStyles.Any, CultureInfo.InvariantCulture, out v)) { r.SetValue(Math.Max(r.Current.Minimum, Math.Min(r.Current.Maximum, v))); Thread.Sleep(120); return true; } }
            if (i.e.TryGetCurrentPattern(ExpandCollapsePattern.Pattern, out p)) { ((ExpandCollapsePattern)p).Expand(); Thread.Sleep(200); var x = Get(text); if (x == null) { ((ExpandCollapsePattern)p).Collapse(); return false; } bool ok = Press(x); try { ((ExpandCollapsePattern)p).Collapse(); } catch (Exception) { } return ok; }
        }
        catch (Exception) { }
        return false;
    }
    // The one entry of a list that was named: exactly, or as the only one with that word in it ("km" = "Kilometres (km)"). "" = chosen, else the entries there are.
    static string Choose(Item i, string want)
    {
        object p; ExpandCollapsePattern open = null; string there = ""; bool did = false; want = want.Trim();
        if (i.type == "ComboBox" && !i.r.IsEmpty) { string a = Tell(string.Format(CultureInfo.InvariantCulture, "choose {0} {1} {2}", i.r.X + i.r.Width / 2, i.r.Y + i.r.Height / 2, want)); if (a == "yes") { Thread.Sleep(250); return ""; } if (a.StartsWith("it has: ")) { Thread.Sleep(250); return a; } }          // from the inside; otherwise as before
        var t = new Thread(() =>
        {
            try
            {
                if (i.e.TryGetCurrentPattern(ExpandCollapsePattern.Pattern, out p)) { open = (ExpandCollapsePattern)p; open.Expand(); Thread.Sleep(250); }
                var l = i.e.FindAll(TreeScope.Descendants, new OrCondition(new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.ListItem), new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.DataItem), new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.TabItem))).Cast<AutomationElement>().ToList();
                var names = l.Select(e => { var inside = e.FindAll(TreeScope.Descendants, new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.Text)).Cast<AutomationElement>().Select(x => x.Current.Name).Where(x => x != "").ToList(); return inside.Count > 0 ? string.Join(" ", inside) : e.Current.Name; }).ToList();      // what is to be read there, not the name of an object
                int at = names.FindIndex(n => string.Equals(n.Trim(), want, StringComparison.OrdinalIgnoreCase));
                if (at < 0) { var part = Enumerable.Range(0, names.Count).Where(n => Match(names[n], @"(?<!\w)" + System.Text.RegularExpressions.Regex.Escape(want) + @"(?!\w)")).ToList(); if (part.Count == 1) at = part[0]; }
                there = string.Join(" | ", names.Take(20)); if (at >= 0 && l[at].TryGetCurrentPattern(SelectionItemPattern.Pattern, out p)) { ((SelectionItemPattern)p).Select(); did = true; }
            }
            catch (Exception) { }
            try { if (open != null) open.Collapse(); } catch (Exception) { }
        });
        t.IsBackground = true; t.Start(); t.Join(8000); Thread.Sleep(250); return did ? "" : "it has: " + there;
    }
    static bool Bad(string after)
    {
        string e = NewErrors(); if (Gone()) { faults.Add("CRASH: the program ended by itself " + after + (e != null ? ": " + e : "")); return true; }
        if (e != null) faults.Add("ERROR " + after + ": " + e); var w = Windows(); if (w.Count > 0 && !Answers(w[0])) { faults.Add("HANGS: the window stopped answering " + after); return true; }
        return false;
    }
    static bool Open(string when)
    {
        Launch(); var sw = Stopwatch.StartNew(); while (sw.ElapsedMilliseconds < 30000 && !Gone() && Windows().Count == 0) Thread.Sleep(100);
        if (Windows().Count == 0) { uint code; GetExitCodeProcess(proc, out code); res["exit"] = code.ToString("X"); string e = NewErrors(); faults.Add((Gone() ? "NO START: the program ended before its window opened" : "NO WINDOW: no window came up") + when + (e != null ? ": " + e : "")); return false; }
        res["open_ms"] = sw.ElapsedMilliseconds; Thread.Sleep(700); return !Bad("while it was opening" + when);
    }
    static bool Close()
    {
        foreach (var w in Windows().AsEnumerable()) PostMessageW(w, 0x10, IntPtr.Zero, IntPtr.Zero); for (int i = 0; i < 30 && !Gone(200); i++) if (i % 8 == 7) foreach (var w in Windows()) PostMessageW(w, 0x10, IntPtr.Zero, IntPtr.Zero);
        bool ok = Gone(); if (!ok) { faults.Add("CLOSE: the window can't be closed with X"); TerminateJobObject(wjob, 1); Gone(2000); } string e = NewErrors(); if (e != null) faults.Add("ERROR while closing: " + e); return ok;
    }
    static List<int> Clocks() { return Windows().SelectMany(w => All(w)).Where(i => i.type != "Edit").Select(i => Clock(i.name)).ToList(); }
    static string Boxes() { return string.Join(" | ", Windows().SelectMany(w => All(w)).Where(i => (i.type == "Edit" || i.type == "ComboBox" || i.type == "ListItem" && i.value.EndsWith("True")) && i.id != "PART_EditableTextBox").Select(i => (i.id != "" ? i.id : i.type) + " = " + (i.type == "ListItem" ? i.name : i.type == "ComboBox" ? Chosen(i) : i.value)).Distinct().Take(15)); }
    static string Chosen(Item i) { try { object p; if (i.value != "") return i.value; if (i.e.TryGetCurrentPattern(SelectionPattern.Pattern, out p)) { var s = ((SelectionPattern)p).Current.GetSelection(); if (s.Length > 0) return s[0].Current.Name; } } catch (Exception) { } return ""; }
    static bool timed; static void Speed()          // a clock that runs has to run at the speed of a real one
    {
        var a = Clocks(); if (a.All(x => x < 0)) return; Thread.Sleep(1300); var b = Clocks(); if (a.SequenceEqual(b)) return;
        var sw = Stopwatch.StartNew(); Thread.Sleep(3000); var c = Clocks(); double real = sw.Elapsed.TotalSeconds; if (c.Count != b.Count) return;
        for (int i = 0; i < b.Count; i++) { int d = Math.Abs(c[i] - b[i]); if (b[i] > 8 && c[i] > 0 && d > 0) { timed = true; if (d > real + 2.2 || d < real - 2.2) faults.Add("CLOCK: in " + real.ToString("0.0", CultureInfo.InvariantCulture) + " real seconds the clock moved by " + d + " seconds"); else notes.Add("the clock runs at the right speed"); } }
    }
    static string Even(string s) { return System.Text.RegularExpressions.Regex.Replace(s, @"[ \t\u00a0]+", " ").Trim(); }
    static int Clock(string s) { var m = System.Text.RegularExpressions.Regex.Match(s.Trim(), @"^(?:(\d+):)?(\d+):(\d\d)$"); if (!m.Success) return -1; int h; int.TryParse(m.Groups[1].Value, out h); return h * 3600 + int.Parse(m.Groups[2].Value) * 60 + int.Parse(m.Groups[3].Value); }       // a running clock is a few seconds further by the time it is read
    // One look at the window, part by part. What moves by itself (a clock, a bar) proves nothing about a button.
    class Look { public List<string> keys = new List<string>(), vals = new List<string>(); public Stopwatch at = Stopwatch.StartNew(); }
    static HashSet<string> moving;
    static Look Now()
    {
        var l = new Look(); var n = new Dictionary<string, int>(); Action<string, string> add = (k, v) => { int c; n.TryGetValue(k, out c); n[k] = c + 1; l.keys.Add(k + "#" + c); l.vals.Add(v); };
        foreach (var w in Windows()) { add("window", Title(w)); foreach (var i in All(w)) add(i.type + " " + i.id + (i.on ? " +" : " -"), i.name + "=" + i.value + (i.type == "Text" || i.r.IsEmpty ? "" : "|" + (int)i.r.Width)); }
        foreach (var f in Directory.EnumerateFiles(dir, "*", SearchOption.AllDirectories)) { string x = Path.GetFileName(f); if (x != "picture.ask" && !x.EndsWith(".png") && x != "errors.txt" && !x.StartsWith("do.")) try { var y = new FileInfo(f); add("file " + x, y.Length + " " + y.LastWriteTimeUtc.Ticks); } catch (IOException) { } }
        return l;
    }
    static HashSet<string> Moves()          // looks twice without touching anything
    {
        var a = Now(); Thread.Sleep(1300); var b = Now(); var m = new HashSet<string>(); if (a.keys.SequenceEqual(b.keys)) for (int i = 0; i < a.keys.Count; i++) if (a.vals[i] != b.vals[i]) m.Add(a.keys[i]); return m;
    }
    static Look Before() { if (moving == null) moving = Moves(); return Now(); }
    static bool Differs(Look a, Look b, HashSet<string> own)
    {
        if (!a.keys.SequenceEqual(b.keys)) return true;
        for (int i = 0; i < a.keys.Count; i++)
        {
            if (a.vals[i] == b.vals[i]) continue; if (!own.Contains(a.keys[i])) return true;
            int x = Clock(a.vals[i].Split('=')[0]), y = Clock(b.vals[i].Split('=')[0]); if (x >= 0 && y >= 0 && Math.Abs(y - x) > (b.at.ElapsedMilliseconds + a.at.ElapsedMilliseconds) / 1000.0 + 3) return true;          // a clock that jumps was set by the button
        }
        return false;
    }
    static bool Else(Look a) { var b = Now(); return !a.keys.SequenceEqual(b.keys) || Enumerable.Range(0, a.keys.Count).Any(i => a.vals[i] != b.vals[i] && (Clock(a.vals[i].Split('=')[0]) < 0 || Clock(b.vals[i].Split('=')[0]) < 0)); }          // something other than a clock changed (in the steps nothing may take long: the next one may look at the clock)
    static bool Later(Look a) { Thread.Sleep(700); return Else(a); }
    static readonly HashSet<string> used = new HashSet<string>();          // boxes that were filled in and buttons that did something
    static bool Did(Look old, int wait, string name)          // did the press change anything that doesn't move by itself?
    {
        var own = moving ?? new HashSet<string>(); var now = Now(); bool did = Differs(old, now, own); if (!did) { Thread.Sleep(wait); now = Now(); did = Differs(old, now, own); }
        if (own.Count == 0 && !did) return false;
        if (own.Count == 0 && !old.keys.SequenceEqual(now.keys) && !Clocks().Any(x => x >= 0)) return true;          // something came or went, and there is no clock
        bool ticks = old.keys.SequenceEqual(now.keys) ? Enumerable.Range(0, now.keys.Count).Any(i => old.vals[i] != now.vals[i] && !own.Contains(now.keys[i]) && Clock(now.vals[i].Split('=')[0]) >= 0) : own.Count == 0;
        if (did && !ticks && !Match(name, "start|stop|pause|resume|reset|go on|continue|weiter|anhalten")) return true;          // clear already: no need to watch the clock again after every button
        moving = Moves(); return did || !own.SetEquals(moving);          // Stop: the clock doesn't move any more
    }

    static string Class(Item i) { try { return i.e.Current.ClassName; } catch (Exception) { return ""; } }
    // An entry typed in by mistake has to go away again, and stay away after closing and opening.
    static bool kept; const string AWAY = @"\b(remove|delete|l\u00f6schen|entfernen|eliminar|borrar|quitar|supprimer|enlever|elimina|rimuovi|excluir|remover|verwijder\w*)\b|^(remove|delete)|(Remove|Delete)(Button|Btn)?$";
    static bool Has(Item i, string x) { try { return i.name.IndexOf(x, StringComparison.OrdinalIgnoreCase) >= 0 || i.e.FindAll(TreeScope.Descendants, System.Windows.Automation.Condition.TrueCondition).Cast<AutomationElement>().Any(e => (e.Current.Name ?? "").IndexOf(x, StringComparison.OrdinalIgnoreCase) >= 0); } catch (Exception) { return false; } }
    static int Rows() { return Windows().SelectMany(x => All(x)).Count(i => i.type == "ListItem" && Has(i)); }
    static bool adds; const string ADDS = @"^\W*(add|save|new|create|insert|enter|record|log|put|hinzu\w*|speicher\w*|neu\w*|eintragen|anlegen|a\u00f1adir|agregar|guardar|ajouter|enregistrer|aggiungi|salva|toevoegen|opslaan|adicionar|salvar)\b(?!.*\bscore)|^\s*[+\u2795]|hinzuf\u00fcgen";
    static void Back()
    {
        if (clock.ElapsedMilliseconds > 120000) return;          // a slow PC: the try-out has to come to an end
        typed.Clear(); if (!Open(" once more")) return; int n = faults.Count; Steps("steps"); if (Gone()) return; faults.RemoveRange(n, faults.Count - n); int had = Rows(); if (had == 0) return;
        var tried = new HashSet<string>(); int left = had; string by = "";
        for (int go = 0; go < 3 && left >= had; go++)          // "Remove person" doesn't remove a feeding: then the next one
        {
            var row = Windows().Where(IsWindowEnabled).SelectMany(x => All(x)).LastOrDefault(i => i.type == "ListItem" && i.on && Has(i)); if (row == null) return; Press(row); if (Bad("after choosing an entry")) return;
            var all = Windows().Where(IsWindowEnabled).SelectMany(x => All(x)).Where(i => i.type == "Button" && !tried.Contains(i.id + "|" + i.name) && !Match(i.id + " " + i.name, @"\ball\b|All(Button)?$|alle")).ToList();
            var b = all.LastOrDefault(i => i.on && row.r.Contains(i.r) && (Match(i.id + " " + i.name, AWAY) || Match(i.name, "^([x\u2715\u2716\u00d7\u2717\u2796\u2212\u2013\ue74d\ue711-]|\ud83d\uddd1\ufe0f?)$"))) ?? all.FirstOrDefault(i => i.on && (Match(i.name, AWAY) || Match(i.id, AWAY)));
            if (b == null) break; tried.Add(b.id + "|" + b.name); by = b.Say; int windows = Windows().Count; Press(b); if (Bad("after pressing " + b.Say)) return; Thread.Sleep(300);
            if (Windows().Count > windows) { var yes = Windows().Where(IsWindowEnabled).SelectMany(x => All(x)).FirstOrDefault(i => i.type == "Button" && i.on && Match(i.name, "^_?(yes|ok|ja|s\u00ed|oui)|" + AWAY)); if (yes != null) { Press(yes); if (Bad("after pressing " + yes.Say)) return; } }
            left = Rows();
        }
        if (left >= had)
        {
            if (adds && !Windows().SelectMany(x => All(x)).Any(i => i.type == "Button" && (Match(i.name, @"\b(clear|empty|leeren|vaciar|vider|svuota|limpar|legen)\b(?!.*\b(fields?|form|search|filter|input|box|selection|felder|suche)\b)") || Match(i.id + " " + i.name, @"\b(given back|returned|undo|edit|change|\u00e4ndern|zur\u00fcck\w*)\b|(Undo|Edit|Change|Returned|Back)(Button)?$")))) faults.Add("FOREVER: an entry that was typed in by mistake can't be taken back: no button removes the chosen entry" + (by != "" ? ", " + by + " doesn't either" : "")); return;
        }
        if (!Close()) return;
        if (!Open(" after an entry was removed")) return; if (Rows() > left) faults.Add("COMES BACK: an entry that was removed with " + by + " is there again after closing and opening the program"); else notes.Add("a removed entry stays away");
    }
    // What stands in the lists: the first rows, cell by cell. A row in which nothing is to be read is a fault: the entry is there, but nobody can see it.
    static List<string> Cells(Item i) { try { return i.e.FindAll(TreeScope.Descendants, System.Windows.Automation.Condition.TrueCondition).Cast<AutomationElement>().Select(x => (x.Current.Name ?? "").Trim()).Where(x => x != "").ToList(); } catch (Exception) { return new List<string> { "?" }; } }
    static bool Written(Item i) { try { var l = i.e.FindAll(TreeScope.Descendants, System.Windows.Automation.Condition.TrueCondition).Cast<AutomationElement>().Select(x => x.Current.ControlType).ToList(); return !l.Contains(ControlType.Image) && l.Contains(ControlType.Text); } catch (Exception) { return false; } }          // a row of words, not of pictures or colours
    // The choices of a box that opens stay in the window's tree after it was open once: they are no rows of a list. While it is closing they hang in a window of their own.
    static bool Choice(Item i) { try { var p = TreeWalker.ControlViewWalker.GetParent(i.e); if (p == null) return false; var k = p.Current.ControlType; return k != ControlType.List && k != ControlType.DataGrid && k != ControlType.Table && k != ControlType.Group && k != ControlType.Tree; } catch (Exception) { return false; } }
    static List<Item> Lines() { return Windows().SelectMany(x => All(x)).Where(i => (i.type == "ListItem" || i.type == "DataItem") && !Choice(i)).Take(40).ToList(); }
    static void Blank(string when)
    {
        var rows = Lines(); var cells = rows.Select(Cells).ToList(); int empty = Enumerable.Range(0, rows.Count).Count(n => cells[n].Count == 0 && Written(rows[n]) && (rows[n].name.Trim() == "" || rows[n].name.Contains("KryoApp.") || rows[n].name.StartsWith("{ "))); if (empty > 0) faults.Add("BLANK: the list has " + empty + (empty == 1 ? " row" : " rows") + " in which nothing is to be read " + when);
        res["list"] = Enumerable.Range(0, rows.Count).Take(3).Select(n => cells[n].Count == 0 ? (rows[n].name.Trim() == "" ? "(an empty row)" : rows[n].name) : string.Join(" | ", cells[n])).ToList();
    }
    static readonly System.Text.RegularExpressions.Regex DAY = new System.Text.RegularExpressions.Regex(@"\b\d{4}-\d\d-\d\d\b|\b\d{1,2}[./]\d{1,2}[./]\d{2,4}\b|\b\d{1,2}\. ?\p{L}{3,}\b|\b\p{L}{3,} \d{1,2}\b(?!:)");
    static string birth = "";          // what was typed as a birthday
    static void Dates()          // a birthday stays on its day and in its month, whatever year is shown
    {
        DateTime day, d; if (birth == "" || !DateTime.TryParse(birth, CultureInfo.InvariantCulture, DateTimeStyles.None, out day) || day.Day > 28) return; var row = Lines().Select(Cells).FirstOrDefault(c => entered.Any(x => c.Any(y => y.IndexOf(x, StringComparison.OrdinalIgnoreCase) >= 0))); if (row == null) return;
        var there = row.SelectMany(x => DAY.Matches(x).Cast<System.Text.RegularExpressions.Match>().Select(m => m.Value)).Where(x => DateTime.TryParse(x, out d)).ToList(); if (there.Count > 0 && !there.Any(x => DateTime.TryParse(x, out d) && d.Month == day.Month && d.Day == day.Day)) faults.Add("DATE: " + day.ToString("d MMMM", CultureInfo.InvariantCulture) + " was entered as the birthday, but the list shows only " + string.Join(" and ", there));
    }
    const string MINUS = @"(?<![\w\d.,/-])[-\u2212]\s?\d";
    static void Order(Dictionary<string, string> first)          // the same entry with an earlier date and a smaller number, typed in afterwards: a meter never runs backwards
    {
        DateTime day; double v; if (!Match(string.Join(" ", All(Windows().First()).Select(i => i.id + " " + i.name)), @"meter|reading|z\u00e4hler|stand\b|mileage|odometer|kilometer|\bkm\b|kwh|used|usage|verbrauch")) return;
        var when = first.Where(x => DateTime.TryParseExact(x.Value.Trim(), "yyyy-MM-dd", CultureInfo.InvariantCulture, DateTimeStyles.None, out day)).ToList(); var much = first.Where(x => x.Key != "" && double.TryParse(x.Value, NumberStyles.Float, CultureInfo.InvariantCulture, out v) && v > 10).ToList(); if (when.Count != 1 || much.Count != 1 || Lines().Any(i => Cells(i).Any(c => Match(c, MINUS)))) return;
        object l; if (!spec.TryGetValue("steps", out l) || l == null) return; var steps = ((System.Collections.IEnumerable)l).Cast<object>().Select(o => ((System.Collections.IEnumerable)o).Cast<object>().Select(x => Convert.ToString(x)).ToArray()).ToList(); int had = Lines().Count;
        day = DateTime.ParseExact(when[0].Value.Trim(), "yyyy-MM-dd", CultureInfo.InvariantCulture); v = double.Parse(much[0].Value, CultureInfo.InvariantCulture);
        for (int n = 0; n < 2; n++) foreach (var q in steps)          // one far before it, one between the two
        {
            if (q.Length < 2 || q[0] == "see" || q[0] == "wait") continue; var i = Get(q[1]); if (i == null || !i.on) continue; if (q[0] == "press" || q[0] == "click") { Press(i); if (Bad("after entering an older date and pressing " + i.Say)) return; } else if (q.Length > 2 && i.type != "ComboBox") Type(i, i.id == when[0].Key ? day.AddDays(n == 0 ? -90 : -45).ToString("yyyy-MM-dd") : i.id == much[0].Key ? Math.Floor(v * (n == 0 ? 0.5 : 0.75)).ToString(CultureInfo.InvariantCulture) : q[2]);
        }
        var now = Lines(); if (now.Count < had + 2) return; var wrong = now.Select(Cells).FirstOrDefault(c => c.Any(x => Match(x, MINUS))); if (wrong != null) faults.Add("ORDER: an older date with a smaller number was entered afterwards, and now the list shows a number below zero: " + string.Join(" | ", wrong));
    }
    // A person looks behind the other tabs, too. Stays where it was found; otherwise back to where it was.
    static bool Tabs(Func<bool> there)
    {
        var tabs = Windows().Where(IsWindowEnabled).SelectMany(x => All(x)).Where(i => i.type == "TabItem" && i.on && i.name != "").ToList(); if (tabs.Count < 2) return false; var first = tabs.FirstOrDefault(i => i.value.StartsWith("True"));
        foreach (var t in tabs.Where(i => i != first)) { Press_(t); Thread.Sleep(350); if (Gone()) return false; if (there()) return true; }
        if (first != null) { Press_(first); Thread.Sleep(350); } return false;
    }
    static bool worked;          // a button pressed in the steps really changed something
    static void Steps(string key)
    {
        object l; if (!spec.TryGetValue(key, out l) || l == null) return; foreach (object o in (System.Collections.IEnumerable)l)
        {
            var q = ((System.Collections.IEnumerable)o).Cast<object>().Select(x => Convert.ToString(x)).ToArray(); if (q.Length < 2) continue; string what = q[0].ToLowerInvariant();
            if (what == "see") { Func<bool> there = () => Even(Seen()).IndexOf(Even(q[1]), StringComparison.OrdinalIgnoreCase) >= 0 || Here(q[1]) != q[1] && Even(Seen()).IndexOf(Even(Here(q[1])), StringComparison.OrdinalIgnoreCase) >= 0 || Clock(q[1]) > 0 && Seen().Split('\n').Any(x => Clock(x) > 0 && Math.Abs(Clock(x) - Clock(q[1])) <= 8); bool ok = false; for (int i = 0; i < 8 && !ok; i++) { ok = there(); if (!ok) Thread.Sleep(250); } if (!ok && !Tabs(there)) faults.Add("CHECK" + (key == "again" ? " after closing and opening it again" : "") + ": \"" + q[1] + "\" should be visible now, but it isn't. Visible is: " + string.Join(" | ", Seen().Split('\n').Select(x => x.Trim()).Where(x => x != "" && x.Length < 80 && !Match(x, "^(true|false|on|off|minimize|maximize|close|system.*)$")).Distinct().Take(30)) + ". In the boxes: " + Boxes()); else notes.Add("seen: " + q[1]); continue; }
            if (what == "wait") { double s; double.TryParse(q[1], NumberStyles.Any, CultureInfo.InvariantCulture, out s); Thread.Sleep((int)(Math.Min(8, s) * 1000)); continue; }
            var it = Get(q[1]); if (it != null && !it.on && it.id != "" && Tell("show " + it.id) == "yes") { Thread.Sleep(150); it = Get(q[1]) ?? it; }
            if (it == null && Tabs(() => Get(q[1]) != null)) it = Get(q[1]); if (it == null) { faults.Add("CHECK: there is nothing called \"" + q[1] + "\" in the window"); continue; }
            if (q.Length > 2 && (it.type == "ComboBox" || it.type == "List" || it.type == "Tab"))
            {
                string no = Choose(it, q[2]); if (no == "") used.Add(it.id); if (no != "") notes.Add("could not choose \"" + q[2] + "\" in " + it.Say + ", " + no);       // the step can't be done, that is no fault of the program
                if (Bad("after choosing \"" + q[2] + "\" in " + it.Say)) return; continue;
            }
            if (what == "press" || what == "click" || what == "select") { if (!it.on) { faults.Add("CHECK: " + it.Say + " can't be pressed, it is switched off or outside the window"); continue; } var old = worked ? null : Now(); Press(it); if (Bad("after pressing " + it.Say)) return; pressed.Add(it.id + "|" + it.name); used.Add(it.id != "" ? it.id : it.name); if (Match(Match(it.name, @"\w\w|\+") ? it.name : System.Text.RegularExpressions.Regex.Replace(it.id, "(?<=[a-z])(?=[A-Z])", " "), ADDS)) adds = true; if (!worked) worked = Else(old) || Later(old); }
            else if (q.Length > 2) { if (Match(q[2], @"^([a-z]:\\|\\\\|%)")) { q[2] = Path.Combine(dir, "sample folder"); Directory.CreateDirectory(q[2]); foreach (string n in new[] { "holiday 1.jpg", "holiday 2.jpg", "Shopping list.txt" }) if (!Directory.EnumerateFiles(q[2]).Skip(2).Any()) File.WriteAllText(Path.Combine(q[2], n), "sample"); }       // a made-up path becomes the sample folder
                typed[it.id] = q[2]; if (Match(it.id + " " + it.name, "birth|born|geburt|cumplea|naissance|compleanno")) birth = q[2]; if (!Type(it, q[2])) notes.Add("could not type into " + it.Say); if (Bad("after typing into " + it.Say)) return; }
        }
    }
    static bool Fresh(Item i) { if (Match(i.id + " " + i.name, @"\b(month|monat)|(Month|Monat)(Box|Combo|Picker)?$")) pressed.Clear(); return true; }          // another month: the buttons of the steps once more
    static string last = ""; static bool Half() { return Clocks().Any(x => x > 1740 && x <= 1800); }          // half an hour on the clock
    static bool cents, before1050, ninety; const string FIFTY = @"(?<![\d.,])1[.,\u00a0]?050(?!\d)";
    static readonly List<string> quiet = new List<string>();
    static void Again()          // a button that did nothing gets a second chance in another state: boxes filled, something running, something chosen
    {
        foreach (string k in quiet.Take(6))
        {
            foreach (var i in Windows().Where(IsWindowEnabled).SelectMany(x => All(x)).Where(x => x.type == "Edit" && x.on && x.value == "" && x.id != "PART_EditableTextBox").Take(6)) Type(i, Match(i.id + " " + i.name, "num|count|amount|min|sec|hour|age|price|size|value|step") ? "5" : "Sample text");
            var li = Windows().Where(IsWindowEnabled).SelectMany(x => All(x)).FirstOrDefault(i => i.type == "ListItem" && i.on); if (li != null) Press(li);
            if (Bad("after filling the boxes again")) return; bool did = false;
            for (int go = 0; go < 2 && !did; go++)
            {
                if (go == 1) { var s = Windows().Where(IsWindowEnabled).SelectMany(x => All(x)).FirstOrDefault(i => i.type == "Button" && i.on && i.id != k && i.name != k && Match(i.id + " " + i.name, "start|play|resume|weiter|add|new|save|\u25b6")); if (s == null) break; Press(s); if (Bad("after pressing " + s.Say)) return; moving = Moves(); }
                var b = Get(k); if (b == null || !b.on) { did = true; break; } var old = Before(); Press(b); if (Bad("after pressing " + b.Say)) return; did = Did(old, 700, k); if (did) used.Add(k);
            }
            if (!did) faults.Add("NOTHING: pressing \"" + k + "\" changed nothing that can be seen, tried in several states. Visible is: " + string.Join(" | ", Seen().Split('\n').Select(x => x.Trim()).Where(x => x != "" && x.Length < 80).Distinct().Take(30)) + ". In the boxes: " + Boxes());
        }
    }
    static readonly HashSet<string> pressed = new HashSet<string>();
    static bool Match(string s, string list) { return System.Text.RegularExpressions.Regex.IsMatch(s, list, System.Text.RegularExpressions.RegexOptions.IgnoreCase); }

    static readonly Stopwatch clock = Stopwatch.StartNew(); static string marks = ""; static void Mark(string s) { marks += s + " " + clock.ElapsedMilliseconds + "; "; res["times"] = marks; }
    static void Keep()          // a copy of what the program has saved up to now
    {
        object to; string from = Path.Combine(dir, "AppData"); if (!spec.TryGetValue("kept", out to) || !Directory.Exists(from)) return;
        foreach (string f in Directory.EnumerateFiles(from, "*", SearchOption.AllDirectories).ToList()) { string p = Path.Combine((string)to, f.Substring(from.Length + 1)); Directory.CreateDirectory(Path.GetDirectoryName(p)); File.Copy(f, p, true); }
    }
    static Item Entry(string text, int skip = 0)          // the line of a list in which these words stand
    {
        foreach (var i in Windows().Where(IsWindowEnabled).SelectMany(x => All(x)).Where(x => x.type == "ListItem" || x.type == "DataItem" || x.type == "TreeItem"))
            try { if (i.name.IndexOf(text, StringComparison.OrdinalIgnoreCase) >= 0 || i.e.FindAll(TreeScope.Descendants, System.Windows.Automation.Condition.TrueCondition).Cast<AutomationElement>().Any(x => (x.Current.Name ?? "").IndexOf(text, StringComparison.OrdinalIgnoreCase) >= 0)) { if (skip-- <= 0) return i; } } catch (ElementNotAvailableException) { }
        return null;
    }
    static void Older()          // the program begins with entries another version saved: are they there, and does every button still do something with them?
    {
        var moved = new Dictionary<string, object>(); res["moved"] = moved; var stood = new Dictionary<string, string[]>(); var find = ((System.Collections.IEnumerable)spec["find"]).Cast<object>().Select(x => Convert.ToString(x)).ToList(); if (!Open(" with the entries saved before")) return;
        foreach (string s in find) { bool ok = false; for (int i = 0; i < 8 && !ok; i++) { ok = Even(Seen()).IndexOf(Even(s), StringComparison.OrdinalIgnoreCase) >= 0; if (!ok) Thread.Sleep(250); } if (!ok && !Tabs(() => Even(Seen()).IndexOf(Even(s), StringComparison.OrdinalIgnoreCase) >= 0)) faults.Add("OLD: \"" + s + "\", saved by the version before, is not there any more"); }
        Picture("picture1.png"); if (faults.Count > 0) return; string one = find.FirstOrDefault(s => Entry(s) != null);
        if (one != null) foreach (var b in All(Windows()[0]).Where(i => i.type == "Button" && i.on && !Match(i.id + " " + i.name, @"\b(send|e-?mail|print|upload|exit|quit|close|minimi[sz]e|maximi[sz]e|restore|add|new|remove|delete|clear|reset|import|export|open|l\u00f6sch\w*|entfern\w*|borrar|eliminar|supprimer)\b|Remove|Delete|Clear|Reset|^Add|PART_")).Take(8).ToList())
            {
                var e = Entry(one); if (e == null) break; Press(e); if (Bad("after choosing an entry saved before")) return; var n = Get(b.id != "" ? b.id : b.name); if (n == null || !n.on) continue;
                string old = State(); int windows = Windows().Count; Press(n); if (Bad("after choosing an entry saved before and pressing " + n.Say)) return; string now = State(); if (now == old) { Thread.Sleep(900); now = State(); }
                moved[n.name != "" ? n.name : n.id] = now != old; if (now == old) stood[n.name != "" ? n.name : n.id] = Seen().Split('\n'); if (Windows().Count > windows) { var top = Windows().FirstOrDefault(IsWindowEnabled); if (top != IntPtr.Zero) PostMessageW(top, 0x10, IntPtr.Zero, IntPtr.Zero); Thread.Sleep(400); } if (Windows().Count == 0) return;
            }
        int k = faults.Count; Steps("steps"); var fresh = new Dictionary<string, object>(); res["fresh"] = fresh;
        if (one != null && !Gone()) foreach (string s in moved.Where(m => !(bool)m.Value).Select(m => m.Key).ToList())          // did nothing with an old entry: and with the new one, wherever it stands in the list?
            for (int i = 0; i < 6 && !fresh.ContainsKey(s) && !Gone(); i++)
            {
                var e = Entry(one, i); if (e == null) break; Press(e); var n = Get(s); if (n == null || !n.on) continue;
                string old = State(); var was = Seen().Split('\n'); Press(n); string now = State(); if (now == old) { Thread.Sleep(500); now = State(); } if (now == old) continue; var said = Seen().Split('\n').Except(was).Where(x => x.Trim() != "").ToList(); if (said.Count > 0 && said.All(stood[s].Contains)) break; fresh[s] = true;
            }
        if (faults.Count > k) faults.RemoveRange(k, faults.Count - k); if (!Gone()) Close(); Keep();
    }
    // What was typed in and is kept has to be seen somewhere afterwards: in the window, or as soon as its entry is chosen.
    static bool Shown(string t)
    {
        string all = Even(Seen()); double v; DateTime day;          // DAYS: a kept day is 2026-01-15, the window writes it as this PC does. Only the whole date counts, never a part of it.
        if (DateTime.TryParseExact(t, "yyyy-MM-dd", CultureInfo.InvariantCulture, DateTimeStyles.None, out day)) return new[] { t, day.ToString("d"), day.ToString("D"), day.ToString("d MMM yyyy"), day.ToString("MMM d, yyyy"), day.ToString("dd.MM.yyyy") }.Distinct().Any(x => Match(all, @"(?<![\d./-])" + System.Text.RegularExpressions.Regex.Escape(Even(x)) + @"(?!\d)"));
        if (Match(t, @"^\d{1,2}:\d\d$") && DateTime.TryParseExact(t, "H:mm", CultureInfo.InvariantCulture, DateTimeStyles.None, out day)) return new[] { t, day.ToString("t"), day.ToString("h:mm tt", CultureInfo.InvariantCulture) }.Distinct().Any(x => Match(all, @"(?<![\d:])" + System.Text.RegularExpressions.Regex.Escape(Even(x)) + @"(?!\d)"));          // 13:45 is written 1:45 PM on many PCs
        string w = System.Text.RegularExpressions.Regex.Escape(Even(t)); if (!double.TryParse(t, NumberStyles.Float, CultureInfo.InvariantCulture, out v)) return all.IndexOf(Even(t), StringComparison.OrdinalIgnoreCase) >= 0;
        return new[] { t, v.ToString("#,0.##"), v.ToString("0.##"), v.ToString("0.00"), v.ToString("#,0.00") }.Distinct().Any(x => Match(all, @"(?<![\d.,])" + System.Text.RegularExpressions.Regex.Escape(x) + @"(?!\d)"));
    }
    // The same words with dates and money as this PC writes them: "2026-12-24" and "$12.50" were written by somebody who didn't know where it would run.
    static string Here(string s)
    {
        DateTime d; double v; s = System.Text.RegularExpressions.Regex.Replace(s, @"\b\d{4}-\d\d-\d\d\b|\b\d{1,2}/\d{1,2}/\d{4}\b", m => DateTime.TryParse(m.Value, CultureInfo.InvariantCulture, DateTimeStyles.None, out d) ? d.ToString("d") : m.Value);
        return System.Text.RegularExpressions.Regex.Replace(s, @"[$\u20ac\u00a3] ?(\d[\d,]*(?:\.\d+)?)(?!\d)", m => double.TryParse(m.Groups[1].Value, NumberStyles.Number, CultureInfo.InvariantCulture, out v) ? v.ToString("C") : m.Value);
    }
    static readonly List<string> entered = new List<string>();
    static bool Has(Item i) { try { string s = i.name + "\n" + string.Join("\n", i.e.FindAll(TreeScope.Descendants, System.Windows.Automation.Condition.TrueCondition).Cast<AutomationElement>().Select(x => x.Current.Name ?? "")); return entered.Any(x => s.IndexOf(x, StringComparison.OrdinalIgnoreCase) >= 0); } catch (Exception) { return false; } }
    static void Hidden(Dictionary<string, string> had)
    {
        string kept = ""; string from = Path.Combine(dir, "AppData"); if (!Directory.Exists(from)) return; foreach (string f in Directory.EnumerateFiles(from, "*.json", SearchOption.AllDirectories).Where(f => !Match(Path.GetFileName(f), @"^(window|look)\.json$"))) try { kept += File.ReadAllText(f, Encoding.UTF8) + "\n"; } catch (IOException) { }
        var gone = had.Where(x => x.Key != "" && x.Value.Trim().Length > 0 && !Match(x.Key, "pass|pin|secret|search|find|filter") && !(Match(x.Value.Trim(), @"^[\d.,]+$") && Match(x.Key, "rat|star|score|min|hour|dur|time|len")) && Match(kept, "[:\\[,]\\s*\"?" + System.Text.RegularExpressions.Regex.Escape(x.Value.Trim().Replace("\\", "\\\\").Replace("\"", "\\\"")) + "\"?\\s*[,}\\]]") && !Shown(x.Value.Trim())).ToList(); if (gone.Count == 0) return;
        var all = Windows().Where(IsWindowEnabled).SelectMany(x => All(x)).ToList(); var first = Enumerable.Range(0, all.Count).Where(n => all[n].type == "List").Select(n => all.Skip(n + 1).FirstOrDefault(i => i.type == "ListItem" && i.on)); var mine = all.Where(i => i.type == "ListItem" && i.on && Has(i));
        foreach (var li in mine.Take(1).Concat(first).Where(i => i != null).Distinct().Take(5).ToList()) { Press(li); if (Bad("after choosing an entry")) return; Thread.Sleep(200); gone = gone.Where(x => !Shown(x.Value.Trim())).ToList(); if (gone.Count == 0) return; }
        foreach (var x in gone) faults.Add("HIDDEN: what is typed into " + x.Key + " (\"" + x.Value + "\") is kept, but it can't be seen anywhere afterwards, neither in the list nor when its entry is chosen");
    }
    // The round trip: does exactly the steps it is given and writes down after each one what is in the boxes, the lists, the texts and the saved files. It judges nothing, trip.py does.
    static string Kept() { string from = Path.Combine(dir, "AppData"); return !Directory.Exists(from) ? "" : string.Join("\n", Directory.EnumerateFiles(from, "*.json", SearchOption.AllDirectories).Where(f => !Match(Path.GetFileName(f), @"^(window|look)\.json$")).OrderBy(f => f).Select(f => { try { return File.ReadAllText(f, Encoding.UTF8); } catch (IOException) { return ""; } })); }
    static Dictionary<string, object> Shot(string name)
    {
        var o = new Dictionary<string, object>(); o["as"] = name; o["ok"] = !Gone(); string e = NewErrors(); if (e != null) o["errors"] = e; var all = Gone() ? new List<Item>() : Windows().SelectMany(w => All(w)).ToList(); var rows = all.Where(i => i.type == "ListItem" && !Choice(i)).Take(40).ToList();
        var boxes = new Dictionary<string, object>(); foreach (var i in all) if (i.id != "" && (i.type == "Edit" || i.type == "ComboBox" || i.type == "Custom" && i.value != "") && !boxes.ContainsKey(i.id)) boxes[i.id] = i.type == "Edit" ? i.value : Chosen(i); o["boxes"] = boxes;
        o["rows"] = rows.Select(Cells).ToList(); o["texts"] = all.Where(i => i.type == "Text" && i.name.Trim() != "" && !rows.Any(r => !i.r.IsEmpty && r.r.Contains(i.r))).Select(i => i.name).Take(120).ToList(); o["files"] = Files().ToList(); var saved = new Dictionary<string, object>(); string from = Path.Combine(dir, "AppData");
        if (Directory.Exists(from)) foreach (string f in Directory.EnumerateFiles(from, "*.json", SearchOption.AllDirectories).Where(f => !Match(Path.GetFileName(f), @"^(window|look)\.json$"))) try { saved[Path.GetFileName(f)] = File.ReadAllText(f, Encoding.UTF8); } catch (IOException) { } o["saved"] = saved; return o;
    }
    static Item Find(string key) { var i = Get(key); if (i != null && !i.on && i.id != "" && Tell("show " + i.id) == "yes") { Thread.Sleep(150); i = Get(key) ?? i; } return i; }
    static List<string> Entries(Item i) { string s = Choose(i, "\u0001"); return s.StartsWith("it has: ") ? s.Substring(8).Split(new[] { " | " }, StringSplitOptions.RemoveEmptyEntries).ToList() : new List<string>(); }
    static void Fill(object list, Dictionary<string, object> picked)          // [[box, value]...]; "#1|words" = the entry with this number in the list, or these words where there is none and one may type
    {
        foreach (object o in (System.Collections.IEnumerable)list)
        {
            var q = ((System.Collections.IEnumerable)o).Cast<object>().Select(x => Convert.ToString(x)).ToArray(); var i = Find(q[0]); if (i == null) continue; string v = q[1]; var m = System.Text.RegularExpressions.Regex.Match(v, @"^#(\d+)(?:\|(.*))?$");
            if (m.Success) { var l = Entries(i); if (l.Count > 0) { v = l[int.Parse(m.Groups[1].Value) % l.Count]; if (Choose(i, v) == "") picked[q[0]] = v; continue; } if (!m.Groups[2].Success) continue; v = m.Groups[2].Value; picked[q[0]] = v; }
            Type(i, v);
        }
    }
    static void Trip()
    {
        var shots = new List<object>(); res["trip"] = shots; if (!Open("")) { faults.Clear(); return; }
        foreach (object o in (System.Collections.IEnumerable)spec["trip"])
        {
            if (clock.ElapsedMilliseconds > 140000) break; var s = (Dictionary<string, object>)o; string what = (string)s["do"], name = (string)s["as"]; var more = new Dictionary<string, object>(); var picked = new Dictionary<string, object>(); more["picked"] = picked; bool ok = true;
            if (what == "look") { var c = new Dictionary<string, object>(); if (s.ContainsKey("choices")) foreach (object k in (System.Collections.IEnumerable)s["choices"]) { var i = Find(Convert.ToString(k)); if (i != null) c[Convert.ToString(k)] = Entries(i); } more["choices"] = c; }
            else if (what == "fill") Fill(s["fill"], picked);
            else if (what == "press") { var i = Find((string)s["key"]); ok = i != null && i.on; if (ok) { Press_(i); Thread.Sleep(350); } }
            else if (what == "add")
            {
                more["took"] = null; int n = 0; foreach (object t in (System.Collections.IEnumerable)s["tries"])
                {
                    picked.Clear(); Fill(t, picked); string old = Kept(); int had = Lines().Count; var i = Find((string)s["key"]); if (i == null || !i.on) { ok = false; break; } Press_(i); bool did = false;
                    for (int k = 0; k < 6 && !did && !Gone(); k++) { Thread.Sleep(150); did = Kept() != old || Lines().Count != had; } if (did) { more["took"] = n; break; } if (Gone()) break; n++;
                }
            }
            else if (what == "row")
            {
                var words = s["text"] is string ? new List<string> { (string)s["text"] } : ((System.Collections.IEnumerable)s["text"]).Cast<object>().Select(x => Convert.ToString(x)).ToList(); var hit = Lines().FirstOrDefault(r => Cells(r).Concat(new[] { r.name }).Any(c => words.Any(w => Match(c, @"(?<![\d.,/-])" + System.Text.RegularExpressions.Regex.Escape(w) + @"(?![\d/]|[.,-]\d)"))));
                ok = hit != null; if (ok) { Press_(hit); Thread.Sleep(200); }
            }
            else if (what == "sort") { var h = Windows().SelectMany(w => All(w)).FirstOrDefault(i => i.type == "HeaderItem" && i.on && i.r.Width > 8 && i.name.Trim() != ""); ok = h != null; if (ok) { Press_(h); Thread.Sleep(250); } }
            else if (what == "reopen") { if (!Gone()) Close(); ok = Open(" again"); }
            else if (what == "put") { var had = Files(); string f = Lines().SelectMany(r => Cells(r)).LastOrDefault(c => Match(c, @"^[^\\/:*?""<>|]{1,80}\.(jpe?g|png|txt)$") && !had.Contains(c)); more["put"] = f; if (f != null) File.WriteAllText(Path.Combine(dir, "sample folder", f), "another one"); }
            var shot = Shot(name); foreach (var x in more) shot[x.Key] = x.Value; if (!ok) shot["ok"] = false; shots.Add(shot); if (Gone()) break;
        }
        faults.Clear(); if (!Gone()) Close(); faults.Clear(); Mark("trip");          // what went wrong here stands in the notes of each step
    }
    static void Inside(string desk)
    {
        desktop = desk; if (spec.ContainsKey("find")) { Older(); return; } if (spec.ContainsKey("trip")) { Trip(); return; } if (!Open("")) return; var w = Windows()[0]; Mark("open"); res["title"] = Title(w); Picture("picture1.png"); var first = All(w); res["controls"] = first.Where(i => i.type != "Text" || i.name.Length < 60).Take(80).Select(i => i.type + " " + i.id + " " + i.name).ToList();
        
        Whole("right after opening", "cut"); res["before"] = string.Join(" | ", Seen().Split('\n').Select(x => x.Trim()).Where(x => x != "" && x.Length < 80 && !Match(x, "^(true|false|on|off|minimize|maximize|close|system.*)$")).Distinct().Take(30)); Mark("list"); Steps("steps"); if (Gone()) return; Blank("after the first steps"); res["now"] = string.Join(" | ", Seen().Split('\n').Select(x => x.Trim()).Where(x => x != "" && x.Length < 80 && !Match(x, "^(true|false|on|off|minimize|maximize|close|system.*)$")).Distinct().Take(60)); Whole("after the first steps", "cut"); Speed(); Picture("picture2.png");
        // what was kept is looked at before the buttons are tried: one of them may delete it
        Mark("steps"); entered.AddRange(typed.Values.Select(x => x.Trim()).Where(x => x.Length > 2)); Dates(); var first_ = new Dictionary<string, string>(typed); object ag; string lost = (!spec.TryGetValue("again", out ag) || ag == null || !((System.Collections.IEnumerable)ag).Cast<object>().Any()) && Rows() > 0 ? entered.FirstOrDefault(x => Windows().SelectMany(y => All(y)).Any(i => i.type == "ListItem" && Has(i, x) && !Choice(i) && !Files().Any(f => Has(i, f)))) : null;          // nobody said what has to stay: what stood in the list
        var had = typed.Where(x => !Shown(x.Value.Trim())).ToDictionary(x => x.Key, x => x.Value); if (!Close()) return; Keep(); Mark("closed"); typed.Clear(); if (!Open(" the second time")) return; Steps("again"); if (Gone()) return; Picture("picture3.png"); Hidden(had); if (Gone()) return; kept = entered.Count > 0 && Rows() > 0; if (kept) res["rows"] = true; else if (lost != null && Windows().SelectMany(x => All(x)).Count(i => i.type == "ListItem") < 6) faults.Add("CHECK after closing and opening it again: \"" + lost + "\" from the list should be visible now, but it isn't. Visible is: " + string.Join(" | ", Seen().Split('\n').Select(x => x.Trim()).Where(x => x != "" && x.Length < 80).Distinct().Take(30)) + ". In the boxes: " + Boxes()); Mark("again");
        Order(first_); if (Gone()) return;
        // now every button once, with something typed in
        int did = 0, sum = 0; foreach (var i in All(Windows().FirstOrDefault()).Where(x => x.type == "Edit" && x.on && x.value == "" && x.id != "PART_EditableTextBox").Take(12)) { bool num = Match(i.id + " " + i.name, "num|count|amount|min|sec|hour|age|price|size|width|height|start|step|digit|percent|rate"); string w0 = i.id + " " + i.name; bool cash = Match(w0, @"price|cost|money|euro|paid|spent|spend|bill|fee|income|expens|salary|wage|budget|betrag|preis|geld|einnahm|ausgab|lohn|kosten|[$\u20ac\u00a3]") && !Match(w0, "name|note|date|numb|notiz|datum"), mins = Match(w0, @"min(ute)?s?\b|Minutes?Box|Min(Box|Input)|custom|dauer|duration") && !Match(w0, "minimum|note|name");
            if (cash) { pressed.Clear(); cents = true; before1050 = Match(Seen(), FIFTY); } if (mins) ninety = !Half(); Type(i, cash ? "10,50" : mins ? "90" : Match(w0, @"\b(day|tag)(box|input)?\b|DayBox|TagBox") && !Match(w0, "days|every") ? "31" : Match(w0, @"\b(month|monat)(box|input)?\b|MonthBox|MonatBox") && !Match(w0, "months|every") ? "4" : num ? "5" : "Sample text"); if (Bad("after typing into " + i.Say)) return; }
        foreach (var i in All(Windows().FirstOrDefault()).Where(x => x.type == "ComboBox" && x.on && x.id != "" && !used.Contains(x.id)).Take(6)) { if (Match(i.id + " " + i.name, @"\b(day|tag)(?!s|e|time)|(?-i:Day|Tag)(?!s|e|time)") && Choose(i, "31") == "") { used.Add(i.id); continue; } string there = Choose(i, "?!?"); if (there.StartsWith("it has: ") && there.Length > 9 && Choose(i, Match(i.id + " " + i.name, @"\b(month|monat)|(Month|Monat)(Box|Combo|Picker)?$") && there.Split('|').Length == 12 ? there.Substring(8).Split(new[] { " | " }, StringSplitOptions.None)[3] : there.Substring(8).Split(new[] { " | " }, StringSplitOptions.None).Last()) == "" && Fresh(i))          /* the last day and the fourth month: 31 April */ used.Add(i.id); if (Bad("after choosing the last one in " + i.Say)) return; }
        foreach (var i in All(Windows().FirstOrDefault()).Where(x => x.type != "Edit" && x.on && Class(x) == "DatePicker").Take(3)) { Type(i, "2024-02-29"); if (Bad("after choosing 29 February in " + i.Say)) return; pressed.Clear(); }          // the buttons of the steps once more, now with that date
        for (int n = 0; n < 25; n++)
        {
            if (cents && !before1050 && Match(Seen(), FIFTY) && !Windows().SelectMany(x => All(x)).Any(i => i.type == "Edit" && Match(i.value, @"^\s*100\s*$"))) { faults.Add("TIMES: 10,50 was typed in and it became 1050"); cents = false; } if (ninety && Half() && !Match(last, @"30|half|halb|break|pause|long|short")) { faults.Add("SHORT: 90 minutes were typed in, but the clock shows " + Windows().SelectMany(x => All(x)).Select(i => i.name).FirstOrDefault(x => Clock(x) > 1740 && Clock(x) <= 1800)); ninety = false; }
            var b = Windows().Where(IsWindowEnabled).SelectMany(x => All(x)).OrderBy(i => Match(i.id + " " + i.name, AWAY + "|clear|reset|leeren") ? 1 : 0).FirstOrDefault(i => (i.type == "Button" || i.type == "CheckBox" || i.type == "RadioButton" || i.type == "TabItem" || i.type == "MenuItem") && i.on && i.id != "PART_HeaderGripper" && !pressed.Contains(i.id + "|" + i.name) && !Match(i.id + " " + i.name, @"\b(send|e-?mail|print|upload|shut ?down|restart|exit|quit|close|minimi[sz]e|maximi[sz]e|restore|system)\b") && !Match(i.id, "^(Exit|Quit|Close|Print|Send|Minimize|Maximize|PageUp|PageDown|LineUp|LineDown|DecreaseLarge|IncreaseLarge)")); if (b == null) break;
            pressed.Add(b.id + "|" + b.name); last = b.id + " " + b.name; var old = Before(); int windows = Windows().Count; Mark(b.type + " " + b.Say); if (!Press(b)) continue; Mark("-"); if (Bad("after pressing " + b.Say)) return; if (b.type == "Button") sum++; if (Did(old, 900, b.id + " " + b.name)) { used.Add(b.id != "" ? b.id : b.name); if (b.type == "Button") did++; } else if (b.type == "Button") quiet.Add(b.id != "" ? b.id : b.name);
            var ws = Windows(); if (ws.Count > windows && b.type != "MenuItem") { Picture("window" + n + ".png"); var top = ws.FirstOrDefault(IsWindowEnabled); var c = All(top).FirstOrDefault(i => i.type == "Button" && Match(i.name, "cancel|close|^no$|ok|save|done")); if (c != null) { pressed.Add(c.id + "|" + c.name); Press(c); if (Bad("after pressing " + c.Say)) return; } if (Windows().Count > windows) { PostMessageW(top, 0x10, IntPtr.Zero, IntPtr.Zero); Thread.Sleep(400); } }
            if (Windows().Count == 0) { faults.Add("GONE: the window disappeared after pressing " + b.Say); return; }
        }
        if (!timed && Clocks().Any(x => x >= 0)) { var go = Windows().Where(IsWindowEnabled).SelectMany(x => All(x)).FirstOrDefault(i => i.type == "Button" && i.on && Match(i.id + " " + i.name, "start|resume|weiter|\u25b6|empezar|iniciar|d\u00e9marrer|avvia")); if (go != null) { Press(go); if (Bad("after pressing " + go.Say)) return; Speed(); } }
        bool dead = sum > 0 && did == 0 && !worked; if (dead && quiet.Count > 0) { } else Again(); if (Gone()) return;
        if (Windows().Count == 1) { Whole("after pressing the buttons", "cut"); Whole("in a small window", "small"); }
        res["pressed"] = sum; res["worked"] = did; if (dead) faults.Add("DEAD: none of the buttons does anything that can be seen"); if (sum == 0 && pressed.Count == 0 && first.All(i => i.type == "Text" || i.type == "Image")) faults.Add("EMPTY: there is nothing in the window to press or type into");
        res["used"] = used.ToList(); res["said"] = Lines("said.txt").Take(20).ToList(); Mark("buttons"); if (Close() && kept) { Back(); if (!Gone()) Close(); } Mark("end");
    }

    static int Icon(string text, string colour, string file)
    {
        var c = (Color)ColorConverter.ConvertFromString(colour); var light = Color.FromRgb((byte)Math.Min(255, c.R + 50), (byte)Math.Min(255, c.G + 50), (byte)Math.Min(255, c.B + 50)); var pngs = new List<byte[]>(); var sizes = new[] { 256, 64, 48, 32, 16 };
        foreach (int s in sizes)
        {
            var v = new DrawingVisual(); using (var d = v.RenderOpen()) { d.DrawRoundedRectangle(new LinearGradientBrush(light, c, 60), null, new Rect(s * .04, s * .04, s * .92, s * .92), s * .22, s * .22); var t = new FormattedText(text, CultureInfo.InvariantCulture, FlowDirection.LeftToRight, new Typeface(new FontFamily("Segoe UI Emoji, Segoe UI Symbol, Segoe UI"), FontStyles.Normal, FontWeights.SemiBold, FontStretches.Normal), s * .54, Brushes.White); var g = t.BuildGeometry(new Point(0, 0)); var b = g.Bounds; if (!b.IsEmpty) { d.PushTransform(new TranslateTransform(s / 2.0 - b.X - b.Width / 2, s / 2.0 - b.Y - b.Height / 2)); d.DrawGeometry(Brushes.White, null, g); d.Pop(); } }
            var bmp = new RenderTargetBitmap(s, s, 96, 96, PixelFormats.Pbgra32); bmp.Render(v); var e = new PngBitmapEncoder(); e.Frames.Add(BitmapFrame.Create(bmp)); using (var m = new MemoryStream()) { e.Save(m); pngs.Add(m.ToArray()); }
        }
        using (var w = new BinaryWriter(File.Create(file))) { w.Write((short)0); w.Write((short)1); w.Write((short)sizes.Length); int at = 6 + 16 * sizes.Length; for (int i = 0; i < sizes.Length; i++) { w.Write((byte)(sizes[i] == 256 ? 0 : sizes[i])); w.Write((byte)(sizes[i] == 256 ? 0 : sizes[i])); w.Write((short)0); w.Write((short)1); w.Write((short)32); w.Write(pngs[i].Length); w.Write(at); at += pngs[i].Length; } foreach (var p in pngs) w.Write(p); } return 0;
    }
}
