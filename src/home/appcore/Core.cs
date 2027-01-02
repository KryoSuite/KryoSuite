// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// The tested core under programs that are described instead of written: what is kept, how it is typed in, changed, taken away, sorted, added up and shown.
// Only logic, no window (that is CoreWindow.cs). C# 5. The description is checked by core_check.py before it gets here.
// Everything a person typed is kept as text that means the same on every PC (5.25, 2024-02-29, yes). What a later version doesn't know stays in the entry.
using System; using System.Collections.Generic; using System.Globalization; using System.Linq; using System.Text; using System.Text.RegularExpressions;

namespace KryoApp
{
    /// The description as it was read from JSON: reads with a default instead of an error.
    public class Desc
    {
        readonly IDictionary<string, object> d;
        public Desc(object o) { d = o as IDictionary<string, object> ?? new Dictionary<string, object>(); }
        public bool Has(string k) { object v; return d.TryGetValue(k, out v) && v != null; }
        public string Text(string k, string other = "") { object v; return d.TryGetValue(k, out v) && v != null ? Convert.ToString(v, CultureInfo.InvariantCulture) : other; }
        public bool Yes(string k) { object v; return d.TryGetValue(k, out v) && v is bool && (bool)v; }
        public decimal? Number(string k) { object v; decimal n; return d.TryGetValue(k, out v) && v != null && !(v is bool) && decimal.TryParse(Convert.ToString(v, CultureInfo.InvariantCulture), NumberStyles.Float, CultureInfo.InvariantCulture, out n) ? n : (decimal?)null; }
        object[] Many(string k) { object v; if (!d.TryGetValue(k, out v) || v == null) return new object[0]; var a = v as object[]; if (a != null) return a; var l = v as System.Collections.IList; return l != null && !(v is string) ? l.Cast<object>().ToArray() : new object[0]; }
        public List<Desc> Parts(string k) { return Many(k).Select(x => new Desc(x)).ToList(); }
        public List<string> Words(string k) { return Many(k).Select(x => Convert.ToString(x, CultureInfo.InvariantCulture)).ToList(); }
        public Dictionary<string, string> Pairs(string k) { object v; var o = new Dictionary<string, string>(); if (d.TryGetValue(k, out v) && v is IDictionary<string, object>) foreach (var x in (IDictionary<string, object>)v) o[x.Key] = x.Value is bool ? ((bool)x.Value ? "yes" : "no") : Convert.ToString(x.Value, CultureInfo.InvariantCulture); return o; }
    }

    /// The words of the core itself, in the language of the wish.
    public static class Lang
    {
        public static bool De;
        static readonly Dictionary<string, string> de = new Dictionary<string, string> {
            { "Add", "Hinzuf\u00fcgen" }, { "Save", "Speichern" }, { "Change", "\u00c4ndern" }, { "Remove", "Entfernen" }, { "Cancel", "Abbrechen" }, { "Search", "Suchen" }, { "all", "alle" }, { "yes", "ja" }, { "no", "nein" },
            { "Please fill in: {0}.", "Bitte ausf\u00fcllen: {0}." }, { "{0}: \"{1}\" is not a number.", "{0}: \u201e{1}\u201c ist keine Zahl." }, { "{0}: \"{1}\" is not a date.", "{0}: \u201e{1}\u201c ist kein Datum." }, { "{0}: \"{1}\" is not a time. Write it like {2}.", "{0}: \u201e{1}\u201c ist keine Uhrzeit. Schreib sie so: {2}." }, { "{0}: morning or evening? Write {1} am or {1} pm.", "{0}: morgens oder abends? Schreib {1} am oder {1} pm." }, { "{0}: only whole numbers.", "{0}: nur ganze Zahlen." },
            { "{0}: at least {1}.", "{0}: mindestens {1}." }, { "{0}: at most {1}.", "{0}: h\u00f6chstens {1}." }, { "{0}: please choose one from the list.", "{0}: bitte etwas aus der Liste w\u00e4hlen." }, { "Choose an entry in the list first.", "W\u00e4hle zuerst einen Eintrag in der Liste." },
            { "Remove \"{0}\"?", "\u201e{0}\u201c entfernen?" }, { "\"{0}\" is still used in {1}. Remove those entries first.", "\u201e{0}\u201c wird noch verwendet: {1}. Entferne zuerst diese Eintr\u00e4ge." }, { "Added: {0}", "Hinzugef\u00fcgt: {0}" }, { "Saved: {0}", "Gespeichert: {0}" }, { "Removed: {0}", "Entfernt: {0}" },
            { "You are changing \"{0}\".", "Du \u00e4nderst gerade \u201e{0}\u201c." }, { "Nothing here yet. Fill in the boxes above and press {0}.", "Hier ist noch nichts. F\u00fclle die Felder oben aus und dr\u00fccke {0}." }, { "Nothing found for this search.", "Zu dieser Suche gibt es nichts." }, { "not enough entries yet", "noch zu wenige Eintr\u00e4ge" },
            { "Add the first one under \"{0}\".", "Lege zuerst unter \u201e{0}\u201c etwas an." }, { "Start", "Start" }, { "Stop", "Stopp" }, { "Reset", "Zur\u00fccksetzen" }, { "Time is up!", "Die Zeit ist um!" }, { "{0}: time is up!", "{0}: Die Zeit ist um!" }, { "Add a few first.", "Trage zuerst ein paar ein." }, { "Round {0} of {1}: {2}", "Runde {0} von {1}: {2}" }, { "All done!", "Geschafft!" }, { "Type a whole number, 1 or more.", "Gib eine ganze Zahl ein, 1 oder mehr." }, { "Minutes for {0}", "Minuten f\u00fcr {0}" }, { "min", "Min." }, { "Own minutes", "Eigene Minuten" }, { "Name", "Name" }, { "Set", "\u00dcbernehmen" }, { "Type how many minutes, for example 7 or 2.5.", "Gib die Minuten ein, zum Beispiel 7 oder 2,5." },
            { "Choose folder", "Ordner w\u00e4hlen" }, { "New name", "Neuer Name" }, { "First number", "Erste Zahl" }, { "Rename now", "Jetzt umbenennen" }, { "Undo", "R\u00fcckg\u00e4ngig" }, { "Now", "Jetzt" }, { "After", "Danach" }, { "Choose a folder first.", "W\u00e4hle zuerst einen Ordner." }, { "No matching files in this folder.", "In diesem Ordner sind keine passenden Dateien." },
            { "Rename {0} files?", "{0} Dateien umbenennen?" }, { "{0} files renamed.", "{0} Dateien umbenannt." }, { "{0} files have their old names again.", "{0} Dateien haben wieder ihre alten Namen." }, { "Nothing was changed: {0}", "Nichts wurde ge\u00e4ndert: {0}" }, { "The number {0} is already taken by another file and is left out.", "Die Nummer {0} geh\u00f6rt schon einer anderen Datei und wird ausgelassen." },
            { "A file name can't contain \\ / : * ? \" < > |", "Ein Dateiname darf \\ / : * ? \" < > | nicht enthalten." }, { "It could not be saved: {0}", "Es konnte nicht gespeichert werden: {0}" }, { "All of these at once?", "Wirklich bei allen auf einmal?" } };
        public static string T(string s, params object[] a) { string v; if (De && de.TryGetValue(s, out v)) s = v; return a.Length == 0 ? s : string.Format(CultureInfo.CurrentCulture, s, a); }
    }

