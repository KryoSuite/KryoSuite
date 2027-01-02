// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// The window over Core.cs: puts what is typed into the core and shows what comes out of it. It reckons, sorts and keeps nothing itself. C# 5, .NET Framework 4. The names of the controls are made in core_form.py.
using System; using System.Collections.Generic; using System.Globalization; using System.IO; using System.Linq; using System.Text; using System.Web.Script.Serialization; using System.Windows; using System.Windows.Controls; using System.Windows.Controls.Primitives; using System.Windows.Data; using System.Windows.Input; using System.Windows.Media; using System.Windows.Threading;

namespace KryoApp
{
    /// Keeps the lists where every program keeps its things.
    public class StoreKeep : IKeep
    {
        public List<Dictionary<string, string>> Load(string key) { return Store.Load(key, new List<Dictionary<string, string>>()); }
        public void Save(string key, List<Dictionary<string, string>> rows) { Store.Save(key, rows); }
    }

    /// One row as the table shows it.
    public class Line { public string Id { get; set; } public string[] T { get; set; } public bool[] B { get; set; } public bool Late { get; set; } public override string ToString() { return T.Length > 0 ? T[0] : ""; } }
    /// One thing to choose: what is kept, and the word for it.
    public class Pick { public string Id, Word; public override string ToString() { return Word; } }

    public class CoreWindow
    {
        public readonly Window W; public readonly Book Book; public readonly Desc D; readonly List<ListArea> lists = new List<ListArea>(); DateTime day = DateTime.Today;
        public static CoreWindow Start(Window w, string json) { return new CoreWindow(w, new Desc(new JavaScriptSerializer { MaxJsonLength = int.MaxValue }.DeserializeObject(json))); }
        internal static string Big(string id) { return string.Concat(id.Split('_').Where(x => x != "").Select(x => char.ToUpperInvariant(x[0]) + x.Substring(1))); }
        internal T Get<T>(string name) where T : class { return W.FindName(name) as T; }

        CoreWindow(Window w, Desc d)
        {
            W = w; D = d; Lang.De = d.Text("language") == "de"; Kinds.MoneySign = d.Text("money"); Book = new Book(d, new StoreKeep(), () => DateTime.Now);
            foreach (var p in d.Parts("parts")) switch (p.Text("part")) { case "once": Once(); break; case "list": lists.Add(new ListArea(this, Book.Get(p.Text("id")))); break; case "reckoner": Reckon(new Reckoner(p, Book)); break; case "timer": Clock(p); break; case "rename": Rename(p.Yes("pictures")); break; }
            Everything(); var t = new DispatcherTimer { Interval = TimeSpan.FromSeconds(30) }; t.Tick += (s, e) => { if (DateTime.Today == day) return; day = DateTime.Today; foreach (var l in lists) l.NewDay(); Everything(); }; t.Start(); w.Activated += (s, e) => { if (DateTime.Today != day) { day = DateTime.Today; foreach (var l in lists) l.NewDay(); Everything(); } };          // it may stay open over midnight
        }
        /// After every change: one list can show what another one holds.
        public void Everything() { foreach (var l in lists) l.Show(); }
        /// Does it and says when it couldn't be kept.
        internal bool Safely(Action a, Action<string> say) { try { a(); return true; } catch (Exception e) { say(Lang.T("It could not be saved: {0}", e.Message)); return false; } }