    public class Field
    {
        public string Id, Label, Kind, Unit, Hint, Start, From; public List<string> Choices; public bool Must, Keep, Whole; public decimal? Least, Most;
        public Field(Desc d)
        {
            Id = d.Text("id"); Label = d.Text("label", Id); Kind = d.Text("kind", "text"); Unit = d.Text("unit"); Hint = d.Text("hint"); Start = d.Text("start"); if (d.Yes("start")) Start = "yes"; From = d.Text("from"); Choices = d.Words("choices"); Must = d.Yes("must"); Keep = d.Yes("keep"); Whole = d.Yes("whole"); Least = d.Number("least"); Most = d.Number("most");
        }
        public bool IsNumber { get { return Kind == "number" || Kind == "amount" || Kind == "stars"; } }
    }

    /// One kind of value: read from what was typed, kept, put back into the box, shown. What is read, kept, put back and read again is the same to the last digit.
    public static class Kinds
    {
        public static string MoneySign = "";          // "" = the one of this PC
        static readonly CultureInfo Same = CultureInfo.InvariantCulture;
        static readonly string[][] units = { new[] { "min", "mins", "minute", "minutes", "minuten" }, new[] { "h", "hr", "hrs", "hour", "hours", "std", "stunde", "stunden" }, new[] { "l", "liter", "liters", "litre", "litres" }, new[] { "km", "kilometer", "kilometers", "kilometres" }, new[] { "kg", "kilo", "kilos" }, new[] { "day", "days", "tag", "tage", "tagen" }, new[] { "week", "weeks", "woche", "wochen" }, new[] { "month", "months", "monat", "monate" }, new[] { "kwh" }, new[] { "%", "percent", "prozent" } };

        static bool Usual { get { string s = NumberFormatInfo.CurrentInfo.NumberDecimalSeparator; return s == "." || s == ","; } }
        static bool Number(string s, out decimal n) { return KryoNum.Read(s, out n, Usual ? null : Same); }

        /// typed -> value. why = the sentence for the person when it can't be used. An empty box is no value (null), and that is fine unless it has to be filled in.
        public static bool Read(Field f, string typed, out object v, out string why)
        {
            v = null; why = null; string s = (typed ?? "").Trim();
            if (f.Kind == "yesno") { v = s == "yes"; return true; }
            if (s == "") { if (!f.Must) return true; why = Lang.T("Please fill in: {0}.", f.Label); return false; }
            switch (f.Kind)
            {
                case "number": case "amount": case "stars":
                    decimal n; if (!Number(WithoutUnit(s, f.Unit), out n)) { why = Lang.T("{0}: \"{1}\" is not a number.", f.Label, s); return false; }
                    if ((f.Whole || f.Kind == "stars") && n != Math.Truncate(n)) { why = Lang.T("{0}: only whole numbers.", f.Label); return false; }
                    decimal? least = f.Kind == "stars" ? 1 : f.Least, most = f.Kind == "stars" ? 5 : f.Most;
                    if (least.HasValue && n < least.Value) { why = Lang.T("{0}: at least {1}.", f.Label, Plain(least.Value)); return false; }
                    if (most.HasValue && n > most.Value) { why = Lang.T("{0}: at most {1}.", f.Label, Plain(most.Value)); return false; }
                    v = n; return true;
                case "date":
                    DateTime d; if (!DateTime.TryParseExact(s, "yyyy-MM-dd", Same, DateTimeStyles.None, out d) && !DateTime.TryParse(s, CultureInfo.CurrentCulture, DateTimeStyles.None, out d)) { why = Lang.T("{0}: \"{1}\" is not a date.", f.Label, s); return false; }
                    v = d.Date; return true;
                case "time":
                    TimeSpan at; int half = Clock(s, out at); if (half == 0) { why = Lang.T("{0}: \"{1}\" is not a time. Write it like {2}.", f.Label, s, Clock(new TimeSpan(17, 30, 0))); return false; }
                    if (half < 0) { why = Lang.T("{0}: morning or evening? Write {1} am or {1} pm.", f.Label, s); return false; }
                    v = at; return true;
                case "choice":
                    string c = f.Choices.FirstOrDefault(x => string.Equals(x, s, StringComparison.CurrentCultureIgnoreCase)); if (c == null) { why = Lang.T("{0}: please choose one from the list.", f.Label); return false; } v = c; return true;
                case "long": v = (typed ?? "").Replace("\r\n", "\n").Trim('\n', ' '); return true;
                default: v = s; return true;
            }
        }

        static bool Halves { get { return DateTimeFormatInfo.CurrentInfo.ShortTimePattern.Contains("t"); } }          // this PC writes am and pm
        static string Clock(TimeSpan t) { return Halves ? DateTime.Today.Add(t).ToString("h:mm ", Same) + (t.Hours < 12 ? "AM" : "PM") : DateTime.Today.Add(t).ToString("t", CultureInfo.CurrentCulture); }
        /// 5:30 pm, 5 pm, 17:30, 17.30, 1730, 9 Uhr. -> 1 = read, 0 = no time, -1 = morning or evening?
        static int Clock(string s, out TimeSpan t)
        {
            t = TimeSpan.Zero; var m = Regex.Match(s.Trim(), @"^(\d{1,2})(?:\s*[:.h]\s*(\d{2})|(\d{2}))?(?::\d{2})?\s*(?:(a|p)\.?\s*m?\.?|(uhr|h|o'?clock))?$", RegexOptions.IgnoreCase); if (!m.Success) return 0;
            int h = int.Parse(m.Groups[1].Value), n = m.Groups[2].Success ? int.Parse(m.Groups[2].Value) : m.Groups[3].Success ? int.Parse(m.Groups[3].Value) : 0; bool said = m.Groups[4].Success;
            if (n > 59 || h > 24 || h == 24 && n > 0 || said && (h < 1 || h > 12)) return 0;
            if (said) h = h % 12 + (m.Groups[4].Value.ToLowerInvariant() == "p" ? 12 : 0); else if (Halves && h >= 1 && h <= 12 && m.Groups[1].Value[0] != '0') return -1;
            t = new TimeSpan(h % 24, n, 0); return 1;
        }

        static string WithoutUnit(string s, string unit)
        {
            if (string.IsNullOrEmpty(unit)) return s; var all = units.FirstOrDefault(g => g.Contains(unit.ToLowerInvariant().TrimEnd('.'))) ?? new[] { unit.ToLowerInvariant() };
            foreach (string u in all.OrderByDescending(x => x.Length)) if (s.Length > u.Length && s.TrimEnd('.').EndsWith(u, StringComparison.OrdinalIgnoreCase)) { string left = s.TrimEnd('.'); left = left.Substring(0, left.Length - u.Length).TrimEnd(); if (left != "" && char.IsDigit(left[left.Length - 1])) return left; }
            return s;
        }

        /// value -> what is written into the file, the same on every PC. null = nothing is written
        public static string Keep(object v)
        {
            if (v == null) return null; if (v is bool) return (bool)v ? "yes" : "no"; if (v is decimal) return ((decimal)v).ToString("0.############################", Same); if (v is DateTime) return ((DateTime)v).ToString("yyyy-MM-dd", Same); if (v is TimeSpan) return ((TimeSpan)v).ToString(@"hh\:mm", Same); return (string)v;
        }

        /// from the file -> value. What doesn't fit the kind any more (the box was a text before) gives null; the entry still has it.
        public static object Take(Field f, string kept)
        {
            if (f.Kind == "yesno") return kept == "yes" || kept == "true" || kept == "True"; if (string.IsNullOrEmpty(kept)) return null;
            if (f.IsNumber) { decimal n; return decimal.TryParse(kept, NumberStyles.AllowLeadingSign | NumberStyles.AllowDecimalPoint, Same, out n) ? n : (object)null; }
            if (f.Kind == "date") { DateTime d; return DateTime.TryParseExact(kept.Length > 10 ? kept.Substring(0, 10) : kept, "yyyy-MM-dd", Same, DateTimeStyles.None, out d) ? d : (object)null; }
            if (f.Kind == "time") { TimeSpan t; return TimeSpan.TryParseExact(kept, @"hh\:mm", Same, out t) ? t : (object)null; }
            return kept;
        }

        /// value -> the text in the box when an entry is changed. Every digit, no thousands sign: read again it is the same value.
        public static string Box(object v)
        {
            if (v == null) return ""; if (v is bool) return (bool)v ? "yes" : "no"; if (v is decimal) return ((decimal)v).ToString("0.############################", Usual ? CultureInfo.CurrentCulture : Same); if (v is DateTime) return ((DateTime)v).ToString("yyyy-MM-dd", Same); if (v is TimeSpan) return Clock((TimeSpan)v); return (string)v;
        }

        static string Plain(decimal n) { return n.ToString("#,0.############################", CultureInfo.CurrentCulture); }
        static int Digits(decimal n) { return (decimal.GetBits(n / 1.000000000000000000000000000000000m)[3] >> 16) & 0xFF; }

        /// value -> what stands in the list. What was typed is shown with all its digits; what was worked out is rounded to two.
        public static string Show(string kind, object v, string unit = "", bool worked = false)
        {
            if (v == null) return ""; if (v is bool) return (bool)v ? "\u2713" : ""; if (v is DateTime) return ((DateTime)v).ToString("d", CultureInfo.CurrentCulture); if (v is TimeSpan) return Clock((TimeSpan)v);
            if (v is decimal)
            {
                decimal n = (decimal)v; if (kind == "stars") { int k = Math.Max(0, Math.Min(5, (int)Math.Round(n, MidpointRounding.AwayFromZero))); return new string('\u2605', k) + new string('\u2606', 5 - k); }
                if (worked) n = Math.Round(n, 2, MidpointRounding.AwayFromZero);
                if (kind == "amount") { var f = (NumberFormatInfo)NumberFormatInfo.CurrentInfo.Clone(); if (MoneySign != "") f.CurrencySymbol = MoneySign; f.CurrencyDecimalDigits = Math.Max(2, Math.Min(28, Digits(n))); return n.ToString("C", f); }
                return Plain(n) + (string.IsNullOrEmpty(unit) ? "" : unit == "%" ? "%" : " " + unit);
            }
            return ((string)v).Replace("\r", "").Replace("\n", "  ");
        }
    }

    /// One entry. It keeps everything it was loaded with, also what this version of the program doesn't know.
    public class Row
    {
        public readonly Dictionary<string, string> Kept; public Row(Dictionary<string, string> k) { Kept = k; }
        public string Id { get { string s; return Kept.TryGetValue("id", out s) ? s : ""; } }
        public string this[string f] { get { string s; return Kept.TryGetValue(f, out s) ? s : null; } set { if (value == null) Kept.Remove(f); else Kept[f] = value; } }
    }

    public class Worked { public string Id, Label, Kind, Unit, Value; public Expr Formula; public bool Hidden; public Worked(Desc d) { Id = d.Text("id"); Label = d.Text("label", Id); Kind = d.Text("kind", "number"); Unit = d.Text("unit"); Value = d.Text("value"); Hidden = d.Yes("hidden"); Formula = Expr.Parse(Value); } }
    public class Total
    {
        public string Label, What, By, In, On, Kind, Unit, From, OfText; public bool Big; public Expr Of, Where;
        public Total(Desc d) { Label = d.Text("label"); What = d.Text("what", "count"); By = d.Text("by"); In = d.Text("in"); On = d.Text("on"); Kind = d.Text("kind", "number"); Unit = d.Text("unit"); From = d.Text("from"); OfText = d.Text("of"); Big = d.Yes("big"); Of = d.Has("of") ? Expr.Parse(d.Text("of")) : null; Where = d.Has("where") ? Expr.Parse(d.Text("where")) : null; }
    }
    public class Act { public string Label; public bool All, Asks, New; public Dictionary<string, string> Set; public Act(Desc d) { Label = d.Text("label"); All = d.Yes("all"); Asks = d.Yes("ask"); New = d.Yes("new"); Set = d.Pairs("set"); } }

    public class Sheet
    {
        public string Id, Title, One, Order, Empty; public bool Down, Find; public List<Field> Fields; public List<Worked> Worked; public List<Total> Totals; public List<Act> Acts; public List<string> Filters; public Expr Remind; public string RemindTitle, RemindShow, Draw = "";
        public readonly List<Row> Rows = new List<Row>();
        public Sheet(Desc d)
        {
            Id = d.Text("id"); Title = d.Text("title", Id); One = d.Text("one", Title); Empty = d.Text("empty"); string o = d.Text("sort"); Down = o.StartsWith("-"); Order = o.TrimStart('-'); Find = d.Yes("find");
            Fields = d.Parts("fields").Select(x => new Field(x)).ToList(); Worked = d.Parts("worked").Select(x => new Worked(x)).ToList(); Totals = d.Parts("totals").Select(x => new Total(x)).ToList(); Acts = d.Parts("actions").Select(x => new Act(x)).ToList(); Filters = d.Words("filter");
            if (d.Has("draw")) { var x = d.Parts("draw").FirstOrDefault(); if (x != null) Draw = x.Text("label"); }
            if (d.Has("remind")) { var r = d.Parts("remind").FirstOrDefault(); if (r != null) { Remind = Expr.Parse(r.Text("when")); RemindTitle = r.Text("say"); RemindShow = r.Text("show"); } }
        }
        public Field Get(string id) { return Fields.FirstOrDefault(f => f.Id == id); }
        public string DateField { get { var f = Fields.FirstOrDefault(x => x.Kind == "date"); return f == null ? "" : f.Id; } }
        public string NameField { get { return Fields[0].Id; } }
    }