        // ---- the boxes
        internal static string Name(string area, Field f) { return Big(area) + Big(f.Id) + (f.Kind == "date" ? "Date" : f.Kind == "yesno" ? "Check" : f.Kind == "stars" || f.Kind == "choice" || f.Kind == "pick" ? "Choice" : "Box"); }
        internal List<Pick> Choices(Field f)
        {
            var o = new List<Pick>(); if (!f.Must) o.Add(new Pick { Id = "", Word = "\u2013" });
            if (f.Kind == "stars") for (int i = 1; i <= 5; i++) o.Add(new Pick { Id = i.ToString(CultureInfo.InvariantCulture), Word = Kinds.Show("stars", (decimal)i) }); else if (f.Kind == "choice") o.AddRange(f.Choices.Select(c => new Pick { Id = c, Word = c }));
            else { var s = Book.Get(f.From); o.AddRange(Book.View(s).Select(r => new Pick { Id = r.Id, Word = Book.NameOf(s, r) })); } return o;
        }
        /// What stands in the box now, the way Core.Read takes it.
        internal string Typed(string area, Field f)
        {
            string n = Name(area, f); var t = Get<TextBox>(n); if (t != null) return t.Text; var c = Get<CheckBox>(n); if (c != null) return c.IsChecked == true ? "yes" : "no";
            var b = Get<ComboBox>(n); if (b != null) { var p = b.SelectedItem as Pick; return p == null ? "" : p.Id; }
            var d = Get<DatePicker>(n); if (d == null) return ""; string w = Raw(d); DateTime x; if (w != "" && !DateTime.TryParse(w, CultureInfo.CurrentCulture, DateTimeStyles.None, out x)) return w; return d.SelectedDate.HasValue && w == "" || w != "" && d.SelectedDate.HasValue && DateTime.TryParse(w, CultureInfo.CurrentCulture, DateTimeStyles.None, out x) && x.Date == d.SelectedDate.Value.Date ? d.SelectedDate.Value.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture) : w;
        }
        /// The letters in a date box, also while Windows hasn't taken them over yet: it would throw away what is no date without a word.
        static string Raw(DatePicker d) { var t = d.Template == null ? null : d.Template.FindName("PART_TextBox", d) as TextBox; string s = t != null && t.IsKeyboardFocusWithin ? t.Text : d.Tag as string ?? d.Text; return (s ?? "").Trim(); }
        internal void Put(string area, Field f, string v)
        {
            string n = Name(area, f); v = v ?? ""; var t = Get<TextBox>(n); if (t != null) { t.Text = f.Kind == "long" ? v.Replace("\n", "\r\n") : v; return; } var c = Get<CheckBox>(n); if (c != null) { c.IsChecked = v == "yes"; return; }
            var b = Get<ComboBox>(n); if (b != null) { var all = Choices(f); if (v != "" && !all.Any(x => x.Id == v)) all.Add(new Pick { Id = v, Word = v }); b.ItemsSource = all; b.SelectedItem = all.FirstOrDefault(x => x.Id == v); return; }
            var d = Get<DatePicker>(n); if (d != null) { DateTime x; d.Tag = null; d.SelectedDate = DateTime.TryParseExact(v, "yyyy-MM-dd", CultureInfo.InvariantCulture, DateTimeStyles.None, out x) ? x : (DateTime?)null; }
        }
        internal void WatchDate(string area, Field f, Action<string> say)
        {
            var d = Get<DatePicker>(Name(area, f)); if (d == null) return; d.DateValidationError += (s, e) => { d.Tag = e.Text; say(Lang.T("{0}: \"{1}\" is not a date.", f.Label, e.Text)); }; d.SelectedDateChanged += (s, e) => d.Tag = null;
        }
        internal static string Begin(Book b, Field f) { return f.Kind == "pick" ? "" : Kinds.Box(Kinds.Take(f, b.Begin(f))); }

        // ---- things that are there once
        void Once()
        {
            foreach (var one in Book.Once)
            {
                var f = one; string n = Name("once", f); Put("once", f, Kinds.Box(Kinds.Take(f, Book.Single[f.Id])));
                Action keep = () => { string why = null; var t = Get<TextBox>(n); bool ok = Safely(() => Book.SetOnce(f.Id, Typed("once", f), out why), w => why = w); if (t != null) t.ToolTip = why; if (t != null) { if (why != null) t.SetResourceReference(Control.BorderBrushProperty, "Bad"); else t.ClearValue(Control.BorderBrushProperty); } if (ok && why == null) Everything(); };
                WatchDate("once", f, w => { }); var box = Get<TextBox>(n); if (box != null) box.TextChanged += (s, e) => keep(); var c = Get<CheckBox>(n); if (c != null) { c.Checked += (s, e) => keep(); c.Unchecked += (s, e) => keep(); } var b = Get<ComboBox>(n); if (b != null) b.SelectionChanged += (s, e) => keep(); var d = Get<DatePicker>(n); if (d != null) d.SelectedDateChanged += (s, e) => keep();
            }
        }

        // ---- reckoning
        void Reckon(Reckoner r)
        {
            Action now = () => { string why; var o = r.Now(r.Inputs.ToDictionary(f => f.Id, f => Typed("in", f)), out why); foreach (var x in r.Results) { var t = Get<TextBlock>("Out" + Big(x.Id)); if (t != null) t.Text = o[x.Id] == "" ? "\u2013" : o[x.Id]; } Get<TextBlock>("ReckonSay").Text = why ?? ""; };
            foreach (var f in r.Inputs) { string n = Name("in", f); Put("in", f, Begin(Book, f)); WatchDate("in", f, w => Get<TextBlock>("ReckonSay").Text = w); var t = Get<TextBox>(n); if (t != null) t.TextChanged += (s, e) => now(); var c = Get<CheckBox>(n); if (c != null) { c.Checked += (s, e) => now(); c.Unchecked += (s, e) => now(); } var b = Get<ComboBox>(n); if (b != null) b.SelectionChanged += (s, e) => now(); var d = Get<DatePicker>(n); if (d != null) d.SelectedDateChanged += (s, e) => now(); }
            now();
        }