    /// A small formula: numbers, 'words', names of fields, + - * / ( ), = != < > <= >=, and or not, and the functions in Call. Nothing filled in stays nothing: it never turns into a 0 without a word.
    public class Expr
    {
        public delegate object Get(string name); public delegate object Func(string name, List<Expr> args, Expr self);
        string op, word; decimal number; List<Expr> a = new List<Expr>();
        public string Op { get { return op; } } public string Word { get { return word; } } public List<Expr> Args { get { return a; } }

        class Reader { public List<string> t; public int i; public string Now { get { return i < t.Count ? t[i] : ""; } } public string Next() { return t[i++]; } }
        public static Expr Parse(string s)
        {
            var t = new List<string>(); int at = 0; var rx = new Regex(@"\G\s*(?:(\d+(?:\.\d+)?)|('[^']*')|([A-Za-z_][A-Za-z0-9_]*)|(<=|>=|!=|<>|[-+*/(),=<>]))"); s = (s ?? "").TrimEnd();
            while (at < s.Length) { var m = rx.Match(s, at); if (!m.Success) throw new FormatException("can't read \"" + s.Substring(at) + "\""); t.Add(m.Value.Trim()); at = m.Index + m.Length; }
            var r = new Reader { t = t }; if (t.Count == 0) throw new FormatException("empty formula"); var e = Or(r); if (r.i < t.Count) throw new FormatException("\"" + r.Now + "\" is too much"); return e;
        }
        static Expr Two(string op, Expr x, Expr y) { return new Expr { op = op, a = new List<Expr> { x, y } }; }
        static Expr Or(Reader r) { var x = And(r); while (r.Now == "or") { r.Next(); x = Two("or", x, And(r)); } return x; }
        static Expr And(Reader r) { var x = Not(r); while (r.Now == "and") { r.Next(); x = Two("and", x, Not(r)); } return x; }
        static Expr Not(Reader r) { if (r.Now == "not") { r.Next(); return new Expr { op = "not", a = new List<Expr> { Not(r) } }; } return Compare(r); }
        static readonly HashSet<string> cmp = new HashSet<string> { "=", "!=", "<>", "<", ">", "<=", ">=" };
        static Expr Compare(Reader r) { var x = Sum(r); if (cmp.Contains(r.Now)) { string o = r.Next(); x = Two(o == "<>" ? "!=" : o, x, Sum(r)); } return x; }
        static Expr Sum(Reader r) { var x = Times(r); while (r.Now == "+" || r.Now == "-") { string o = r.Next(); x = Two(o, x, Times(r)); } return x; }
        static Expr Times(Reader r) { var x = Unary(r); while (r.Now == "*" || r.Now == "/") { string o = r.Next(); x = Two(o, x, Unary(r)); } return x; }
        static Expr Unary(Reader r) { if (r.Now == "-") { r.Next(); return new Expr { op = "neg", a = new List<Expr> { Unary(r) } }; } return Atom(r); }
        static Expr Atom(Reader r)
        {
            if (r.i >= r.t.Count) throw new FormatException("the formula stops too early"); string t = r.Next();
            if (char.IsDigit(t[0])) return new Expr { op = "number", number = decimal.Parse(t, CultureInfo.InvariantCulture) }; if (t[0] == '\'') return new Expr { op = "word", word = t.Substring(1, t.Length - 2) };
            if (t == "(") { var e = Or(r); if (r.Now != ")") throw new FormatException("a ) is missing"); r.Next(); return e; }
            if (!char.IsLetter(t[0]) && t[0] != '_') throw new FormatException("\"" + t + "\" can't stand here"); if (r.Now != "(") return new Expr { op = "name", word = t };
            r.Next(); var f = new Expr { op = "call", word = t }; if (r.Now == ")") { r.Next(); return f; }
            while (true) { f.a.Add(Or(r)); if (r.Now == ",") { r.Next(); continue; } if (r.Now == ")") { r.Next(); return f; } throw new FormatException("a ) is missing"); }
        }

        public static bool True(object v) { return v is bool ? (bool)v : v is decimal ? (decimal)v != 0 : v is string ? (string)v != "" : v != null; }
        public object Eval(Get get, Func call)
        {
            try
            {
                switch (op)
                {
                    case "number": return number; case "word": return word; case "name": return get(word); case "call": return call(word, a, this);
                    case "or": return True(a[0].Eval(get, call)) || True(a[1].Eval(get, call)); case "and": return True(a[0].Eval(get, call)) && True(a[1].Eval(get, call)); case "not": return !True(a[0].Eval(get, call));
                    case "neg": var n = a[0].Eval(get, call); return n is decimal ? -(decimal)n : (object)null;
                }
                object x = a[0].Eval(get, call), y = a[1].Eval(get, call);
                if (op == "=" || op == "!=") { bool same = Order(x, y) == 0; return op == "=" ? same : !same; }
                if (x == null || y == null) return cmp.Contains(op) ? (object)false : null;
                if (cmp.Contains(op)) { if (x.GetType() != y.GetType()) return false; int c = Order(x, y); return op == "<" ? c < 0 : op == ">" ? c > 0 : op == "<=" ? c <= 0 : c >= 0; }
                if (x is DateTime && y is decimal && (op == "+" || op == "-")) return ((DateTime)x).AddDays((double)(op == "+" ? (decimal)y : -(decimal)y)).Date;
                if (x is DateTime && y is DateTime && op == "-") return (decimal)((DateTime)x - (DateTime)y).Days;
                if (!(x is decimal) || !(y is decimal)) return null; decimal p = (decimal)x, q = (decimal)y;
                return op == "+" ? p + q : op == "-" ? p - q : op == "*" ? p * q : q == 0 ? (object)null : p / q;
            }
            catch (OverflowException) { return null; } catch (ArgumentOutOfRangeException) { return null; }
        }
        /// Nothing stands before everything else. Words without regard to big and small letters.
        public static int Order(object x, object y)
        {
            if (x == null || y == null) return x == y ? 0 : x == null ? -1 : 1; if (x.GetType() != y.GetType()) return string.CompareOrdinal(x.GetType().Name, y.GetType().Name);
            var s = x as string; return s != null ? string.Compare(s, (string)y, StringComparison.CurrentCultureIgnoreCase) : ((IComparable)x).CompareTo(y);
        }
    }

    public interface IKeep { List<Dictionary<string, string>> Load(string key); void Save(string key, List<Dictionary<string, string>> rows); }

    /// The whole program without its window.
    public class Book
    {
        public readonly List<Sheet> Sheets = new List<Sheet>(); public readonly List<Field> Once = new List<Field>(); public Row Single = new Row(new Dictionary<string, string>());
        readonly IKeep keep; readonly Func<DateTime> now; int deep;
        public DateTime Today { get { return now().Date; } }

        public Book(Desc d, IKeep keep, Func<DateTime> now)
        {
            this.keep = keep; this.now = now;
            foreach (var p in d.Parts("parts"))
            {
                if (p.Text("part") == "list") { var s = new Sheet(p); foreach (var r in keep.Load("list-" + s.Id) ?? new List<Dictionary<string, string>>()) s.Rows.Add(new Row(r)); Number(s); Sheets.Add(s); }
                else if (p.Text("part") == "once") Once.AddRange(p.Parts("fields").Select(x => new Field(x)));
            }
            var one = keep.Load("once"); if (one != null && one.Count > 0) Single = new Row(one[0]);
            foreach (var f in Once) if (Single[f.Id] == null && f.Start != "") Single[f.Id] = Begin(f);
        }
        /// Every entry has a number of its own, also one that came without (or twice).
        void Number(Sheet s) { var seen = new HashSet<string>(); foreach (var r in s.Rows) if (r.Id == "" || !seen.Add(r.Id)) { r["id"] = Free(s); seen.Add(r.Id); } }
        static string Free(Sheet s) { long n = 0, m; foreach (var r in s.Rows) if (long.TryParse(r.Id, out m) && m > n) n = m; return (n + 1).ToString(CultureInfo.InvariantCulture); }
        public Sheet Get(string id) { return Sheets.FirstOrDefault(s => s.Id == id); }
        public Row Find(Sheet s, string id) { return s.Rows.FirstOrDefault(r => r.Id == id); }
        readonly Dictionary<Sheet, List<Row>> days = new Dictionary<Sheet, List<Row>>();
        void Write(Sheet s) { days.Clear(); keep.Save("list-" + s.Id, s.Rows.Select(r => r.Kept).ToList()); }
        /// What stands in the box of a new entry, as it is kept.
        public string Begin(Field f) { return f.Start == "today" ? Kinds.Keep(Today) : f.Start == "" ? null : f.Start; }

        // ---- typing in
        /// The typed texts (field -> text; dates as yyyy-MM-dd) -> what would be kept. why = the first thing that is wrong, bad = where.
        public Dictionary<string, string> Read(Sheet s, IDictionary<string, string> typed, out string why, out string bad)
        {
            var o = new Dictionary<string, string>(); why = null; bad = null;
            foreach (var f in s.Fields)
            {
                string t; typed.TryGetValue(f.Id, out t); object v; string w;
                if (f.Kind == "pick") { if (string.IsNullOrEmpty(t)) { if (f.Must) { why = Lang.T("Please fill in: {0}.", f.Label); bad = f.Id; return null; } o[f.Id] = null; continue; } if (Find(Get(f.From), t) == null) { why = Lang.T("{0}: please choose one from the list.", f.Label); bad = f.Id; return null; } o[f.Id] = t; continue; }
                if (!Kinds.Read(f, t, out v, out w)) { why = w; bad = f.Id; return null; }
                o[f.Id] = Kinds.Keep(v);
            }
            return o;
        }
        public Row Add(Sheet s, IDictionary<string, string> typed, out string why, out string bad)
        {
            var v = Read(s, typed, out why, out bad); if (v == null) return null; var r = new Row(new Dictionary<string, string>()); r["id"] = Free(s); foreach (var x in v) r[x.Key] = x.Value; s.Rows.Add(r); Write(s); return r;
        }
        /// Only the entry with this number, wherever it stands in the list just now.
        public bool Change(Sheet s, string id, IDictionary<string, string> typed, out string why, out string bad)
        {
            var r = Find(s, id); if (r == null) { why = Lang.T("Choose an entry in the list first."); bad = null; return false; } var all = Texts(s, r); foreach (var x in typed) all[x.Key] = x.Value; var v = Read(s, all, out why, out bad); if (v == null) return false;
            foreach (var x in v) r[x.Key] = x.Value; Write(s); return true;
        }
        /// -> null when it is gone, else why not
        public string Remove(Sheet s, string id)
        {
            var r = Find(s, id); if (r == null) return Lang.T("Choose an entry in the list first."); string n = NameOf(s, r);
            foreach (var o in Sheets) foreach (var f in o.Fields) if (f.Kind == "pick" && f.From == s.Id && o.Rows.Any(x => x != r && x[f.Id] == id)) return Lang.T("\"{0}\" is still used in {1}. Remove those entries first.", n, o.Title);
            s.Rows.Remove(r); Write(s); return null;
        }
        public Dictionary<string, string> Texts(Sheet s, Row r) { return s.Fields.ToDictionary(f => f.Id, f => { if (f.Kind == "pick") return r[f.Id] ?? ""; var v = Kinds.Take(f, r[f.Id]); return v == null ? r[f.Id] ?? "" : Kinds.Box(v); }); }          // what can't be read stands in the box as it is, so nobody overwrites it unseen
        /// A button of the row, or one for all rows.
        /// With "new" it makes an entry of its own. -> the entry it was about
        public string Do(Sheet s, Act a, string id)
        {
            if (a.New) { var n = new Row(new Dictionary<string, string>()); n["id"] = id = Free(s); foreach (var f in s.Fields) if (f.Start != "") n[f.Id] = Begin(f); s.Rows.Add(n); }
            foreach (var r in a.All ? s.Rows.ToList() : s.Rows.Where(x => x.Id == id).ToList()) foreach (var x in a.Set)
            {
                var f = s.Get(x.Key); if (f == null) continue; object v; if (x.Value == "today") v = Today; else if (x.Value == "turn") v = !Expr.True(Value(s, r, x.Key)); else if (x.Value == "") v = null; else if (x.Value.StartsWith("=")) v = Work(Expr.Parse(x.Value.Substring(1)), s, r); else v = Kinds.Take(f, x.Value);
                r[x.Key] = Kinds.Keep(v);
            }
            Write(s); return id;
        }
        public void Tick(Sheet s, string id, string field, bool on) { var r = Find(s, id); if (r == null) return; r[field] = on ? "yes" : "no"; Write(s); }
        /// One of the things that are there only once (the name of the trip, a price).
        public bool SetOnce(string id, string typed, out string why) { var f = Once.First(x => x.Id == id); object v; if (!Kinds.Read(f, typed, out v, out why)) return false; Single[id] = Kinds.Keep(v); keep.Save("once", new List<Dictionary<string, string>> { Single.Kept }); return true; }