        // ---- the timer
        void Clock(Desc p)
        {
            if (p.Has("phases")) { Rounds(p); return; }
            if (p.Has("buttons")) { Clocks(p); return; }
            var c = new Countdown(() => DateTime.UtcNow); var text = Get<TextBlock>("TimerText"); var say = Get<TextBlock>("TimerSay"); var start = Get<Button>("TimerStartButton"); var name = Get<TextBox>("TimerNameBox"); var own = Get<TextBox>("TimerOwnBox"); var tick = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(200) }; int beeps = 0;
            Action show = () => { text.Text = c.Shown; start.Content = Lang.T(c.Running ? "Stop" : "Start"); };
            Action<decimal> set = m => { beeps = 0; say.Text = ""; if (!c.Set(m)) say.Text = Lang.T("Type how many minutes, for example 7 or 2.5."); show(); };
            var all = p.Words("minutes"); for (int i = 0; i < all.Count; i++) { decimal m = decimal.Parse(all[i], NumberStyles.Float, CultureInfo.InvariantCulture); Get<Button>("TimerMin" + i).Click += (s, e) => set(m); if (i == 0) c.Set(m); }
            Action mine = () => { object v; string why; var f = new Field(new Desc(new Dictionary<string, object> { { "id", "own" }, { "label", Lang.T("Own minutes") }, { "kind", "number" }, { "unit", "min" }, { "must", true } })); if (Kinds.Read(f, own.Text, out v, out why)) set((decimal)v); else say.Text = Lang.T("Type how many minutes, for example 7 or 2.5."); };
            Get<Button>("TimerSetButton").Click += (s, e) => mine(); own.KeyDown += (s, e) => { if (e.Key == Key.Enter) { mine(); e.Handled = true; } };
            start.Click += (s, e) => { beeps = 0; say.Text = ""; if (c.Running) c.Stop(); else c.Start(); show(); }; Get<Button>("TimerResetButton").Click += (s, e) => { beeps = 0; say.Text = ""; c.Reset(); show(); };
            var title = Get<TextBlock>("TimerTitle"); name.Text = Store.Load("timer-name", ""); title.Text = name.Text; name.TextChanged += (s, e) => { title.Text = name.Text.Trim(); Safely(() => Store.Save("timer-name", name.Text), w => say.Text = w); };
            tick.Tick += (s, e) => { if (c.Over()) { beeps = 25; say.Text = Lang.T("Time is up!"); W.Activate(); } if (beeps > 0 && beeps-- % 5 == 0) System.Media.SystemSounds.Exclamation.Play(); show(); }; tick.Start(); show();
        }

        /// Steps that follow each other by themselves. How long each takes and how many rounds: typed in, and kept.
        void Rounds(Desc p)
        {
            var text = Get<TextBlock>("TimerText"); var say = Get<TextBlock>("TimerSay"); var start = Get<Button>("TimerStartButton"); var title = Get<TextBlock>("TimerTitle"); var tick = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(100) }; var all = p.Parts("phases"); int beeps = 0, was = -1; bool done = false;
            var boxes = all.Select((x, i) => Get<TextBox>("TimerPhase" + i + "Box")).ToList(); var often = Get<TextBox>("TimerRoundsBox"); var secs = new List<int>(); int rounds = 1; var c = new Countdown(() => DateTime.UtcNow);
            Func<string, int> whole = s => { int n; return int.TryParse((s ?? "").Trim(), NumberStyles.None, CultureInfo.InvariantCulture, out n) && n > 0 && n <= 86400 ? n : 0; };
            for (int i = 0; i < all.Count; i++) { int n = whole(Store.Load("timer-step-" + i, "")); if (n == 0) n = whole(all[i].Text("seconds")); secs.Add(n); boxes[i].Text = n.ToString(CultureInfo.InvariantCulture); }
            rounds = whole(Store.Load("timer-rounds", "")); if (rounds == 0) rounds = Math.Max(1, whole(p.Text("rounds"))); often.Text = rounds.ToString(CultureInfo.InvariantCulture); c.Set(Phases.Whole(secs, rounds) / 60m);
            Action show = () =>
            {
                var at = done ? null : Phases.At(secs, rounds, Phases.Whole(secs, rounds) - c.Left.TotalSeconds); start.Content = Lang.T(c.Running ? "Stop" : "Start");
                if (at == null) { text.Text = "0:00"; title.Text = ""; if (done) say.Text = Lang.T("All done!"); return; }
                text.Text = at[2] / 60 + ":" + (at[2] % 60).ToString("00"); title.Text = all[at[1]].Text("label"); say.Text = Lang.T("Round {0} of {1}: {2}", at[0] + 1, rounds, title.Text); int now = at[0] * all.Count + at[1];
                if (c.Running && was >= 0 && now != was) System.Media.SystemSounds.Exclamation.Play(); was = now;          // the next step: one sound
            };
            Action again = () => { beeps = 0; done = false; was = -1; c.Reset(); show(); };
            Action mine = () =>
            {
                var a = boxes.Select(b => whole(b.Text)).ToList(); int r = whole(often.Text); if (a.Contains(0) || r == 0 || (double)a.Sum(x => (double)x) * r > 5999 * 60) { say.Text = Lang.T("Type a whole number, 1 or more."); return; }
                if (a.SequenceEqual(secs) && r == rounds) return; secs = a; rounds = r; c.Set(Phases.Whole(secs, rounds) / 60m); again(); Safely(() => { for (int i = 0; i < a.Count; i++) Store.Save("timer-step-" + i, a[i].ToString(CultureInfo.InvariantCulture)); Store.Save("timer-rounds", r.ToString(CultureInfo.InvariantCulture)); }, w => say.Text = w);
            };
            foreach (var b in boxes.Concat(new[] { often })) b.TextChanged += (s, e) => mine();
            start.Click += (s, e) => { beeps = 0; if (done) again(); if (c.Running) c.Stop(); else c.Start(); foreach (var b in boxes.Concat(new[] { often })) b.IsEnabled = !c.Running; show(); }; Get<Button>("TimerResetButton").Click += (s, e) => { again(); foreach (var b in boxes.Concat(new[] { often })) b.IsEnabled = true; };
            tick.Tick += (s, e) => { if (c.Over()) { done = true; beeps = 50; foreach (var b in boxes.Concat(new[] { often })) b.IsEnabled = true; show(); W.Activate(); } if (beeps > 0 && beeps-- % 10 == 0) System.Media.SystemSounds.Exclamation.Play(); if (c.Running) show(); }; tick.Start(); show();
        }

        /// Buttons with names, each with a time of its own: they can run side by side, and a changed length is kept.
        void Clocks(Desc p)
        {
            var text = Get<TextBlock>("TimerText"); var say = Get<TextBlock>("TimerSay"); var start = Get<Button>("TimerStartButton"); var own = Get<TextBox>("TimerOwnBox"); var title = Get<TextBlock>("TimerTitle"); var tick = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(200) }; int beeps = 0, at = 0; var all = p.Parts("buttons"); var cs = new List<Countdown>(); var len = new List<decimal>(); var bs = new List<Button>();
            for (int i = 0; i < all.Count; i++) { decimal m; var c = new Countdown(() => DateTime.UtcNow); if (!decimal.TryParse(Store.Load("timer-" + i, ""), NumberStyles.Float, CultureInfo.InvariantCulture, out m) || !c.Set(m)) { m = decimal.Parse(all[i].Text("minutes"), NumberStyles.Float, CultureInfo.InvariantCulture); c.Set(m); } cs.Add(c); len.Add(m); bs.Add(Get<Button>("TimerMin" + i)); }
            Action show = () => { text.Text = cs[at].Shown; title.Text = all[at].Text("label"); start.Content = Lang.T(cs[at].Running ? "Stop" : "Start"); for (int i = 0; i < bs.Count; i++) { bs[i].Content = all[i].Text("label") + "  " + (cs[i].Running ? cs[i].Shown : len[i].ToString("0.##", CultureInfo.CurrentCulture) + " " + Lang.T("min")); bs[i].FontWeight = i == at ? FontWeights.Bold : FontWeights.Normal; } On.SetHint(own, Lang.T("Minutes for {0}", all[at].Text("label"))); };
            for (int i = 0; i < bs.Count; i++) { int k = i; bs[i].Click += (s, e) => { at = k; if (!cs[k].Running) { beeps = 0; say.Text = ""; cs[k].Reset(); cs[k].Start(); } show(); }; }
            Action mine = () => { object v; string why; var f = new Field(new Desc(new Dictionary<string, object> { { "id", "own" }, { "label", Lang.T("Own minutes") }, { "kind", "number" }, { "unit", "min" }, { "must", true } })); int k = at; if (Kinds.Read(f, own.Text, out v, out why) && cs[k].Set((decimal)v)) { len[k] = (decimal)v; say.Text = ""; own.Text = ""; Safely(() => Store.Save("timer-" + k, len[k].ToString(CultureInfo.InvariantCulture)), w => say.Text = w); } else say.Text = Lang.T("Type how many minutes, for example 7 or 2.5."); show(); };
            Get<Button>("TimerSetButton").Click += (s, e) => mine(); own.KeyDown += (s, e) => { if (e.Key == Key.Enter) { mine(); e.Handled = true; } };
            start.Click += (s, e) => { beeps = 0; say.Text = ""; if (cs[at].Running) cs[at].Stop(); else cs[at].Start(); show(); }; Get<Button>("TimerResetButton").Click += (s, e) => { beeps = 0; say.Text = ""; cs[at].Reset(); show(); };
            tick.Tick += (s, e) => { for (int i = 0; i < cs.Count; i++) if (cs[i].Over()) { beeps = 25; say.Text = (say.Text == "" ? "" : say.Text + "  ") + Lang.T("{0}: time is up!", all[i].Text("label")); W.Activate(); } if (beeps > 0 && beeps-- % 5 == 0) System.Media.SystemSounds.Exclamation.Play(); show(); }; tick.Start(); show();
        }

        // ---- new names for files
        void Rename(bool pictures)
        {
            string folder = null; List<Renamer.Step> plan = null, back = null; var name = Get<TextBox>("RenameNameBox"); var first = Get<TextBox>("RenameFirstBox"); var list = Get<ListView>("RenameList"); var say = Get<TextBlock>("RenameSay"); var go = Get<Button>("RenameNowButton"); var undo = Get<Button>("RenameUndoButton"); undo.IsEnabled = false;
            var g = new GridView(); g.Columns.Add(new GridViewColumn { Header = Lang.T("Now"), Width = 330, DisplayMemberBinding = new Binding("T[0]") }); g.Columns.Add(new GridViewColumn { Header = Lang.T("After"), Width = 330, DisplayMemberBinding = new Binding("T[1]") }); list.View = g; first.Text = Store.Load("rename-first", "1");
            var whole = new Field(new Desc(new Dictionary<string, object> { { "id", "first" }, { "label", Lang.T("First number") }, { "kind", "number" }, { "whole", true }, { "least", 0 }, { "most", 99999999 }, { "must", true } }));
            Action look = () =>
            {
                plan = null; list.ItemsSource = null; go.IsEnabled = false; if (folder == null) { say.Text = Lang.T("Choose a folder first."); return; } object n; string why; if (!Kinds.Read(whole, first.Text, out n, out why)) { say.Text = why; return; }
                List<string> files, there; try { files = new DirectoryInfo(folder).GetFiles().Where(f => (f.Attributes & (FileAttributes.Hidden | FileAttributes.System)) == 0).Select(f => f.Name).ToList(); there = new DirectoryInfo(folder).GetFileSystemInfos().Select(f => f.Name).ToList(); } catch (Exception e) { say.Text = e.Message; return; }
                List<int> left; var p = Renamer.Plan(files, there, name.Text, (int)(decimal)n, pictures, out left, out why); if (why != null) { say.Text = why; if (p.Count == 0) list.ItemsSource = null; return; }
                plan = p; list.ItemsSource = p.Select(x => new Line { T = new[] { x.Old, x.New }, B = new bool[0] }).ToList(); go.IsEnabled = true; say.Text = string.Join(" ", left.Take(5).Select(x => Lang.T("The number {0} is already taken by another file and is left out.", x)));
            };
            Action<string, string> move = (a, b) => File.Move(Path.Combine(folder, a), Path.Combine(folder, b));          // never over another file: Move refuses that
            Get<Button>("RenameFolderButton").Click += (s, e) => { string f = Ask.Folder(Lang.T("Choose folder")); if (f == null) return; folder = f; back = null; undo.IsEnabled = false; Get<TextBlock>("RenameFolderText").Text = f; look(); };
            name.TextChanged += (s, e) => look(); first.TextChanged += (s, e) => { look(); object n; string why; if (Kinds.Read(whole, first.Text, out n, out why)) Safely(() => Store.Save("rename-first", first.Text.Trim()), w => say.Text = w); };
            go.Click += (s, e) =>
            {
                var shown = plan; if (shown == null) return; look(); if (plan == null) return; if (plan.Count != shown.Count || plan.Where((x, i) => x.Old != shown[i].Old || x.New != shown[i].New).Any()) return;          // the folder has changed meanwhile: the new plan is shown first
                if (MessageBox.Show(Lang.T("Rename {0} files?", plan.Count), D.Text("name"), MessageBoxButton.YesNo) != MessageBoxResult.Yes) return; var did = plan; string bad = Renamer.Carry(did, move); if (bad == null) { back = Renamer.Back(did); undo.IsEnabled = true; } look(); go.IsEnabled = false; say.Text = bad == null ? Lang.T("{0} files renamed.", did.Count) : Lang.T("Nothing was changed: {0}", bad);
            };
            undo.Click += (s, e) => { if (back == null) return; var did = back; string bad = Renamer.Carry(did, move); if (bad == null) { back = null; undo.IsEnabled = false; } look(); say.Text = bad == null ? Lang.T("{0} files have their old names again.", did.Count) : Lang.T("Nothing was changed: {0}", bad); }; look();
        }
    }

    /// One list with its boxes, buttons, search, totals and table.
    public class ListArea
    {
        class Col { public string id, label; public bool tick, number; public int at; }
        readonly CoreWindow c; readonly Sheet s; readonly string a; readonly ListView list; readonly TextBlock say; readonly Button add, cancel; readonly List<Col> cols = new List<Col>(); string changing, sort = ""; bool down, filling;
        public ListArea(CoreWindow c, Sheet s)
        {
            this.c = c; this.s = s; a = CoreWindow.Big(s.Id); list = c.Get<ListView>(a + "List"); say = c.Get<TextBlock>(a + "Say"); add = c.Get<Button>(a + "AddButton"); cancel = c.Get<Button>(a + "CancelButton");
            foreach (var one in s.Fields)
            {
                var f = one; c.WatchDate(s.Id, f, w => say.Text = w); var t = c.Get<TextBox>(CoreWindow.Name(s.Id, f)); if (t != null && f.Kind != "long") t.KeyDown += (o, e) => { if (e.Key == Key.Enter) { Keep(); e.Handled = true; } };
            }
            add.Click += (o, e) => Keep(); cancel.Click += (o, e) => { Fresh(false); say.Text = ""; };
            c.Get<Button>(a + "ChangeButton").Click += (o, e) => Change(); list.MouseDoubleClick += (o, e) => { if (!(e.OriginalSource is DependencyObject) || Up<ListViewItem>((DependencyObject)e.OriginalSource) == null || Up<CheckBox>((DependencyObject)e.OriginalSource) != null) return; Change(); };
            c.Get<Button>(a + "RemoveButton").Click += (o, e) => Remove(); list.KeyDown += (o, e) => { if (e.Key == Key.Delete) Remove(); }; list.SelectionMode = SelectionMode.Single; list.SelectionChanged += (o, e) => { if (!filling) Detail(); };
            for (int i = 0; i < s.Acts.Count; i++) { var x = s.Acts[i]; c.Get<Button>(a + "Do" + i).Click += (o, e) => Do(x); }
            var find = c.Get<TextBox>(a + "Search"); if (find != null) find.TextChanged += (o, e) => Show(); foreach (string x in s.Filters) c.Get<ComboBox>(a + "Only" + CoreWindow.Big(x)).SelectionChanged += (o, e) => { if (!filling) Show(); };
            var lot = c.Get<Button>(a + "DrawButton"); if (lot != null) lot.Click += (o, e) => Draw();
            Columns(); Fresh(false);
        }
        static readonly Random chance = new Random(); string drawn;
        void Draw()
        {
            var t = c.Get<TextBlock>(a + "Drawn"); string id = Book.Lot(c.Book.View(s, "", new Dictionary<string, string>(), "", false).Select(r => r.Id).ToList(), Store.Load("draw-" + s.Id, ""), chance); if (id == null) { say.Text = Lang.T("Add a few first."); return; }
            drawn = id; c.Safely(() => Store.Save("draw-" + s.Id, id), w => say.Text = w); t.Text = c.Book.NameOf(s, c.Book.Find(s, id)); t.Visibility = Visibility.Visible; var l = ((List<Line>)list.ItemsSource).FirstOrDefault(x => x.Id == id); list.SelectedItem = l; if (l != null) list.ScrollIntoView(l);
        }
        static T Up<T>(DependencyObject o) where T : DependencyObject { while (o != null && !(o is T)) o = o is Visual ? VisualTreeHelper.GetParent(o) : LogicalTreeHelper.GetParent(o); return o as T; }
        string Chosen { get { var l = list.SelectedItem as Line; return l == null ? null : l.Id; } }

        void Columns()
        {
            var g = new GridView { AllowsColumnReorder = false }; foreach (var f in s.Fields.Where(x => x.Kind == "yesno").Concat(s.Fields.Where(x => x.Kind != "yesno"))) cols.Add(new Col { id = f.Id, label = f.Label, tick = f.Kind == "yesno", number = f.Kind == "number" || f.Kind == "amount" });
            foreach (var w in s.Worked.Where(x => !x.Hidden)) cols.Add(new Col { id = w.Id, label = w.Label, number = w.Kind == "number" || w.Kind == "amount" });
            for (int i = 0; i < cols.Count; i++)
            {
                var k = cols[i]; k.at = i; FrameworkElementFactory x; if (k.tick) { x = new FrameworkElementFactory(typeof(CheckBox)); x.SetBinding(ToggleButton.IsCheckedProperty, new Binding("B[" + i + "]") { Mode = BindingMode.OneWay }); x.SetValue(System.Windows.Automation.AutomationProperties.NameProperty, k.label); x.SetValue(FrameworkElement.HorizontalAlignmentProperty, HorizontalAlignment.Center); x.AddHandler(ToggleButton.CheckedEvent, new RoutedEventHandler((o, e) => Tick((CheckBox)o, k))); x.AddHandler(ToggleButton.UncheckedEvent, new RoutedEventHandler((o, e) => Tick((CheckBox)o, k))); }
                else { x = new FrameworkElementFactory(typeof(TextBlock)); x.SetBinding(TextBlock.TextProperty, new Binding("T[" + i + "]")); x.SetValue(TextBlock.TextTrimmingProperty, TextTrimming.CharacterEllipsis); if (!k.number) x.SetValue(FrameworkElement.MarginProperty, new Thickness(4, 0, 0, 0)); x.SetValue(FrameworkElement.MaxWidthProperty, 320.0); x.SetValue(TextBlock.TextAlignmentProperty, k.number ? TextAlignment.Right : TextAlignment.Left); x.Name = "cell"; }
                var look = new DataTemplate { VisualTree = x }; if (!k.tick && s.Remind != null) { var red = new DataTrigger { Binding = new Binding("Late"), Value = true }; red.Setters.Add(new Setter(TextBlock.ForegroundProperty, new DynamicResourceExtension("Bad"), "cell")); look.Triggers.Add(red); }
                g.Columns.Add(new GridViewColumn { Header = k.label, CellTemplate = look });
            }
            list.View = g; var st = new Style(typeof(ListViewItem), list.TryFindResource(typeof(ListViewItem)) as Style); st.Setters.Add(new Setter(Control.HorizontalContentAlignmentProperty, HorizontalAlignment.Stretch)); list.ItemContainerStyle = st;
            list.AddHandler(ButtonBase.ClickEvent, new RoutedEventHandler((o, e) => { var h = e.OriginalSource as GridViewColumnHeader; if (h == null || h.Column == null) return; string id = cols[g.Columns.IndexOf(h.Column)].id; down = sort == id && !down; sort = id; Show(); }));
        }

        /// The table anew. The chosen row stays chosen, by its number and not by its place.
        public void Show()
        {
            filling = true; try
            {
                foreach (string x in s.Filters) { var b = c.Get<ComboBox>(a + "Only" + CoreWindow.Big(x)); var was = b.SelectedItem as Pick; var f = s.Get(x); var all = new List<Pick> { new Pick { Id = "", Word = Lang.T("all") } }; if (f.Kind == "yesno") { all.Add(new Pick { Id = "yes", Word = Lang.T("yes") }); all.Add(new Pick { Id = "no", Word = Lang.T("no") }); } else all.AddRange(c.Choices(f).Where(q => q.Id != "")); b.ItemsSource = all; b.SelectedItem = all.FirstOrDefault(q => was != null && q.Id == was.Id) ?? all[0]; }
                foreach (var f in s.Fields.Where(x => x.Kind == "pick")) c.Put(s.Id, f, Known(f, c.Typed(s.Id, f)));          // the names to pick from may be new
                string id = Chosen; var find = c.Get<TextBox>(a + "Search"); var only = s.Filters.ToDictionary(x => x, x => ((Pick)c.Get<ComboBox>(a + "Only" + CoreWindow.Big(x)).SelectedItem).Id); var rows = c.Book.View(s, find == null ? "" : find.Text, only, sort, down);
                var lines = rows.Select(r => new Line { Id = r.Id, Late = c.Book.Late(s, r), T = cols.Select(k => c.Book.Text(s, r, k.id)).ToArray(), B = cols.Select(k => k.tick && Expr.True(c.Book.Value(s, r, k.id))).ToArray() }).ToList(); list.ItemsSource = lines; list.SelectedItem = lines.FirstOrDefault(l => l.Id == id);
                foreach (var k in ((GridView)list.View).Columns) { k.Width = k.ActualWidth; k.Width = double.NaN; } c.W.Dispatcher.BeginInvoke(new Action(() => { foreach (var k in ((GridView)list.View).Columns) if (double.IsNaN(k.Width) && k.ActualWidth > 0) k.Width = Math.Ceiling(k.ActualWidth) + 3; }), System.Windows.Threading.DispatcherPriority.Loaded);          // Windows makes them a hair too narrow, and then $1,234.56 became $1,234...
                var empty = c.Get<TextBlock>(a + "Empty"); empty.Text = lines.Count > 0 ? "" : s.Rows.Count > 0 ? Lang.T("Nothing found for this search.") : s.Empty != "" ? s.Empty : Lang.T("Nothing here yet. Fill in the boxes above and press {0}.", Lang.T("Add")); var src = s.Fields.Where(f => f.Kind == "pick" && f.Must && c.Book.Get(f.From).Rows.Count == 0).Select(f => c.Book.Get(f.From).Title).FirstOrDefault(); if (src != null) empty.Text = Lang.T("Add the first one under \"{0}\".", src);
                var sums = c.Get<WrapPanel>(a + "Totals"); var tops = c.Get<WrapPanel>(a + "Big"); tops.Children.Clear(); sums.Children.Clear(); foreach (var t in s.Totals) foreach (var x in c.Book.Sums(s, t)) { var p = new StackPanel { Margin = new Thickness(0, 4, 28, 4) }; p.Children.Add(new TextBlock { Text = x.Key, Style = (Style)c.W.FindResource("Hint") }); p.Children.Add(new TextBlock { Text = x.Value, FontSize = t.Big ? 30 : 19, FontWeight = FontWeights.SemiBold, TextWrapping = TextWrapping.Wrap }); if (t.Big) p.Margin = new Thickness(0, 0, 34, 12); (t.Big ? tops : sums).Children.Add(p); }
                if (drawn != null) { var t = c.Get<TextBlock>(a + "Drawn"); var r = c.Book.Find(s, drawn); t.Text = r == null ? "" : c.Book.NameOf(s, r); if (r == null) { drawn = null; t.Visibility = Visibility.Collapsed; } }
                var due = c.Book.Due(s); var r2 = c.Get<TextBlock>(a + "Remind"); r2.Text = due.Count == 0 ? "" : s.RemindTitle.TrimEnd(':', ' ') + ": " + string.Join(", ", due); r2.Visibility = due.Count == 0 ? Visibility.Collapsed : Visibility.Visible;
            }
            finally { filling = false; } Detail();
        }
        string Known(Field f, string id) { return id != "" && c.Book.Find(c.Book.Get(f.From), id) == null ? "" : id; }
        void Detail()
        {
            var t = c.Get<TextBlock>(a + "Detail"); if (t == null) return; t.Inlines.Clear(); var r = Chosen == null ? null : c.Book.Find(s, Chosen); if (r == null) return;
            foreach (var f in s.Fields) { string v = f.Kind == "long" ? r[f.Id] ?? "" : c.Book.Text(s, r, f.Id); if (v == "") continue; var h = new System.Windows.Documents.Run(f.Label + "\n"); h.SetResourceReference(System.Windows.Documents.TextElement.ForegroundProperty, "Soft"); t.Inlines.Add(h); t.Inlines.Add(new System.Windows.Documents.Run(v + "\n\n")); }
        }

        void Fresh(bool keep) { changing = null; add.Content = Lang.T("Add"); cancel.Visibility = Visibility.Collapsed; foreach (var f in s.Fields) if (!(keep && f.Keep)) c.Put(s.Id, f, CoreWindow.Begin(c.Book, f)); }
        public void NewDay() { if (changing != null) return; string old = Kinds.Keep(c.Book.Today.AddDays(-1)); foreach (var f in s.Fields.Where(x => x.Start == "today")) if (c.Typed(s.Id, f) == old) c.Put(s.Id, f, Kinds.Keep(c.Book.Today)); }
        void Keep()
        {
            var typed = s.Fields.ToDictionary(f => f.Id, f => c.Typed(s.Id, f)); string why = null, bad = null, id = changing, name = ""; bool ok = false; bool kept = c.Safely(() => { if (id == null) { var r = c.Book.Add(s, typed, out why, out bad); ok = r != null; if (ok) id = r.Id; } else ok = c.Book.Change(s, id, typed, out why, out bad); }, w => say.Text = w);
            if (!kept) { c.Everything(); return; } if (!ok) { say.Text = why; if (bad != null) { var b = c.W.FindName(CoreWindow.Name(s.Id, s.Get(bad))) as UIElement; if (b != null) b.Focus(); } return; }
            name = c.Book.NameOf(s, c.Book.Find(s, id)); bool was = changing != null; Fresh(true); c.Everything(); var l = ((List<Line>)list.ItemsSource).FirstOrDefault(x => x.Id == id); list.SelectedItem = l; if (l != null) list.ScrollIntoView(l); say.Text = Lang.T(was ? "Saved: {0}" : "Added: {0}", name); var one = c.W.FindName(CoreWindow.Name(s.Id, s.Fields[0])) as UIElement; if (one != null && !was) one.Focus();
        }
        void Change()
        {
            string id = Chosen; if (id == null) { say.Text = Lang.T("Choose an entry in the list first."); return; } var r = c.Book.Find(s, id); foreach (var x in c.Book.Texts(s, r)) c.Put(s.Id, s.Get(x.Key), x.Value); changing = id; add.Content = Lang.T("Save"); cancel.Visibility = Visibility.Visible; say.Text = Lang.T("You are changing \"{0}\".", c.Book.NameOf(s, r));
        }
        void Remove()
        {
            string id = Chosen; if (id == null) { say.Text = Lang.T("Choose an entry in the list first."); return; } string n = c.Book.NameOf(s, c.Book.Find(s, id)); if (MessageBox.Show(Lang.T("Remove \"{0}\"?", n), c.D.Text("name"), MessageBoxButton.YesNo) != MessageBoxResult.Yes) return;
            string why = null; if (!c.Safely(() => why = c.Book.Remove(s, id), w => say.Text = w)) { c.Everything(); return; } if (why != null) { say.Text = why; return; } if (changing == id) Fresh(false); c.Everything(); say.Text = Lang.T("Removed: {0}", n);
        }
        void Do(Act x)
        {
            string id = Chosen; if (!x.All && !x.New && id == null) { say.Text = Lang.T("Choose an entry in the list first."); return; } if (x.Asks && MessageBox.Show(x.All ? Lang.T("All of these at once?") : x.Label + "?", c.D.Text("name"), MessageBoxButton.YesNo) != MessageBoxResult.Yes) return;
            if (c.Safely(() => id = c.Book.Do(s, x, id), w => say.Text = w)) say.Text = x.All ? "" : x.Label + ": " + c.Book.NameOf(s, c.Book.Find(s, id)); if (changing != null && (x.All || changing == id)) { var r = c.Book.Find(s, changing); foreach (string k in x.Set.Keys) c.Put(s.Id, s.Get(k), c.Book.Texts(s, r)[k]); } c.Everything();
        }
        void Tick(CheckBox b, Col k) { var l = b.DataContext as Line; if (l == null) return; bool on = b.IsChecked == true; if (l.B[k.at] == on) return; /* the window itself fills the row in */ c.Safely(() => c.Book.Tick(s, l.Id, k.id, on), w => say.Text = w); if (changing == l.Id) c.Put(s.Id, s.Get(k.id), on ? "yes" : "no"); c.Everything(); }
    }
}