        // ---- looking at it
        public string NameOf(Sheet s, Row r) { var f = s.Fields[0]; return Text(s, r, f.Id); }
        /// The value of a field or of something worked out.
        public object Value(Sheet s, Row r, string name)
        {
            var f = s == null ? null : s.Get(name); if (f != null) { if (f.Kind != "pick") return Kinds.Take(f, r[name]); var o = Get(f.From); var x = o == null ? null : Find(o, r[name]); return x == null ? null : NameOf(o, x); }
            var w = s == null ? null : s.Worked.FirstOrDefault(x => x.Id == name); if (w != null) return Work(w.Formula, s, r);
            f = Once.FirstOrDefault(x => x.Id == name); return f != null ? Kinds.Take(f, Single[name]) : null;
        }
        public string Text(Sheet s, Row r, string name)
        {
            var w = s.Worked.FirstOrDefault(x => x.Id == name); if (w != null) return Kinds.Show(w.Kind, Value(s, r, name), w.Unit, true);
            var f = s.Get(name); object v = Value(s, r, name); return v == null && f.Kind != "pick" && f.Kind != "yesno" && !string.IsNullOrEmpty(r[name]) ? r[name] : Kinds.Show(f.Kind, v, f.Unit);          // kept by an older version in another way: shown as it is
        }
        public object Work(Expr e, Sheet s, Row r, IDictionary<string, object> more = null)
        {
            if (deep > 40) return null; deep++;
            try { return e.Eval(n => { object v; if (more != null && more.TryGetValue(n, out v)) return v; if (n == "today") return Today; if (n == "yes") return true; if (n == "no") return false; if (n == "empty") return null; return Value(s, r, n); }, (n, a, x) => Call(n, a, s, r, more)); } finally { deep--; }
        }
        object Call(string n, List<Expr> a, Sheet s, Row r, IDictionary<string, object> more)
        {
            System.Func<int, object> v = i => i < a.Count ? Work(a[i], s, r, more) : null;
            switch (n)
            {
                case "if": return Expr.True(v(0)) ? v(1) : v(2);
                case "isempty": { var x = v(0); return x == null || x is string && (string)x == ""; }
                case "round": case "up": case "down":
                    { var x = v(0); var step = a.Count > 1 ? v(1) : 1m; if (!(x is decimal) || !(step is decimal) || (decimal)step <= 0) return null; decimal q = (decimal)x / (decimal)step; q = n == "round" ? Math.Round(q, 0, MidpointRounding.AwayFromZero) : n == "up" ? Math.Ceiling(Math.Round(q, 9)) : Math.Floor(Math.Round(q, 9)); return q * (decimal)step; }
                case "abs": { var x = v(0); return x is decimal ? Math.Abs((decimal)x) : (object)null; }
                case "min": case "max": { object best = null; for (int i = 0; i < a.Count; i++) { var x = v(i); if (x != null && (best == null || (n == "min" ? Expr.Order(x, best) < 0 : Expr.Order(x, best) > 0))) best = x; } return best; }
                case "add":          // add(day, 3, 'months')
                    { var d = v(0); var k = v(1); string u = v(2) as string ?? "days"; if (!(d is DateTime) || !(k is decimal)) return null; var t = (DateTime)d; decimal m = (decimal)k; if (Math.Abs(m) > 100000) return null; try { return u.StartsWith("week") ? t.AddDays((double)m * 7).Date : u.StartsWith("month") ? t.AddMonths((int)m) : u.StartsWith("year") ? t.AddYears((int)m) : t.AddDays((double)m).Date; } catch (ArgumentOutOfRangeException) { return null; } }
                case "hoursbetween": { var x = v(0); var y = v(1); if (!(x is TimeSpan) || !(y is TimeSpan)) return null; decimal m = (decimal)((TimeSpan)y - (TimeSpan)x).TotalMinutes; return (m < 0 ? m + 1440 : m) / 60m; }          // from 7 pm to 1 am is 6
                case "yearly": { var d = v(0); return d is DateTime ? Yearly((DateTime)d) : (object)null; }          // the next time this day comes, today counts
                case "turns": { var d = v(0); return d is DateTime ? (decimal)(Yearly((DateTime)d).Year - ((DateTime)d).Year) : (object)null; }
                case "prev": return Before(a, s, r, more);
                case "linked": return Linked(a, s, r);
                case "lastlinked": return Newest(a, s, r);
                case "dayname": { var d = v(0); return d is DateTime ? ((DateTime)d).ToString("dddd", CultureInfo.CurrentCulture) : null; }
            }
            return null;
        }
        DateTime Yearly(DateTime d) { for (int y = Today.Year; ; y++) { var t = new DateTime(y, d.Month, Math.Min(d.Day, DateTime.DaysInMonth(y, d.Month))); if (t >= Today) return t; } }
        /// The entries by their day, then in the order they were typed in.
        public List<Row> ByDay(Sheet s) { List<Row> l; if (!days.TryGetValue(s, out l)) days[s] = l = InDays(s); return l; }
        List<Row> InDays(Sheet s) { string f = s.DateField; return f == "" ? s.Rows.ToList() : s.Rows.Select((r, i) => new { r, i, d = Value(s, r, f) }).OrderBy(x => (x.d as DateTime?) ?? DateTime.MinValue).ThenBy(x => x.i).Select(x => x.r).ToList(); }
        /// prev(reading): the same thing in the entry before this one by day. prev(km, car): the one before with the same car.
        object Before(List<Expr> a, Sheet s, Row r, IDictionary<string, object> more)
        {
            if (s == null || a.Count == 0) return null; if (s.DateField != "" && Value(s, r, s.DateField) == null) return null; var all = ByDay(s); object group = a.Count > 1 ? Work(a[1], s, r, more) : null;
            for (int i = all.IndexOf(r) - 1; i >= 0; i--) { if (s.DateField != "" && Value(s, all[i], s.DateField) == null) return null; if (a.Count > 1 && Expr.Order(Work(a[1], s, all[i], more), group) != 0) continue; var v = Work(a[0], s, all[i], more); if (v != null) return v; } return null;
        }
        /// linked(money, signed): added up over the entries of the other list that belong to this one.
        /// What the newest entry of another list that belongs to this one says.
        object Newest(List<Expr> a, Sheet s, Row r)
        {
            var o = a.Count == 2 && s != null ? Get(a[0].Word) : null; if (o == null) return null; var f = o.Fields.FirstOrDefault(x => x.Kind == "pick" && x.From == s.Id); if (f == null) return null; object last = null;
            foreach (var x in ByDay(o)) if (x[f.Id] == r.Id) { var v = Work(a[1], o, x); if (v != null) last = v; } return last;
        }
        object Linked(List<Expr> a, Sheet s, Row r)
        {
            var o = a.Count == 2 && s != null ? Get(a[0].Word) : null; if (o == null) return null; decimal sum = 0; foreach (var f in o.Fields.Where(x => x.Kind == "pick" && x.From == s.Id).Take(1)) foreach (var x in o.Rows.Where(x => x[f.Id] == r.Id)) { var v = Work(a[1], o, x); if (v is decimal) sum += (decimal)v; } return sum;
        }

        /// What the list shows: found, filtered, in order. sort = "" is the order the description asks for. An entry without a value stands at the end, either way round.
        public List<Row> View(Sheet s, string find = "", IDictionary<string, string> filter = null, string sort = "", bool down = false)
        {
            var words = (find ?? "").Split(new[] { ' ', ',' }, StringSplitOptions.RemoveEmptyEntries); if (string.IsNullOrEmpty(sort)) { sort = s.Order; down = s.Down; }
            var rows = s.Rows.Select((r, i) => new { r, i }).Where(x => words.All(w => s.Fields.Any(f => Text(s, x.r, f.Id).IndexOf(w, StringComparison.CurrentCultureIgnoreCase) >= 0))
                && (filter == null || filter.All(q => string.IsNullOrEmpty(q.Value) || (s.Get(q.Key).Kind == "pick" || s.Get(q.Key).Kind == "yesno" ? (x.r[q.Key] ?? "no") == q.Value : string.Equals(x.r[q.Key], q.Value, StringComparison.CurrentCultureIgnoreCase)))));
            if (string.IsNullOrEmpty(sort)) return rows.Select(x => x.r).ToList(); var with = rows.Select(x => new { x.r, x.i, v = Value(s, x.r, sort) }).ToList(); var by = Comparer<object>.Create(Expr.Order);
            var full = with.Where(x => x.v != null); return (down ? full.OrderByDescending(x => x.v, by).ThenByDescending(x => x.i) : full.OrderBy(x => x.v, by).ThenBy(x => x.i)).Concat(with.Where(x => x.v == null)).Select(x => x.r).ToList();
        }
        public DateTime From(string span) { var t = Today; if (span == "month") return new DateTime(t.Year, t.Month, 1); if (span == "year") return new DateTime(t.Year, 1, 1); if (span == "today") return t; return t.AddDays(-((7 + (int)t.DayOfWeek - (int)CultureInfo.CurrentCulture.DateTimeFormat.FirstDayOfWeek) % 7)); }
        DateTime To(string span) { var f = From(span); return span == "month" ? f.AddMonths(1) : span == "year" ? f.AddYears(1) : f.AddDays(span == "today" ? 1 : 7); }
        /// -> label and text, one for each group. Always over all entries, not only over what the search shows.
        public List<KeyValuePair<string, string>> Sums(Sheet s, Total t)
        {
            var o = new List<KeyValuePair<string, string>>(); string day = t.On != "" ? t.On : s.DateField; var rows = s.Rows.Where(r => t.Where == null || Expr.True(Work(t.Where, s, r))).ToList();
            if (t.In != "") { DateTime a = From(t.In), b = To(t.In); rows = rows.Where(r => { var d = Value(s, r, day) as DateTime?; return d.HasValue && d.Value >= a && d.Value < b; }).ToList(); }
            if (t.By == "") { var top = t.What == "first" && t.OfText != s.NameField ? View(s).FirstOrDefault(r => rows.Contains(r)) : null; o.Add(new KeyValuePair<string, string>(t.Label + (top == null ? "" : ": " + NameOf(s, top)), Said(t, s, rows, day))); return o; }
            if (t.By == "month")
            {
                foreach (var g in rows.Where(r => Value(s, r, day) is DateTime).GroupBy(r => { var d = (DateTime)Value(s, r, day); return new DateTime(d.Year, d.Month, 1); }).OrderByDescending(g => g.Key).Take(12)) o.Add(new KeyValuePair<string, string>(t.Label + " " + g.Key.ToString("Y", CultureInfo.CurrentCulture), Said(t, s, g.ToList(), day))); return o;
            }
            var f = s.Get(t.By); var src = f != null && f.Kind == "pick" ? Get(f.From) : null; var names = src != null ? View(src).Select(r => NameOf(src, r)).ToList() : f != null && f.Kind == "choice" ? f.Choices : rows.Select(r => Value(s, r, t.By) as string).Where(x => x != null).Distinct(StringComparer.CurrentCultureIgnoreCase).OrderBy(x => x, StringComparer.CurrentCultureIgnoreCase).ToList();
            foreach (string n in names.Distinct()) o.Add(new KeyValuePair<string, string>((t.Label == "" ? "" : t.Label + " ") + n, Said(t, s, rows.Where(r => string.Equals(Value(s, r, t.By) as string, n, StringComparison.CurrentCultureIgnoreCase)).ToList(), day))); return o;
        }
        public object Add(Total t, Sheet s, List<Row> rows, string day)
        {
            object v = Plain(t, s, rows, day); if (t.From == "") return v;          // what is left of a limit that stands there once
            object all = Kinds.Take(Once.First(x => x.Id == t.From), Single[t.From]); return all is decimal && v is decimal ? (object)((decimal)all - (decimal)v) : null;
        }
        object Plain(Total t, Sheet s, List<Row> rows, string day)
        {
            if (t.What == "first") { var top = View(s).FirstOrDefault(r => rows.Contains(r)); return top == null ? null : Work(t.Of, s, top); }
            if (t.What == "perday" || t.What == "perweek")
            {
                var on = rows.Select(r => Value(s, r, day) as DateTime?).Where(x => x.HasValue && x.Value <= Today).Select(x => x.Value).ToList(); if (on.Count == 0) return null; decimal n = (Today - on.Min()).Days + 1; rows = rows.Where(r => { var d = Value(s, r, day) as DateTime?; return d.HasValue && d.Value <= Today; }).ToList();
                return (t.Of == null ? rows.Count : rows.Select(r => Work(t.Of, s, r)).OfType<decimal>().Sum()) / n * (t.What == "perweek" ? 7 : 1);
            }
            if (t.What == "count") return (decimal)rows.Count; var v = rows.Select(r => new { r, v = Work(t.Of, s, r) }).Where(x => x.v != null).ToList(); if (t.What == "sum" && v.All(x => x.v is decimal)) return v.Sum(x => (decimal)x.v); if (v.Count == 0) return null;
            if (t.What == "highest") return v.Select(x => x.v).OrderByDescending(x => x, Comparer<object>.Create(Expr.Order)).First(); if (t.What == "lowest") return v.Select(x => x.v).OrderBy(x => x, Comparer<object>.Create(Expr.Order)).First();
            if (t.What == "latest") { var all = ByDay(s); return v.OrderBy(x => all.IndexOf(x.r)).Last().v; } if (!v.All(x => x.v is decimal)) return null; decimal sum = v.Sum(x => (decimal)x.v); if (t.What == "average") return sum / v.Count;
            if (t.What == "permonth") { var d = rows.Select(r => Value(s, r, day) as DateTime?).Where(x => x.HasValue).Select(x => x.Value).ToList(); if (d.Count < 2) return null; decimal days = (d.Max() - d.Min()).Days; return days < 1 ? (object)null : sum / days * 365.25m / 12m; }
            return null;
        }
        string Said(Total t, Sheet s, List<Row> rows, string day) { var v = Add(t, s, rows, day); return v == null ? t.What == "permonth" ? Lang.T("not enough entries yet") : "\u2013" : Kinds.Show(t.Kind, v, t.Unit, true); }
        /// The names of the entries that are due, in the order of the list.
        public bool Late(Sheet s, Row r) { return s.Remind != null && Expr.True(Work(s.Remind, s, r)); }
        /// one of them by chance, never the last one again as long as there is another
        public static string Lot(IList<string> ids, string last, Random by) { var l = ids.Count > 1 ? ids.Where(x => x != last).ToList() : ids.ToList(); return l.Count == 0 ? null : l[by.Next(l.Count)]; }
        public List<string> Due(Sheet s) { return s.Remind == null ? new List<string>() : View(s).Where(r => Expr.True(Work(s.Remind, s, r))).Select(r => Text(s, r, s.RemindShow == "" ? s.NameField : s.RemindShow)).ToList(); }
    }

    /// Boxes to fill in, results beside them that follow at once. Nothing is shown as long as something needed is missing or wrong.
    public class Reckoner
    {
        public readonly List<Field> Inputs; public readonly List<Worked> Results; readonly Book book; public Reckoner(Desc d, Book b) { Inputs = d.Parts("inputs").Select(x => new Field(x)).ToList(); Results = d.Parts("results").Select(x => new Worked(x)).ToList(); book = b; }
        public Dictionary<string, string> Now(IDictionary<string, string> typed, out string why)
        {
            var v = new Dictionary<string, object>(); var o = Results.ToDictionary(r => r.Id, r => ""); why = null;
            foreach (var f in Inputs) { string t; typed.TryGetValue(f.Id, out t); object x; string w; if (!Kinds.Read(f, t, out x, out w)) { if ((t ?? "").Trim() != "") why = w; return o; } v[f.Id] = x; }
            foreach (var r in Results) { var x = book.Work(r.Formula, null, null, v); v[r.Id] = x; o[r.Id] = Kinds.Show(r.Kind, x, r.Unit, true); } return o;
        }
    }

    /// Counts down to a moment, never by ticks. Stop keeps what is left, Start goes on; after the end Start begins the same time anew.
    public class Countdown
    {
        readonly Func<DateTime> now; TimeSpan whole, left; DateTime end; public bool Running { get; private set; } public bool Rang { get; private set; } public Countdown(Func<DateTime> now) { this.now = now; }
        public bool Set(decimal minutes) { if (minutes <= 0 || minutes > 5999) return false; whole = left = TimeSpan.FromSeconds((double)Math.Round(minutes * 60, 0, MidpointRounding.AwayFromZero)); Running = Rang = false; return whole > TimeSpan.Zero; }
        public void Start() { if (whole <= TimeSpan.Zero || Running) return; if (left <= TimeSpan.Zero) left = whole; Rang = false; end = now() + left; Running = true; }
        public void Stop() { if (Running) { left = Left; Running = false; } } public void Reset() { Running = Rang = false; left = whole; }
        public TimeSpan Left { get { if (!Running) return left; var t = end - now(); return t > TimeSpan.Zero ? t : TimeSpan.Zero; } }
        /// true once, in the moment the time is over
        public bool Over() { if (!Running || Left > TimeSpan.Zero) return false; Running = false; left = TimeSpan.Zero; Rang = true; return true; }
        public string Shown { get { int s = (int)Math.Ceiling(Left.TotalSeconds); return s / 60 + ":" + (s % 60).ToString("00"); } }
    }

    /// Steps of a timer that follow each other, in rounds.
    public static class Phases
    {
        public static int Whole(IList<int> secs, int rounds) { return secs.Sum() * rounds; }
        /// After so many seconds: which round, which step, how many seconds of it are left. Counted from 0; null = all done.
        public static int[] At(IList<int> secs, int rounds, double gone)
        {
            int all = secs.Sum(); if (all <= 0 || gone >= (double)all * rounds) return null; if (gone < 0) gone = 0; int r = (int)(gone / all); double rest = gone - (double)r * all;
            for (int i = 0; i < secs.Count; i++) { if (rest < secs[i]) return new[] { r, i, (int)Math.Ceiling(secs[i] - rest) }; rest -= secs[i]; }
            return new[] { r, secs.Count - 1, 0 };
        }
    }

    /// New names for the files of one folder. The preview is the plan, and exactly the plan is carried out.
    public static class Renamer
    {
        public static readonly string[] Pictures = { ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".heic", ".webp", ".tif", ".tiff", ".raw", ".dng", ".cr2", ".nef", ".arw" };
        public class Step { public string Old, New; }
        /// "photo 2" before "photo 10"
        public static int Natural(string a, string b)
        {
            var x = Regex.Matches(a, @"\d+|\D+"); var y = Regex.Matches(b, @"\d+|\D+"); for (int i = 0; i < Math.Min(x.Count, y.Count); i++) { string p = x[i].Value, q = y[i].Value; int c; if (char.IsDigit(p[0]) && char.IsDigit(q[0])) { p = p.TrimStart('0'); q = q.TrimStart('0'); c = p.Length != q.Length ? p.Length - q.Length : string.CompareOrdinal(p, q); } else c = string.Compare(p, q, StringComparison.OrdinalIgnoreCase); if (c != 0) return c; } return x.Count != y.Count ? x.Count - y.Count : string.CompareOrdinal(a, b);
        }
        static string End(string f) { int i = f.LastIndexOf('.'); return i > 0 ? f.Substring(i) : ""; }
        /// there = every name in the folder (files and folders). A number that belongs to a file which isn't renamed is left out, and said.
        public static List<Step> Plan(IEnumerable<string> files, IEnumerable<string> there, string name, int first, bool onlyPictures, out List<int> skipped, out string why)
        {
            skipped = new List<int>(); why = null; var o = new List<Step>(); name = (name ?? "").Trim(); if (name == "") { why = Lang.T("Please fill in: {0}.", Lang.T("New name")); return o; } if (name.IndexOfAny("\\/:*?\"<>|".ToCharArray()) >= 0 || name.Any(c => c < 32)) { why = Lang.T("A file name can't contain \\ / : * ? \" < > |"); return o; }
            var mine = files.Where(f => !onlyPictures || Pictures.Contains(End(f).ToLowerInvariant())).ToList(); mine.Sort(Natural); if (mine.Count == 0) { why = Lang.T("No matching files in this folder."); return o; }
            var stay = new HashSet<string>(there.Except(mine), StringComparer.OrdinalIgnoreCase); int n = first; foreach (string f in mine) { while (stay.Contains(name + " " + n + End(f))) { skipped.Add(n); n++; } o.Add(new Step { Old = f, New = name + " " + n + End(f) }); n++; } return o;
        }
        /// move(from, to) does the work. In two rounds, so that "Beach 1" can become "Beach 2" while there is one already. When something goes wrong, everything gets its old name back and the reason comes out.
        public static string Carry(List<Step> plan, Action<string, string> move)
        {
            var done = new List<Step>(); var todo = plan.Where(p => p.Old != p.New).ToList(); string mark = ".kryo-" + Guid.NewGuid().ToString("N").Substring(0, 8);
            try { for (int i = 0; i < todo.Count; i++) { var s = new Step { Old = todo[i].Old, New = i + mark }; move(s.Old, s.New); done.Add(s); } for (int i = 0; i < todo.Count; i++) { var s = new Step { Old = i + mark, New = todo[i].New }; move(s.Old, s.New); done.Add(s); } return null; }
            catch (Exception e) { for (int i = done.Count - 1; i >= 0; i--) try { move(done[i].New, done[i].Old); } catch (Exception) { } return e.Message; }
        }
        public static List<Step> Back(List<Step> plan) { return plan.Select(p => new Step { Old = p.New, New = p.Old }).ToList(); }
    }
}
