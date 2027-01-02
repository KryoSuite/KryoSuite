// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// The tested frame under every Windows program KryoSuite makes: start, modern look in light and dark, saving, dialogs, error handling.
// The program itself is in MainWindow.xaml (what it looks like) and MainWindow.xaml.cs (what it does). C# 5, .NET Framework 4.x, nothing to install.
using System; using System.Collections; using System.Collections.Generic; using System.ComponentModel; using System.Diagnostics; using System.IO; using System.Linq; using System.Reflection; using System.Runtime.InteropServices; using System.Text; using System.Threading.Tasks;
using System.Web.Script.Serialization; using System.Windows; using System.Windows.Controls; using System.Windows.Controls.Primitives; using System.Windows.Data; using System.Windows.Interop; using System.Windows.Markup; using System.Windows.Media; using System.Windows.Media.Imaging; using System.Windows.Threading;

namespace KryoApp
{
    public static class Frame
    {
        public static string Test;          // only while KryoSuite tries the program out: everything it writes goes into this folder
        internal static Window Loading;

        [STAThread]
        public static void Main()
        {
            string t = Environment.GetEnvironmentVariable("KRYO_TEST");
            if (!string.IsNullOrEmpty(t) && File.Exists(System.IO.Path.Combine(t, "kryo-test"))) { Test = t; RenderOptions.ProcessRenderMode = RenderMode.SoftwareOnly; System.Diagnostics.PresentationTraceSources.Refresh(); var b = System.Diagnostics.PresentationTraceSources.DataBindingSource; b.Switch.Level = System.Diagnostics.SourceLevels.Error; b.Listeners.Add(new Lost()); }
            AppDomain.CurrentDomain.UnhandledException += (s, e) => Oops(e.ExceptionObject as Exception, true);
            TaskScheduler.UnobservedTaskException += (s, e) => { e.SetObserved(); Note("errors.txt", Plain(e.Exception)); };
            var app = new Application { ShutdownMode = ShutdownMode.OnMainWindowClose };
            app.DispatcherUnhandledException += (s, e) => { e.Handled = true; Oops(e.Exception, false); };
            try
            {
                if (!KryoOne.First()) return;          // it is open already: that window comes to the front
                Directory.CreateDirectory(Store.Folder); Environment.CurrentDirectory = Store.Folder;
                FrameworkElement.LanguageProperty.OverrideMetadata(typeof(FrameworkElement), new FrameworkPropertyMetadata(XmlLanguage.GetLanguage(System.Globalization.CultureInfo.CurrentCulture.IetfLanguageTag)));          // dates and numbers as the PC writes them
                Look.Start(app); KryoTyped.Start();
                var w = new MainWindow(); app.MainWindow = w; Remember(w); Fit.Watch(w); w.Show(); KryoOne.Listen(w); if (Test != null) { Watch(w); w.Closing += (s, e) => { try { Table.Blank(w, Lost.Names); } catch (Exception) { } }; } app.Run();
            }
            catch (Exception e) { Oops(e, true); Environment.ExitCode = 3; }
            finally { KryoOne.Leave(); }
        }

        /// While it is tried out: remembers the names of properties that Windows looked for and didn't find. That alone is no fault.
        class Lost : System.Diagnostics.TraceListener
        {
            internal static readonly HashSet<string> Names = new HashSet<string>(); public override void Write(string s) { }
            public override void WriteLine(string s) { var m = System.Text.RegularExpressions.Regex.Match(s ?? "", "BindingExpression path error: '([^']+)' property not found"); if (m.Success) Names.Add(m.Groups[1].Value); }
        }

        internal static void Note(string file, string text) { if (Test == null) return; try { File.AppendAllText(System.IO.Path.Combine(Test, file), text.Replace("\r", "").Replace("\n", " \u00b6 ") + "\n", Encoding.UTF8); } catch (Exception) { } }

        internal static string Plain(Exception e)
        {
            while ((e is TargetInvocationException || e is AggregateException) && e.InnerException != null) e = e.InnerException;
            var x = e as XamlParseException; var inner = e; while (inner.InnerException != null) inner = inner.InnerException;
            string where = ""; foreach (string l in (inner.StackTrace ?? e.StackTrace ?? "").Split('\n')) { if (l.Contains("KryoApp.") && !l.Contains("KryoApp.Frame.") && !l.Contains("KryoApp.On.")) { where = " in " + l.Trim(); break; } }
            return e.GetType().Name + ": " + e.Message + (inner != e ? " (" + inner.GetType().Name + ": " + inner.Message + ")" : "") + (x != null && x.LineNumber > 0 ? " [xaml line " + x.LineNumber + "]" : "") + where;
        }

        static bool asking;
        static void Oops(Exception e, bool last)
        {
            if (e == null) return; Note("errors.txt", Plain(e)); if (Test != null) return;
            try { File.AppendAllText(System.IO.Path.Combine(Store.Folder, "errors.txt"), DateTime.Now.ToString("s") + "  " + Plain(e) + Environment.NewLine); } catch (Exception) { }
            if (asking) return; asking = true;
            try { MessageBox.Show("Something didn't work: " + e.Message + (last ? "" : "\n\nThe program is still open and you can carry on."), Store.Name, MessageBoxButton.OK, MessageBoxImage.Warning); } catch (Exception) { } finally { asking = false; }
        }

        /// The program's icon and name on top, unless the window has its own heading.
        static object Head(Window w, object content)
        {
            var c = content as FrameworkElement; string name = string.IsNullOrWhiteSpace(w.Title) ? Store.Name : w.Title; if (c == null || w.SizeToContent != SizeToContent.Manual || w.WindowStyle == WindowStyle.None || !double.IsNaN(w.Height) && w.Height < 260) return content;
            Func<object, IEnumerable<DependencyObject>> all = null; all = o => { var d = o as DependencyObject; return d == null ? new DependencyObject[0] : new[] { d }.Concat(LogicalTreeHelper.GetChildren(d).Cast<object>().SelectMany(x => all(x))); };
            foreach (var t in all(c).OfType<TextBlock>()) { string s = (t.Text ?? "").Trim(); if (s != "" && (string.Equals(s, name, StringComparison.OrdinalIgnoreCase) || string.Equals(s, Store.Name, StringComparison.OrdinalIgnoreCase) || t.FontSize >= 18 && s.Any(char.IsLetter) && !s.Any(char.IsDigit) && !s.EndsWith(":"))) return content; }
            var top = new StackPanel { Orientation = Orientation.Horizontal, Margin = new Thickness(20, 16, 20, 0) }; DockPanel.SetDock(top, Dock.Top);
            try { using (var s = Assembly.GetExecutingAssembly().GetManifestResourceStream("icon.ico")) if (s != null) { var f = BitmapDecoder.Create(s, BitmapCreateOptions.None, BitmapCacheOption.OnLoad).Frames.OrderBy(x => Math.Abs(x.PixelWidth - 64)).First(); var i = new Image { Source = f, Width = 30, Height = 30, Margin = new Thickness(0, 0, 12, 0) }; RenderOptions.SetBitmapScalingMode(i, BitmapScalingMode.HighQuality); top.Children.Add(i); } } catch (Exception) { }
            top.Children.Add(new TextBlock { Text = name, FontSize = 20, FontWeight = FontWeights.SemiBold, VerticalAlignment = VerticalAlignment.Center }); var d2 = new DockPanel(); d2.Children.Add(top); d2.Children.Add(c); if (!double.IsNaN(w.Height)) w.Height += 46; if (w.MinHeight > 0) w.MinHeight += 46; return d2;
        }

        static string Text(string name) { using (var s = Assembly.GetExecutingAssembly().GetManifestResourceStream(name)) using (var r = new StreamReader(s, Encoding.UTF8)) return r.ReadToEnd(); }
        internal static object Parse(string name) { return XamlReader.Parse(Text(name).Replace("@ME@", Assembly.GetExecutingAssembly().GetName().Name)); }

        /// Puts the window described in the .xaml file into this window (what InitializeComponent does).
        public static void Load(Window w, string file)
        {
            Loading = w; try
            {
                var from = (Window)Parse(file); var names = NameScope.GetNameScope(from);
                foreach (DictionaryEntry e in from.Resources) w.Resources[e.Key] = e.Value; foreach (var d in from.Resources.MergedDictionaries.ToList()) w.Resources.MergedDictionaries.Add(d);
                object content = from.Content; from.Content = null;
                var all = from.GetLocalValueEnumerator(); while (all.MoveNext())
                {
                    var p = all.Current.Property; if (p.ReadOnly || p == ContentControl.ContentProperty || p == NameScope.NameScopeProperty || p.Name == "Do" && p.OwnerType == typeof(On)) continue;
                    var b = BindingOperations.GetBindingBase(from, p); if (b != null) BindingOperations.SetBinding(w, p, b); else if (all.Current.Value is Expression) { var h = from.ReadLocalValue(p); w.SetValue(p, from.GetValue(p)); } else w.SetValue(p, all.Current.Value);
                }
                if (names != null) NameScope.SetNameScope(w, names);
                foreach (System.Windows.Input.InputBinding i in from.InputBindings) w.InputBindings.Add(i); foreach (System.Windows.Input.CommandBinding c in from.CommandBindings) w.CommandBindings.Add(c);
                w.Content = Head(w, content); string root = On.GetDo(from); if (!string.IsNullOrEmpty(root)) On.SetDo(w, root);
                Dress(w); from.Close();
            }
            finally { Loading = null; }
        }
        public static object Find(Window w, string name) { return w.FindName(name); }

        internal static void Dress(Window w)
        {
            Action<DependencyProperty, string> set = (p, key) => { if (w.ReadLocalValue(p) == DependencyProperty.UnsetValue) w.SetResourceReference(p, key); };
            set(Control.BackgroundProperty, "Back"); set(Control.ForegroundProperty, "Text"); if (w.ReadLocalValue(Control.FontFamilyProperty) == DependencyProperty.UnsetValue) w.FontFamily = new FontFamily("Segoe UI Variable Text, Segoe UI"); if (w.ReadLocalValue(Control.FontSizeProperty) == DependencyProperty.UnsetValue) w.FontSize = 14;
            w.UseLayoutRounding = true; TextOptions.SetTextFormattingMode(w, TextFormattingMode.Ideal); if (w.WindowStartupLocation == WindowStartupLocation.Manual && double.IsNaN(w.Left)) w.WindowStartupLocation = WindowStartupLocation.CenterScreen;
            w.SourceInitialized += (s, e) => Look.Bar(w);
        }

        static void Remember(Window w)
        {
            if (Test != null) { w.WindowStartupLocation = WindowStartupLocation.Manual; w.Left = 20; w.Top = 20; return; }
            var r = Store.Load<double[]>("window", null); if (r != null && r.Length == 5 && w.ResizeMode != ResizeMode.NoResize && w.SizeToContent == SizeToContent.Manual && r[2] > 120 && r[3] > 100) { var screen = new Rect(SystemParameters.VirtualScreenLeft, SystemParameters.VirtualScreenTop, SystemParameters.VirtualScreenWidth, SystemParameters.VirtualScreenHeight); if (screen.Contains(new Point(r[0] + 60, r[1] + 20))) { w.WindowStartupLocation = WindowStartupLocation.Manual; w.Left = r[0]; w.Top = r[1]; w.Width = r[2]; w.Height = r[3]; if (r[4] > 0) w.WindowState = WindowState.Maximized; } }
            w.Closed += (s, e) => { var b = w.RestoreBounds; if (!b.IsEmpty) Store.Save("window", new[] { b.Left, b.Top, b.Width, b.Height, w.WindowState == WindowState.Maximized ? 1.0 : 0.0 }); };
        }

        // only during KryoSuite's own try-out: a picture of the window when it asks for one
        /// The try-out presses and types from the inside: "press x y" or "type x y text" (from the outside Windows takes two seconds for each).
        /// What is to be read in the choices of a box, as somebody sees them; null = not all of them are there.
        static List<string> Inner(System.Windows.Controls.ComboBox c)
        {
            bool was = c.IsDropDownOpen; c.IsDropDownOpen = true; c.UpdateLayout(); var o = new List<string>();
            try { for (int i = 0; i < c.Items.Count; i++) { var x = c.ItemContainerGenerator.ContainerFromIndex(i) as FrameworkElement; if (x == null) return null; x.ApplyTemplate(); x.UpdateLayout(); string s = string.Join(" ", Words(x).Where(w => w != "")); o.Add(s); } } finally { c.IsDropDownOpen = was; }
            return o.Any(x => x == "") ? null : o;
        }
        static IEnumerable<string> Words(DependencyObject o) { var t = o as TextBlock; if (t != null) { yield return t.Text; yield break; } int n = o is Visual ? VisualTreeHelper.GetChildrenCount(o) : 0; for (int i = 0; i < n; i++) foreach (var x in Words(VisualTreeHelper.GetChild(o, i))) yield return x; }
        static void Hand()
        {
            string ask = System.IO.Path.Combine(Test, "do.ask"), answer = "no"; if (!File.Exists(ask)) return;
            try
            {
                string all = File.ReadAllText(ask, Encoding.UTF8); File.Delete(ask); if (all.StartsWith("cut") || all.StartsWith("small")) { answer = "yes\n" + Fit.Report(all.StartsWith("small")); throw new OperationCanceledException(); } if (all.StartsWith("show ")) { var f = Application.Current.MainWindow.FindName(all.Substring(5).Trim()) as FrameworkElement; if (f != null) { f.BringIntoView(); answer = "yes"; } throw new OperationCanceledException(); }
                var q = all.Split(new[] { ' ' }, 4); var at = new Point(double.Parse(q[1], System.Globalization.CultureInfo.InvariantCulture), double.Parse(q[2], System.Globalization.CultureInfo.InvariantCulture)); bool type = q[0] == "type"; Action act = null;
                foreach (var src in PresentationSource.CurrentSources.OfType<HwndSource>().Reverse())
                {
                    var root = src.RootVisual as UIElement; if (root == null || !root.IsVisible) continue; var win = root as Window; if (win == null && !(root.GetType().Name == "PopupRoot")) continue;
                    var v = root.InputHitTest(root.PointFromScreen(at)) as DependencyObject;
                    for (; v != null && act == null; v = v is Visual ? VisualTreeHelper.GetParent(v) : LogicalTreeHelper.GetParent(v))
                    {
                        var u = v as UIElement; if (u == null || !u.IsEnabled) continue; var box = u as System.Windows.Controls.TextBox;
                        if (q[0] == "choose")
                        {
                            var many = u as System.Windows.Controls.ComboBox; if (many == null) continue; var has = Inner(many); if (has == null) throw new OperationCanceledException(); string want = q.Length > 3 ? q[3].Trim() : ""; int at_ = has.FindIndex(x => string.Equals(x.Trim(), want, StringComparison.OrdinalIgnoreCase));
                            if (at_ < 0 && want != "") { var part = Enumerable.Range(0, has.Count).Where(n => System.Text.RegularExpressions.Regex.IsMatch(has[n], @"(?<!\w)" + System.Text.RegularExpressions.Regex.Escape(want) + @"(?!\w)", System.Text.RegularExpressions.RegexOptions.IgnoreCase)).ToList(); if (part.Count == 1) at_ = part[0]; }
                            if (at_ < 0) { answer = "it has: " + string.Join(" | ", has.Take(20)); throw new OperationCanceledException(); }
                            act = () => { many.Focus(); many.SelectedIndex = at_; }; break;
                        }
                        if (type) { if (box != null && !box.IsReadOnly) { string text = q.Length > 3 ? q[3] : ""; act = () => { box.Focus(); box.Text = text; }; } continue; }
                        if (u is System.Windows.Controls.ListBoxItem) { var i = (System.Windows.Controls.ListBoxItem)u; act = () => { var l = System.Windows.Controls.ItemsControl.ItemsControlFromItemContainer(i) as System.Windows.Controls.ListBox; int n = l == null || l.SelectionMode == System.Windows.Controls.SelectionMode.Multiple ? -1 : l.ItemContainerGenerator.IndexFromContainer(i); if (n >= 0) l.SelectedIndex = n; else i.IsSelected = true; }; break; }
                        if (!(u is System.Windows.Controls.Primitives.ButtonBase)) continue; var peer = System.Windows.Automation.Peers.UIElementAutomationPeer.CreatePeerForElement(u); if (peer == null) continue;
                        var a = peer.GetPattern(System.Windows.Automation.Peers.PatternInterface.Invoke) as System.Windows.Automation.Provider.IInvokeProvider; var b = peer.GetPattern(System.Windows.Automation.Peers.PatternInterface.Toggle) as System.Windows.Automation.Provider.IToggleProvider; var c = peer.GetPattern(System.Windows.Automation.Peers.PatternInterface.SelectionItem) as System.Windows.Automation.Provider.ISelectionItemProvider;
                        if (a != null) act = () => { u.Focus(); a.Invoke(); }; else if (b != null) act = u is System.Windows.Controls.Primitives.ToggleButton ? (Action)(() => typeof(System.Windows.Controls.Primitives.ButtonBase).GetMethod("OnClick", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic).Invoke(u, null)) : b.Toggle; /* as a mouse does it: Toggle alone never raises Click */ else if (c != null) act = c.Select;
                    }
                    if (act != null) break;
                }
                if (act != null) { answer = "yes"; Application.Current.Dispatcher.BeginInvoke(act); }
            }
            catch (OperationCanceledException) { }
            catch (Exception x) { Note("notes.txt", "hand: " + x.Message); }
            try { File.WriteAllText(System.IO.Path.Combine(Test, "do.new"), answer); File.Move(System.IO.Path.Combine(Test, "do.new"), System.IO.Path.Combine(Test, "do.done")); } catch (Exception) { }
        }

        static readonly HashSet<TextBlock> eyed = new HashSet<TextBlock>();
        static IEnumerable<TextBlock> Texts(DependencyObject o) { if (o is ItemsControl) yield break; int n = o is Visual ? VisualTreeHelper.GetChildrenCount(o) : 0; for (int i = 0; i < n; i++) { var c = VisualTreeHelper.GetChild(o, i); var t = c as TextBlock; if (t != null && t.Name != "" && t.TemplatedParent == null) yield return t; foreach (var x in Texts(c)) yield return x; } }
        static void Eye(Window w)
        {
            foreach (var t in Texts(w).ToList()) if (eyed.Add(t))
            {
                var b = t; string shown = b.Text; var known = new HashSet<string> { shown }; var between = new List<string>(); bool waiting = false;
                System.ComponentModel.DependencyPropertyDescriptor.FromProperty(TextBlock.TextProperty, typeof(TextBlock)).AddValueChanged(b, (s, e) =>
                {
                    if (typing > 0) known.Add(b.Text); else between.Add(b.Text); if (waiting) return; waiting = true; b.Dispatcher.BeginInvoke(DispatcherPriority.Loaded, new Action(() =>
                    {
                        waiting = false; string now = b.Text, lost = between.LastOrDefault(x => !string.IsNullOrWhiteSpace(x) && !known.Contains(x) && !x.TrimEnd().EndsWith("...") && !x.TrimEnd().EndsWith("\u2026")); between.Clear(); known.Add(now);
                        if (string.IsNullOrWhiteSpace(now) && lost != null && Said.Add(b.Name)) Note("errors.txt", "WIPED: \"" + (lost.Length > 60 ? lost.Substring(0, 60) : lost) + "\" is written into " + b.Name + " and taken away again in the same moment, so nobody ever sees it");
                    }));
                });
            }
        }
        static readonly HashSet<string> Said = new HashSet<string>(); static int typing;          // inside a TextChanged: what is written there is a hint that comes and goes with the box
        static void Watch(Window w)
        {
            EventManager.RegisterClassHandler(typeof(System.Windows.Controls.TextBox), System.Windows.Controls.Primitives.TextBoxBase.TextChangedEvent, new TextChangedEventHandler((s, e) => typing++)); EventManager.RegisterClassHandler(typeof(Window), System.Windows.Controls.Primitives.TextBoxBase.TextChangedEvent, new TextChangedEventHandler((s, e) => { if (typing > 0) typing--; }), true);
            Eye(w); var eye = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(700) }; eye.Tick += (s, e) => { foreach (Window x in Application.Current.Windows) Eye(x); }; eye.Start();
            var t = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(40) }; t.Tick += (s, e) =>
            {
                Hand(); string ask = System.IO.Path.Combine(Test, "picture.ask"); if (!File.Exists(ask)) return;
                try
                {
                    var win = Application.Current.Windows.OfType<Window>().Where(x => x.IsVisible).OrderBy(x => x.IsActive ? 1 : 0).LastOrDefault() ?? w; string to = System.IO.Path.Combine(Test, File.ReadAllText(ask).Trim()); File.Delete(ask);
                    var c = (FrameworkElement)VisualTreeHelper.GetChild(win, 0); var size = new Size(Math.Max(1, c.ActualWidth), Math.Max(1, c.ActualHeight)); var bmp = new RenderTargetBitmap((int)size.Width, (int)size.Height, 96, 96, PixelFormats.Pbgra32);
                    var dv = new DrawingVisual(); using (var dc = dv.RenderOpen()) { dc.DrawRectangle(win.Background ?? Brushes.White, null, new Rect(size)); dc.DrawRectangle(new VisualBrush(c) { Stretch = Stretch.None, AlignmentX = AlignmentX.Left, AlignmentY = AlignmentY.Top }, null, new Rect(size)); }
                    bmp.Render(dv); var enc = new PngBitmapEncoder(); enc.Frames.Add(BitmapFrame.Create(bmp)); using (var f = File.Create(to + ".part")) enc.Save(f); File.Move(to + ".part", to);
                }
                catch (Exception x) { Note("notes.txt", "picture: " + x.Message); }
            }; t.Start();
        }
    }

    /// Small helpers for .xaml: events by name (also inside lists), a grey hint in an empty text box, round corners, gaps.
    public class On : DependencyObject
    {
        public static readonly DependencyProperty DoProperty = DependencyProperty.RegisterAttached("Do", typeof(string), typeof(On), new PropertyMetadata(null, Wire));
        public static string GetDo(DependencyObject o) { return (string)o.GetValue(DoProperty); } public static void SetDo(DependencyObject o, string v) { o.SetValue(DoProperty, v); }
        public static readonly DependencyProperty HintProperty = DependencyProperty.RegisterAttached("Hint", typeof(string), typeof(On), new PropertyMetadata(""));
        public static string GetHint(DependencyObject o) { return (string)o.GetValue(HintProperty); } public static void SetHint(DependencyObject o, string v) { o.SetValue(HintProperty, v); }
        public static readonly DependencyProperty RoundProperty = DependencyProperty.RegisterAttached("Round", typeof(CornerRadius), typeof(On), new PropertyMetadata(new CornerRadius(6)));
        public static CornerRadius GetRound(DependencyObject o) { return (CornerRadius)o.GetValue(RoundProperty); } public static void SetRound(DependencyObject o, CornerRadius v) { o.SetValue(RoundProperty, v); }
        public static readonly DependencyProperty GapProperty = DependencyProperty.RegisterAttached("Gap", typeof(double), typeof(On), new PropertyMetadata(0.0, (o, e) => { var p = o as Panel; if (p == null) return; RoutedEventHandler f = (s, a) => { var sp = p as StackPanel; bool across = sp != null && sp.Orientation == Orientation.Horizontal || p is WrapPanel; double g = GetGap(p); for (int i = 0; i < p.Children.Count; i++) { var c = p.Children[i] as FrameworkElement; if (c == null || c.ReadLocalValue(FrameworkElement.MarginProperty) != DependencyProperty.UnsetValue) continue; bool end = i == p.Children.Count - 1; c.Margin = across ? new Thickness(0, 0, end ? 0 : g, p is WrapPanel ? g : 0) : new Thickness(0, 0, 0, end ? 0 : g); } }; p.Loaded += f; }));
        public static double GetGap(DependencyObject o) { return (double)o.GetValue(GapProperty); } public static void SetGap(DependencyObject o, double v) { o.SetValue(GapProperty, v); }

        public static readonly DependencyProperty ColumnsProperty = DependencyProperty.RegisterAttached("Columns", typeof(string), typeof(On), new PropertyMetadata(null, (o, e) => Table.Make(o as ListView, (string)e.NewValue)));
        public static string GetColumns(DependencyObject o) { return (string)o.GetValue(ColumnsProperty); } public static void SetColumns(DependencyObject o, string v) { o.SetValue(ColumnsProperty, v); }
        public static readonly DependencyProperty TickedProperty = DependencyProperty.RegisterAttached("Ticked", typeof(string), typeof(On), new PropertyMetadata(""));
        public static string GetTicked(DependencyObject o) { return (string)o.GetValue(TickedProperty); } public static void SetTicked(DependencyObject o, string v) { o.SetValue(TickedProperty, v); }
        public static readonly DependencyProperty SortProperty = DependencyProperty.RegisterAttached("Sort", typeof(string), typeof(On), new PropertyMetadata("", (o, e) => Table.Order(o as ItemsControl, (string)e.NewValue)));
        public static string GetSort(DependencyObject o) { return (string)o.GetValue(SortProperty); } public static void SetSort(DependencyObject o, string v) { o.SetValue(SortProperty, v); }
        public static readonly DependencyProperty EmptyProperty = DependencyProperty.RegisterAttached("Empty", typeof(string), typeof(On), new PropertyMetadata(""));
        public static string GetEmpty(DependencyObject o) { return (string)o.GetValue(EmptyProperty); } public static void SetEmpty(DependencyObject o, string v) { o.SetValue(EmptyProperty, v); }
        public static readonly DependencyProperty IconProperty = DependencyProperty.RegisterAttached("Icon", typeof(string), typeof(On), new PropertyMetadata(""));
        public static string GetIcon(DependencyObject o) { return (string)o.GetValue(IconProperty); } public static void SetIcon(DependencyObject o, string v) { o.SetValue(IconProperty, v); }
        // set by the theme: every text goes through Say.Right, every button and search box finds its icon
        public static readonly DependencyProperty SaidProperty = DependencyProperty.RegisterAttached("Said", typeof(string), typeof(On), new PropertyMetadata("", (o, e) => { var t = o as TextBlock; string s = e.NewValue as string, r = Say.Right(s); if (t == null) return; if (Frame.Test != null) { string own = System.Windows.Automation.AutomationProperties.GetItemStatus(t); if (own != "" && s != Say.Right(own)) System.Windows.Automation.AutomationProperties.SetItemStatus(t, ""); } if (r != s && t.Inlines.Count < 2) t.Dispatcher.BeginInvoke(DispatcherPriority.DataBind, new Action(() => { if (t.Text != s || Entry(t)) return; if (Frame.Test != null) System.Windows.Automation.AutomationProperties.SetItemStatus(t, s); t.SetCurrentValue(TextBlock.TextProperty, r); })); }));
        static bool Entry(DependencyObject o) { while (o != null && !(o is ListBoxItem) && !(o is DataGridRow) && !(o is TreeViewItem)) o = VisualTreeHelper.GetParent(o); return o != null; }          // what a person typed in stays as they wrote it
        public static string GetSaid(DependencyObject o) { return (string)o.GetValue(SaidProperty); } public static void SetSaid(DependencyObject o, string v) { o.SetValue(SaidProperty, v); }
        static readonly DependencyProperty GivenProperty = DependencyProperty.RegisterAttached("Given", typeof(string), typeof(On), new PropertyMetadata(""));
        public static readonly DependencyProperty LabelProperty = DependencyProperty.RegisterAttached("Label", typeof(object), typeof(On), new PropertyMetadata(null, (o, e) => Pick((FrameworkElement)o)));          // Start turns into Pause: so does its icon
        public static object GetLabel(DependencyObject o) { return o.GetValue(LabelProperty); } public static void SetLabel(DependencyObject o, object v) { o.SetValue(LabelProperty, v); }
        public static readonly DependencyProperty AutoProperty = DependencyProperty.RegisterAttached("Auto", typeof(bool), typeof(On), new PropertyMetadata(false, (o, e) => { var f = o as FrameworkElement; if (f != null && true.Equals(e.NewValue)) f.Loaded += (s, a) => Pick(f); }));
        public static bool GetAuto(DependencyObject o) { return (bool)o.GetValue(AutoProperty); } public static void SetAuto(DependencyObject o, bool v) { o.SetValue(AutoProperty, v); }
        static readonly bool drawn = Fonts.SystemFontFamilies.Any(x => x.Source == "Segoe MDL2 Assets" || x.Source == "Segoe Fluent Icons");
        static readonly string[] icons = { "reset|refresh|start over|zur\u00fccksetzen|reiniciar|r\u00e9initialiser", "\uE72C", "add|new|create|hinzuf\u00fcgen|neu|a\u00f1adir|agregar|nuevo|ajouter|nouveau", "\uE710", "delete|remove|l\u00f6schen|entfernen|eliminar|borrar|quitar|supprimer|enlever", "\uE74D", "save|speichern|guardar|enregistrer", "\uE74E", "edit|change|\u00e4ndern|cambiar|rename|bearbeiten|umbenennen|editar|modifier", "\uE70F", "search|find|suchen|buscar|chercher", "\uE721", "done|given back|returned|mark|erledigt|fertig|hecho|devuelto|fait|rendu", "\uE73E", "start|play|resume|weiter|empezar|iniciar|d\u00e9marrer", "\uE768", "pause|pausa", "\uE769", "stop|stopp|parar", "\uE71A", "undo|r\u00fcckg\u00e4ngig|deshacer|annuler", "\uE7A7", "copy|kopieren|copiar|copier", "\uE8C8", "print|drucken|imprimir|imprimer", "\uE749", "export|exportieren|exportar|exporter", "\uEDE1", "open|choose folder|\u00f6ffnen|abrir|ouvrir", "\uE8E5" };
        static void Pick(FrameworkElement f)
        {
            if (!drawn || GetIcon(f) != (string)f.GetValue(GivenProperty)) return; var b = f as Button; string s = b != null ? b.Content as string : f is System.Windows.Controls.TextBox && System.Text.RegularExpressions.Regex.IsMatch(f.Name + " " + GetHint(f), @"(?i)search|filter|suche|busca|cherche|recherche") ? "search" : null; string icon = "";
            if (!string.IsNullOrEmpty(s) && s.Length <= 28 && (b == null || double.IsNaN(b.Width) || b.Width >= 60)) for (int i = 0; i < icons.Length; i += 2) if (System.Text.RegularExpressions.Regex.IsMatch(s.Trim('_', ' '), @"(?i)^(" + icons[i] + @")\b")) { icon = icons[i + 1]; break; }
            f.SetValue(GivenProperty, icon); SetIcon(f, icon);
        }

        static void Wire(DependencyObject o, DependencyPropertyChangedEventArgs e)
        {
            if (e.NewValue == null) return;
            foreach (string one in ((string)e.NewValue).Split(';'))
            {
                var q = one.Split(':'); if (q.Length != 2) continue;
                Window target = null; MethodInfo m = null; var windows = new List<Window>(); if (Frame.Loading != null) windows.Add(Frame.Loading); if (Application.Current != null) windows.AddRange(Application.Current.Windows.OfType<Window>().OrderByDescending(x => x.IsActive));
                foreach (var w in windows) { m = w.GetType().GetMethod(q[1], BindingFlags.Instance | BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic); if (m != null) { target = w; break; } }
                if (o is Window && o.GetType() == typeof(Window)) return;      // the pattern window; the real one is wired right after it
                if (m == null) throw new Exception("There is no method " + q[1] + " for " + q[0]);
                var ev = o.GetType().GetEvent(q[0]);
                if (ev != null) ev.AddEventHandler(o, m.IsStatic ? Delegate.CreateDelegate(ev.EventHandlerType, m) : Delegate.CreateDelegate(ev.EventHandlerType, target, m));
                else
                {       // MouseLeftButtonDown.. exist everywhere; ButtonBase.Click on a panel does not
                    var re = EventManager.GetRoutedEvents().FirstOrDefault(x => x.Name == q[0].Split('.').Last()); var u = o as UIElement; if (re == null || u == null) throw new Exception(o.GetType().Name + " has no event " + q[0]);
                    u.AddHandler(re, Delegate.CreateDelegate(re.HandlerType, target, m));
                }
            }
        }
    }

    /// Words and dates the way the PC writes them: Say.Count(3, "book", "books"), Say.Date(day), Say.Money(12.5).
    public static class Say
    {
        public static string Count(double n, string one, string many) { return n.ToString("#,0.##") + " " + (n == 1 ? one : many); }
        public static string Date(DateTime d) { return d == DateTime.MinValue ? "" : d.ToString("d"); }
        public static string Date(DateTime? d) { return d.HasValue ? Date(d.Value) : ""; }
        public static string Money(double n) { return n.ToString("C"); }
        public static string Money(decimal n) { return n.ToString("C"); }
        public static string Nothing { get { switch (System.Globalization.CultureInfo.CurrentUICulture.TwoLetterISOLanguageName) { case "de": return "Hier ist noch nichts."; case "es": return "Aqu\u00ed no hay nada todav\u00eda."; case "fr": return "Rien ici pour l\u2019instant."; case "it": return "Qui non c\u2019\u00e8 ancora niente."; case "pt": return "Ainda n\u00e3o h\u00e1 nada aqui."; case "nl": return "Hier staat nog niets."; default: return "Nothing here yet."; } } }
        /// "1 chores" -> "1 chore", "3 book(s)" -> "3 books". Only where the text is such a count and nothing else: "1 chores", "1 chores, 0 due", "1 books out". Never in a sentence ("Player 1 wins!"); in doubt it stays.
        internal static string Right(string s)
        {
            if (string.IsNullOrEmpty(s) || s.Length > 200) return s;
            s = System.Text.RegularExpressions.Regex.Replace(s, @"(?<![\d.,:/\-])(\d[\d.,]*) (\p{L}+)\((s|es|n|en|e)\)", m => m.Groups[1].Value + " " + m.Groups[2].Value + (m.Groups[1].Value == "1" ? "" : m.Groups[3].Value));
            return s.Length > 60 ? s : System.Text.RegularExpressions.Regex.Replace(s, @"^1 (\p{Ll}{3,}s)(?=$|[,;.)]| (?:out|left|due|done|saved|found|open|missing|selected|overdue|today|in total|on the list|in the list|to go|to do)\b)", m => "1 " + One(m.Groups[1].Value));
        }
        static string One(string w)
        {
            if (System.Text.RegularExpressions.Regex.IsMatch(w, "(ss|us|is|as|os|ous)$|^(series|species|news|means|lens|always|does|goes|this|sometimes|plus|minus|less|gross|its|mars|wins|starts|eines|anderes|alles|jedes)$")) return w;
            if (System.Text.RegularExpressions.Regex.IsMatch(w, "(x|ch|sh|ss)es$")) return w.Substring(0, w.Length - 2);
            return System.Text.RegularExpressions.Regex.IsMatch(w, "[^aeiou]ies$") && !System.Text.RegularExpressions.Regex.IsMatch(w, "^(movies|cookies|calories|pies|ties|zombies|selfies|smoothies|brownies)$") ? w.Substring(0, w.Length - 3) + "y" : w.Substring(0, w.Length - 1);
        }
    }

    /// "1.234" can be a thousand and more, or a little more than one. What a person typed is read the way this PC writes numbers, and under the box stands for a moment how it was understood.
    public static class KryoTyped
    {
        static readonly DependencyProperty Own = DependencyProperty.RegisterAttached("Own", typeof(string), typeof(KryoTyped), new PropertyMetadata(null)); static ToolTip open; static string shown; static readonly List<WeakReference> boxes = new List<WeakReference>();          // only the boxes a person typed into: a list of thousands of prices is read without looking through any window
        internal static void Start()          // typed or pasted: the box is the one in use when its text changes. What the program puts in is none of that.
        {
            EventManager.RegisterClassHandler(typeof(TextBox), TextBoxBase.TextChangedEvent, new TextChangedEventHandler((o, e) => { var b = o as TextBox; if (b == null) return; bool typed = b.IsKeyboardFocused; b.SetValue(Own, typed ? b.Text : null); boxes.RemoveAll(x => x.Target == null || x.Target == b); if (typed) { boxes.Add(new WeakReference(b)); shown = null; } if (open != null && open.PlacementTarget == b) { open.IsOpen = false; open = null; } }));
        }
        internal static TextBox Box(string s)
        {
            var a = Application.Current; if (a == null || !a.Dispatcher.CheckAccess()) return null; foreach (var x in boxes) { var b = x.Target as TextBox; if (By(b) && b.IsVisible && b.Text.Trim() == s) return b; } return null;
        }
        internal static bool By(TextBox b) { return b != null && (string)b.GetValue(Own) == b.Text; }
        internal static string Said(string typed, string plain, char sign, bool part)
        {
            string digits = plain.Replace(sign.ToString(), ""); if (!part) return Store.Words("{0} ist hier {1}", "{0} es aqu\u00ed {1}", "{0} vaut ici {1}", "{0} qui \u00e8 {1}", "{0} is {1} here").Replace("{0}", typed).Replace("{1}", digits);
            int one = int.Parse(plain.Substring(0, plain.IndexOf(sign)), System.Globalization.CultureInfo.InvariantCulture);
            return Store.Words("{0} ist hier eine Zahl zwischen {1} und {2}", "{0} es aqu\u00ed un n\u00famero entre {1} y {2}", "{0} est ici un nombre entre {1} et {2}", "{0} qui \u00e8 un numero tra {1} e {2}", "{0} is a number between {1} and {2} here").Replace("{0}", typed).Replace("{1}", one.ToString()).Replace("{2}", (one + 1).ToString());
        }
        internal static void Show(TextBox b, string typed, string plain, char sign, bool part)
        {
            if (b == null) return; string w = Said(typed, plain, sign, part); if (Frame.Test != null) { Frame.Note("read.txt", w); return; } if (shown == w) return;          // said once for what stands there
            try
            {
                if (open != null) open.IsOpen = false; shown = w; var t = open = new ToolTip { Content = w, PlacementTarget = b, Placement = PlacementMode.Bottom, StaysOpen = true, IsOpen = true };
                var k = new DispatcherTimer { Interval = TimeSpan.FromSeconds(6) }; k.Tick += (o, e) => { k.Stop(); t.IsOpen = false; }; k.Start();
            }
            catch (Exception) { }
        }
    }

    /// Reads a number the way a person writes it: 10,50 and 10.50, 1.234,56 and 1,234.56, with a currency sign, spaces or %. The program's own decimal.TryParse and the others come here by themselves.
    /// Only "1,234" can mean two things: it is read the way the program asks for, else the way this PC writes numbers, so what is shown afterwards is what was meant. Never a hundred times too much without a word: what fits no way of writing is no number.
    public static class KryoNum
    {
        public static bool Read(string s, out decimal n, IFormatProvider p = null)
        {
            n = 0; if (s == null) return false; s = s.Trim(); if (s == "" || s.Length > 60) return false; bool minus = false;
            if (s[0] == '(' && s[s.Length - 1] == ')') { minus = true; s = s.Substring(1, s.Length - 2); }
            string typed = s;
            s = System.Text.RegularExpressions.Regex.Replace(s, @"(?<![\d.,])\d{1,3}(?:[\s\u00a0\u202f\u2009'\u2019]\d{3})+(?!\d)", m => System.Text.RegularExpressions.Regex.Replace(m.Value, @"\D", ""));          // 1 234 567
            if (System.Text.RegularExpressions.Regex.IsMatch(s, @"\d[\s\u00a0\u202f\u2009'\u2019]+\d")) return false;          // "12 50": twelve and a half or a thousand two hundred and fifty? Nobody knows, so it is no number
            s = System.Text.RegularExpressions.Regex.Replace(s, @"[\s\u00a0\u202f\u2009'\u2019]|\p{Sc}|%|(?<![a-z])(?:eur|euros?|usd|dollars?|gbp|chf|kr|z\u0142)\.?(?![a-z])", "", System.Text.RegularExpressions.RegexOptions.IgnoreCase); s = s.Replace('\u2212', '-').Replace('\u2013', '-');
            if (s.EndsWith(",-") || s.EndsWith(".-")) s = s.Substring(0, s.Length - 2);          // "12,-"
            if (s.StartsWith("-")) { minus = !minus; s = s.Substring(1); } else if (s.StartsWith("+")) s = s.Substring(1); else if (s.EndsWith("-")) { minus = !minus; s = s.Substring(0, s.Length - 1); }
            if (s == "" || !System.Text.RegularExpressions.Regex.IsMatch(s, @"^[0-9.,]*[0-9][0-9.,]*$")) return false;
            int dot = s.LastIndexOf('.'), comma = s.LastIndexOf(','); char part = '\0', group = '\0';          // what stands before the cents, what stands between the thousands
            if (dot >= 0 && comma >= 0) { part = dot > comma ? '.' : ','; group = part == '.' ? ',' : '.'; }
            else if (dot >= 0 || comma >= 0)
            {
                char c = dot >= 0 ? '.' : ','; int at = Math.Max(dot, comma);
                if (s.IndexOf(c) != at) group = c;          // 1.234.567
                else if (s.Length - at - 1 != 3 || at == 0 || at > 3 || s[0] == '0') part = c;
                else { var f = System.Globalization.NumberFormatInfo.GetInstance(p); TextBox box = KryoTyped.Box(typed); if (p == System.Globalization.CultureInfo.InvariantCulture && (c == ',' || KryoTyped.By(box))) f = System.Globalization.NumberFormatInfo.CurrentInfo; if (f.NumberDecimalSeparator == c.ToString()) part = c; else group = c; KryoTyped.Show(box, typed, s, c, part == c); }          // 1,234
            }
            string whole = part == '\0' ? s : s.Substring(0, s.LastIndexOf(part)), rest = part == '\0' ? "" : s.Substring(s.LastIndexOf(part) + 1); if (part != '\0' && whole.IndexOf(part) >= 0 || rest.IndexOfAny(new[] { '.', ',' }) >= 0) return false;
            if (group != '\0' && whole.IndexOf(group) >= 0) { if (!System.Text.RegularExpressions.Regex.IsMatch(whole, @"^\d{1,3}(?:[.,]\d{3})+$")) return false; whole = whole.Replace(group.ToString(), ""); }
            if (!decimal.TryParse((whole == "" ? "0" : whole) + (rest == "" ? "" : "." + rest), System.Globalization.NumberStyles.AllowDecimalPoint, System.Globalization.CultureInfo.InvariantCulture, out n)) return false;
            if (minus) n = -n; return true;
        }
        static bool Whole(string s, out decimal n)          // people, pieces, minutes: 1,234 and 1.234 are a thousand here, 10,50 is no whole number
        {
            string t = (s ?? "").Trim(); if (System.Text.RegularExpressions.Regex.IsMatch(t, @"^-?[1-9]\d{0,2}(?:[.,]\d{3})+$")) t = t.Replace(".", "").Replace(",", ""); return Read(t, out n) && n == Math.Truncate(n);
        }
        public static bool TryParse(string s, out decimal n) { return Read(s, out n); }
        public static bool TryParse(string s, out double n) { return Double(s, null, out n); }
        static bool Double(string s, IFormatProvider p, out double n) { decimal d; if (Read(s, out d, p)) { n = (double)d; return true; } return double.TryParse((s ?? "").Replace(',', '.'), System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out n) && System.Text.RegularExpressions.Regex.IsMatch(s, @"^\s*[+-]?\d+(?:[.,]\d+)?[eE][+-]?\d+\s*$"); }
        public static bool TryParse(string s, out float n) { double d; bool ok = TryParse(s, out d); n = (float)d; return ok; }
        public static bool TryParse(string s, out int n) { decimal d; n = 0; if (!Whole(s, out d) || d > int.MaxValue || d < int.MinValue) return false; n = (int)d; return true; }
        public static bool TryParse(string s, out long n) { decimal d; n = 0; if (!Whole(s, out d) || d > long.MaxValue || d < long.MinValue) return false; n = (long)d; return true; }
        static bool Hex(System.Globalization.NumberStyles y) { return (y & System.Globalization.NumberStyles.AllowHexSpecifier) != 0; }
        public static bool TryParse(string s, System.Globalization.NumberStyles y, IFormatProvider p, out decimal n) { return Read(s, out n, p); }
        public static bool TryParse(string s, System.Globalization.NumberStyles y, IFormatProvider p, out double n) { return Double(s, p, out n); }
        public static bool TryParse(string s, System.Globalization.NumberStyles y, IFormatProvider p, out float n) { double d; bool ok = Double(s, p, out d); n = (float)d; return ok; }
        public static bool TryParse(string s, System.Globalization.NumberStyles y, IFormatProvider p, out int n) { return Hex(y) ? int.TryParse(s, y, p, out n) : TryParse(s, out n); }
        public static bool TryParse(string s, System.Globalization.NumberStyles y, IFormatProvider p, out long n) { return Hex(y) ? long.TryParse(s, y, p, out n) : TryParse(s, out n); }
    }

    /// All files under a folder. A folder Windows doesn't open is skipped instead of ending the whole search; Skipped says how many there were. The program's own Directory.GetFiles(..., AllDirectories) comes here by itself.
    public static class KryoFiles
    {
        public static int Skipped;
        static IEnumerable<string> Walk(string root, string pattern, bool folders)
        {
            Skipped = 0; Directory.GetFileSystemEntries(root); var open = new Stack<string>(); open.Push(root);          // the folder that was chosen has to open
            while (open.Count > 0)
            {
                string d = open.Pop(); string[] files, subs; try { subs = Directory.GetDirectories(d); files = folders ? Directory.GetDirectories(d, pattern) : Directory.GetFiles(d, pattern); }
                catch (UnauthorizedAccessException) { Skipped++; continue; } catch (IOException) { Skipped++; continue; } catch (System.Security.SecurityException) { Skipped++; continue; }
                foreach (string f in files) yield return f;
                foreach (string s in subs.Reverse()) { try { if ((File.GetAttributes(s) & FileAttributes.ReparsePoint) != 0) continue; } catch (Exception) { Skipped++; continue; } open.Push(s); }          // a link could lead round in a circle
            }
        }
        public static string[] GetFiles(string d) { return Directory.GetFiles(d); } public static string[] GetFiles(string d, string p) { return Directory.GetFiles(d, p); }
        public static string[] GetFiles(string d, string p, SearchOption o) { return o == SearchOption.AllDirectories ? Walk(d, p, false).ToArray() : Directory.GetFiles(d, p); }
        public static IEnumerable<string> EnumerateFiles(string d) { return Directory.EnumerateFiles(d); } public static IEnumerable<string> EnumerateFiles(string d, string p) { return Directory.EnumerateFiles(d, p); }
        public static IEnumerable<string> EnumerateFiles(string d, string p, SearchOption o) { return o == SearchOption.AllDirectories ? Walk(d, p, false) : Directory.EnumerateFiles(d, p); }
        public static string[] GetDirectories(string d) { return Directory.GetDirectories(d); } public static string[] GetDirectories(string d, string p) { return Directory.GetDirectories(d, p); }
        public static string[] GetDirectories(string d, string p, SearchOption o) { return o == SearchOption.AllDirectories ? Walk(d, p, true).ToArray() : Directory.GetDirectories(d, p); }
        public static IEnumerable<string> EnumerateDirectories(string d) { return Directory.EnumerateDirectories(d); } public static IEnumerable<string> EnumerateDirectories(string d, string p) { return Directory.EnumerateDirectories(d, p); }
        public static IEnumerable<string> EnumerateDirectories(string d, string p, SearchOption o) { return o == SearchOption.AllDirectories ? Walk(d, p, true) : Directory.EnumerateDirectories(d, p); }
        public static FileInfo[] AllFiles(this DirectoryInfo d, string p, SearchOption o) { return GetFiles(d.FullName, p, o).Select(x => new FileInfo(x)).ToArray(); }
    }

    /// k:On.Columns="Title; Who has it=Borrower; Since=LentSince; Price=Cost:C" makes a table of a ListView: headings, widths that fit, numbers on the right, dates as the PC writes them.
    internal class Table : IValueConverter
    {
        string format; bool tip;
        public object Convert(object v, Type t, object p, System.Globalization.CultureInfo c)
        {
            string s = Text(v, format); return tip ? (s.Length > 28 ? s : null) : (object)s;
        }
        public object ConvertBack(object v, Type t, object p, System.Globalization.CultureInfo c) { return Binding.DoNothing; }
        static bool Stars(string f) { return string.Equals(f, "stars", StringComparison.OrdinalIgnoreCase); }
        internal static string Text(object v, string format)
        {
            if (v == null) return ""; if (Stars(format)) { double n; if (!double.TryParse(System.Convert.ToString(v, System.Globalization.CultureInfo.InvariantCulture), System.Globalization.NumberStyles.Any, System.Globalization.CultureInfo.InvariantCulture, out n)) return System.Convert.ToString(v); int k = Math.Max(0, Math.Min(10, (int)Math.Round(n))); return new string('\u2605', k) + new string('\u2606', Math.Max(0, 5 - k)); } if (v is bool) return (bool)v ? "\u2713" : ""; if (v is DateTime) { var d = (DateTime)v; return d == DateTime.MinValue ? "" : d.ToString(format ?? (d.TimeOfDay == TimeSpan.Zero || d.Second != 0 || d.Millisecond != 0 ? "d" : "g")); }
            if (format != null && v is IFormattable) try { return ((IFormattable)v).ToString(format, null); } catch (FormatException) { }
            if (v is double || v is float || v is decimal) return ((IFormattable)v).ToString("#,0.##", null); return System.Convert.ToString(v).Replace("\r", "").Replace("\n", "  ");
        }

        class Col { public GridViewColumn c; public string path, format; public bool number, fixed_, first; }
        /// A list of plain words or numbers: they have no property to show, the first column shows them themselves.
        class Self : IValueConverter { public string format; public object Convert(object v, Type t, object p, System.Globalization.CultureInfo c) { return Simple(v) ? Text(v, format) : DependencyProperty.UnsetValue; } public object ConvertBack(object v, Type t, object p, System.Globalization.CultureInfo c) { return Binding.DoNothing; } }
        static bool Simple(object v) { return v is string || v is DateTime || v is decimal || v != null && (v.GetType().IsPrimitive || v.GetType().IsEnum); }
        static BindingBase Shows(Col k)
        {
            var b = new Binding(k.path) { Mode = BindingMode.OneWay, Converter = new Table { format = k.format } }; if (!k.first) return b;
            var both = new PriorityBinding(); both.Bindings.Add(b); both.Bindings.Add(new Binding { Mode = BindingMode.OneWay, Converter = new Self { format = k.format } }); return both;
        }

        internal static readonly System.Runtime.CompilerServices.ConditionalWeakTable<GridViewColumn, string> Paths = new System.Runtime.CompilerServices.ConditionalWeakTable<GridViewColumn, string>();
        static IEnumerable<DependencyObject> Below(DependencyObject o) { int n = VisualTreeHelper.GetChildrenCount(o); for (int i = 0; i < n; i++) { var c = VisualTreeHelper.GetChild(o, i); yield return c; foreach (var x in Below(c)) yield return x; } }
        static bool Has(Type t, string p) { return t.GetProperty(p) != null; }
        /// While it is tried out, when it is closed: a column that is empty in every row, and Windows itself said that its property isn't there. An entry of another kind that could have it: no fault.
        internal static void Blank(Window w, HashSet<string> lost)
        {
            foreach (var l in Below(w).OfType<ListView>().Where(x => x.IsVisible && x.View is GridView && x.Items.Count > 0))
            {
                var rows = Below(l).OfType<GridViewRowPresenter>().Where(r => r.Content != null).ToList(); var cols = ((GridView)l.View).Columns; if (rows.Count == 0 || rows.Any(r => VisualTreeHelper.GetChildrenCount(r) < cols.Count)) continue;
                for (int i = 0; i < cols.Count; i++)
                {
                    string path; var b = cols[i].DisplayMemberBinding as Binding; if (!Paths.TryGetValue(cols[i], out path)) path = b != null && b.Path != null && b.Source == null && b.RelativeSource == null && b.ElementName == null ? b.Path.Path : null;
                    if (string.IsNullOrEmpty(path) || !System.Text.RegularExpressions.Regex.IsMatch(path, @"^\w+$") || !lost.Contains(path)) continue;
                    if (rows.Any(r => { var c = VisualTreeHelper.GetChild(r, i); var texts = new[] { c }.Concat(Below(c)).ToList(); return !texts.OfType<TextBlock>().Any() || texts.OfType<TextBlock>().Any(t => !string.IsNullOrWhiteSpace(t.Text)); })) continue;
                    var kinds = l.Items.Cast<object>().Where(o => o != null).Select(o => o.GetType()).Distinct().ToList(); if (kinds.Any(t => Has(t, path) || typeof(System.ComponentModel.ICustomTypeDescriptor).IsAssignableFrom(t) || typeof(System.Dynamic.IDynamicMetaObjectProvider).IsAssignableFrom(t))) continue;
                    var held = (l.ItemsSource ?? l.Items).GetType().GetInterfaces().Where(t => t.IsGenericType && t.GetGenericTypeDefinition() == typeof(IEnumerable<>)).Select(t => t.GetGenericArguments()[0]).DefaultIfEmpty(typeof(object)).ToList();
                    if (Assembly.GetExecutingAssembly().GetTypes().Any(t => Has(t, path) && held.Any(h => h.IsAssignableFrom(t)))) continue;
                    var one = kinds[0]; if (!l.Items.Cast<object>().Any(o => o != null && (Simple(o) ? Text(o, null) != "" : o.GetType().GetProperties().Any(q => { try { return q.GetIndexParameters().Length == 0 && Text(q.GetValue(o, null), null) != ""; } catch (Exception) { return false; } })))) continue;
                    Frame.Note("errors.txt", "the column \"" + (cols[i].Header is TextBlock ? ((TextBlock)cols[i].Header).Text : cols[i].Header) + "\" of the table is empty in every row: " + one.Name + " has no property \"" + path + "\"." + (one == typeof(string) ? " The entries are plain words: write {Binding} for the word itself" : " It has: " + string.Join(", ", one.GetProperties().Select(q => q.Name).Take(20))));
                }
            }
        }
        internal static void Make(ListView l, string all)
        {
            if (l == null || string.IsNullOrWhiteSpace(all)) return; var g = new GridView { AllowsColumnReorder = false }; var cols = new List<Col>(); bool known = false, waiting = false;
            foreach (string one in all.Split(';').Select(x => x.Trim()).Where(x => x != ""))
            {
                int at = one.LastIndexOf('='); string head = at < 0 ? null : one.Substring(0, at).Trim(), path = at < 0 ? one : one.Substring(at + 1).Trim(), format = null; int f = path.IndexOf(':'); if (f > 0) { format = path.Substring(f + 1).Trim(); path = path.Substring(0, f).Trim(); }
                if (head == null) { head = System.Text.RegularExpressions.Regex.Replace(path, "(?<=[a-z])(?=[A-Z])", " "); head = head.Substring(0, 1).ToUpper() + head.Substring(1).ToLower(); }
                var k = new Col { path = path, format = format, c = new GridViewColumn { Header = head, Width = 120 } }; k.first = cols.Count == 0; k.c.CellTemplate = Cell(k); cols.Add(k); g.Columns.Add(k.c); Paths.Add(k.c, path);
            }
            l.View = g; if (l.ItemContainerStyle == null) l.ItemContainerStyle = new Style(typeof(ListViewItem), l.TryFindResource(typeof(ListViewItem)) as Style) { Setters = { new Setter(System.Windows.Automation.AutomationProperties.NameProperty, Shows(cols[0])) } }; l.ItemTemplate = null; l.DisplayMemberPath = ""; ScrollViewer.SetHorizontalScrollBarVisibility(l, ScrollBarVisibility.Disabled);
            Action size = () =>
            {
                waiting = false; if (l.ActualWidth < 60) return; if (!known && l.Items.Count > 0) { known = true; foreach (var k in cols) Kind(k, l.Items[0], l); }
                double room = l.ActualWidth - 30; var want = new double[cols.Count]; var least = new double[cols.Count];
                for (int i = 0; i < cols.Count; i++)
                {
                    double w = Wide(l, (string)Head(cols[i]), true); least[i] = w; foreach (object o in l.Items.Cast<object>().Take(80)) { string s = Text(cols[i].first && Simple(o) && Get(o, cols[i].path) == null ? o : Get(o, cols[i].path), cols[i].format); if (s != "") w = Math.Max(w, Wide(l, s, false)); }
                    want[i] = Math.Min(w, 380) + 26; least[i] = Math.Min(want[i], Math.Max(least[i] + 26, 70)); if (cols[i].fixed_) least[i] = want[i];
                }
                double sum = want.Sum(); if (sum < room) { var free = Enumerable.Range(0, cols.Count).Where(i => !cols[i].fixed_).ToList(); if (free.Count == 0) free = new List<int> { cols.Count - 1 }; double part = free.Sum(i => want[i]); foreach (int i in free) want[i] += (room - sum) * want[i] / part; }
                else if (sum > room) { double give = Enumerable.Range(0, cols.Count).Sum(i => want[i] - least[i]), over = Math.Min(sum - room, give); if (give > 0) for (int i = 0; i < cols.Count; i++) want[i] -= over * (want[i] - least[i]) / give; ScrollViewer.SetHorizontalScrollBarVisibility(l, sum - over > room + 1 ? ScrollBarVisibility.Auto : ScrollBarVisibility.Disabled); }
                for (int i = 0; i < cols.Count; i++) if (Math.Abs(cols[i].c.Width - want[i]) > 1) cols[i].c.Width = Math.Floor(want[i]);
            };
            Action soon = () => { if (waiting) return; waiting = true; l.Dispatcher.BeginInvoke(DispatcherPriority.Loaded, size); };
            var seen = new System.Runtime.CompilerServices.ConditionalWeakTable<object, object>(); bool first = true, looking = false; Action look = () =>          // a new entry in a long list comes into view by itself
            {
                if (looking) return; looking = true; l.Dispatcher.BeginInvoke(DispatcherPriority.Loaded, new Action(() =>
                {
                    looking = false; object x, one = null; int n = 0; foreach (object o in l.Items) if (o != null && !(o is ValueType) && !(o is string) && !seen.TryGetValue(o, out x)) { seen.Add(o, o); one = o; n++; }
                    if (n == 1 && !first && l.IsLoaded) l.ScrollIntoView(one); if (l.IsLoaded) first = false;
                }));
            };
            l.Loaded += (s, e) => { soon(); look(); }; l.SizeChanged += (s, e) => { if (e.WidthChanged) soon(); }; ((System.Collections.Specialized.INotifyCollectionChanged)l.Items).CollectionChanged += (s, e) => { soon(); look(); };
        }
        internal static void Order(ItemsControl l, string by)
        {
            if (l == null || string.IsNullOrWhiteSpace(by)) return;
            foreach (string one in by.Split(',', ';')) { var q = one.Trim().Split(' '); if (q[0] != "") try { l.Items.SortDescriptions.Add(new System.ComponentModel.SortDescription(q[0], q.Length > 1 && q[q.Length - 1].StartsWith("d", StringComparison.OrdinalIgnoreCase) ? System.ComponentModel.ListSortDirection.Descending : System.ComponentModel.ListSortDirection.Ascending)); } catch (Exception) { } }
        }
        /// A box to click in the row itself: it changes the entry and then calls the window's own method.
        static DataTemplate Box(Col k, ListView l)
        {
            var b = new FrameworkElementFactory(typeof(CheckBox)); b.SetBinding(System.Windows.Controls.Primitives.ToggleButton.IsCheckedProperty, new Binding(k.path) { Mode = BindingMode.OneWay }); b.SetValue(System.Windows.Automation.AutomationProperties.NameProperty, Convert_(Head(k))); b.SetValue(FrameworkElement.HorizontalAlignmentProperty, HorizontalAlignment.Center); b.SetValue(FrameworkElement.MarginProperty, new Thickness(4, 0, 4, 0));
            b.SetValue(System.Windows.Automation.AutomationProperties.AutomationIdProperty, k.path); RoutedEventHandler hit = (s, e) =>
            {
                e.Handled = true; var c = (CheckBox)s; bool on = c.IsChecked == true; object o = c.DataContext, at = o; var path = k.path.Split('.'); for (int i = 0; i < path.Length - 1 && at != null; i++) at = Get(at, path[i]); var p = at == null ? null : at.GetType().GetProperty(path.Last()); if (p == null || !p.CanWrite || true.Equals(p.GetValue(at, null)) == on) return;          // only shown, not clicked
                p.SetValue(at, on, null); l.SelectedItem = o; Window w = null; MethodInfo m = null; foreach (var x in Application.Current.Windows.OfType<Window>().OrderByDescending(x => x.IsAncestorOf(l)).ThenByDescending(x => x.IsActive)) { m = x.GetType().GetMethod(On.GetTicked(l), BindingFlags.Instance | BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic); if (m != null) { w = x; break; } }
                if (m != null) try { m.Invoke(m.IsStatic ? null : w, new object[] { c, e }.Take(m.GetParameters().Length).ToArray()); } catch (TargetInvocationException x) { System.Runtime.ExceptionServices.ExceptionDispatchInfo.Capture(x.InnerException ?? x).Throw(); }
                l.Dispatcher.BeginInvoke(new Action(() => { l.Items.Refresh(); if (l.Items.Contains(o)) l.SelectedItem = o; }));
            }; b.AddHandler(System.Windows.Controls.Primitives.ToggleButton.CheckedEvent, hit); b.AddHandler(System.Windows.Controls.Primitives.ToggleButton.UncheckedEvent, hit); return new DataTemplate { VisualTree = b };
        }
        static string Convert_(object o) { return System.Convert.ToString(o); }
        static object Head(Col k) { var t = k.c.Header as TextBlock; return t != null ? t.Text : k.c.Header; }
        static DataTemplate Cell(Col k)
        {
            var t = new FrameworkElementFactory(typeof(TextBlock)); t.SetBinding(TextBlock.TextProperty, Shows(k)); t.SetBinding(FrameworkElement.ToolTipProperty, new Binding(k.path) { Mode = BindingMode.OneWay, Converter = new Table { format = k.format, tip = true } });
            t.SetValue(TextBlock.TextTrimmingProperty, TextTrimming.CharacterEllipsis); t.SetValue(FrameworkElement.MarginProperty, new Thickness(4, 0, 4, 0)); if (k.number) t.SetValue(TextBlock.TextAlignmentProperty, TextAlignment.Right); return new DataTemplate { VisualTree = t };
        }
        static void Kind(Col k, object one, ListView l)
        {
            var t = one.GetType(); foreach (string x in k.path.Split('.')) { var p = t.GetProperty(x); if (p == null) return; t = p.PropertyType; } t = Nullable.GetUnderlyingType(t) ?? t; k.number = t == typeof(int) || t == typeof(long) || t == typeof(double) || t == typeof(float) || t == typeof(decimal); k.fixed_ = k.number || t == typeof(DateTime) || t == typeof(bool); if (Stars(k.format)) k.number = false;
            if (t == typeof(bool) && On.GetTicked(l) != "") { k.c.CellTemplate = Box(k, l); var g = (GridView)l.View; int at = g.Columns.IndexOf(k.c); if (at > 0) g.Columns.Move(at, 0); }          // the box stands in front
            if (k.number) { k.c.CellTemplate = Cell(k); k.c.Header = new TextBlock { Text = (string)Head(k), TextAlignment = TextAlignment.Right, Margin = new Thickness(0, 0, 3, 0) }; k.c.HeaderContainerStyle = new Style(typeof(GridViewColumnHeader), l.TryFindResource(typeof(GridViewColumnHeader)) as Style) { Setters = { new Setter(Control.HorizontalContentAlignmentProperty, HorizontalAlignment.Right) } }; }
        }
        static object Get(object o, string path) { foreach (string x in path.Split('.')) { if (o == null) return null; var p = o.GetType().GetProperty(x); if (p == null) return null; o = p.GetValue(o, null); } return o; }
        static double Wide(Control l, string s, bool bold) { return new FormattedText(s.Length > 90 ? s.Substring(0, 90) : s, System.Globalization.CultureInfo.CurrentCulture, FlowDirection.LeftToRight, new Typeface(l.FontFamily, FontStyles.Normal, bold ? FontWeights.SemiBold : FontWeights.Normal, FontStretches.Normal), l.FontSize, Brushes.Black).WidthIncludingTrailingWhitespace; }
    }

    /// Light and dark. Look.Dark = true; changes everything at once and is remembered.
    public static class Look
    {
        static Application app; static string accent = "#3B6FE0"; static bool dark;
        public static bool Dark { get { return dark; } set { dark = value; Paint(); Store.Save("look", new[] { dark ? "dark" : "light", accent }); } }
        public static string Accent { get { return accent; } set { accent = value; Paint(); Store.Save("look", new[] { dark ? "dark" : "light", accent }); } }
        public static void Toggle() { Dark = !Dark; }
        internal static void Start(Application a)
        {
            app = a; var own = Assembly.GetExecutingAssembly().GetCustomAttributes(typeof(AssemblyMetadataAttribute), false).OfType<AssemblyMetadataAttribute>().FirstOrDefault(x => x.Key == "accent"); if (own != null && own.Value.Length == 7) accent = own.Value;
            var s = Store.Load<string[]>("look", null); if (s != null && s.Length == 2) { dark = s[0] == "dark"; accent = s[1]; } else try { dark = Frame.Test == null && Equals(Microsoft.Win32.Registry.GetValue(@"HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize", "AppsUseLightTheme", 1), 0); } catch (Exception) { }
            Paint(); app.Resources.MergedDictionaries.Add((ResourceDictionary)Frame.Parse("Theme.xaml"));
        }
        static void Paint()
        {
            if (app == null) return; var c = dark ? new[] { "Back", "#1C1D21", "Panel", "#26282D", "Raised", "#32353B", "Field", "#202226", "Text", "#F1F2F4", "Soft", "#A5AAB3", "Line", "#43474F", "Hover", "#2F3238", "Good", "#5CC98A", "Bad", "#FF8A80" } : new[] { "Back", "#F5F6F8", "Panel", "#FFFFFF", "Raised", "#FFFFFF", "Field", "#FFFFFF", "Text", "#1D2127", "Soft", "#646B76", "Line", "#D5D9DF", "Hover", "#EDF0F4", "Good", "#1C7F49", "Bad", "#C0362C" };
            for (int i = 0; i < c.Length; i += 2) Put(c[i], (Color)ColorConverter.ConvertFromString(c[i + 1]));
            var a = (Color)ColorConverter.ConvertFromString(accent); var on = (0.299 * a.R + 0.587 * a.G + 0.114 * a.B) > 165 ? Color.FromRgb(20, 22, 26) : Colors.White; Put("Accent", a); Put("OnAccent", on); a.A = (byte)(dark ? 90 : 44); Put("Chosen", a);
            app.Resources[SystemColors.HighlightBrushKey] = app.Resources["Chosen"]; app.Resources[SystemColors.HighlightTextBrushKey] = app.Resources["Text"]; app.Resources[SystemColors.ControlTextBrushKey] = app.Resources["Text"]; app.Resources[SystemColors.WindowBrushKey] = app.Resources["Field"]; app.Resources[SystemColors.WindowTextBrushKey] = app.Resources["Text"]; app.Resources[SystemColors.InactiveSelectionHighlightBrushKey] = app.Resources["Chosen"]; app.Resources[SystemColors.InactiveSelectionHighlightTextBrushKey] = app.Resources["Text"]; app.Resources[SystemColors.ControlBrushKey] = app.Resources["Panel"];
            foreach (Window w in app.Windows) Bar(w);
        }
        static void Put(string k, Color c) { var b = new SolidColorBrush(c); b.Freeze(); app.Resources[k] = b; }
        [DllImport("dwmapi.dll")] static extern int DwmSetWindowAttribute(IntPtr h, int a, ref int v, int n);
        internal static void Bar(Window w) { try { var h = new WindowInteropHelper(w).Handle; int v = dark ? 1 : 0; if (h != IntPtr.Zero) DwmSetWindowAttribute(h, 20, ref v, 4); } catch (Exception) { } }
    }

    /// Everything in the window can always be seen: too much for it -> the window gets bigger, up to the screen; still too much -> it scrolls.
    internal static class Fit
    {
        [System.Runtime.InteropServices.StructLayout(System.Runtime.InteropServices.LayoutKind.Sequential)] struct MI { public int size, l, t, r, b, wl, wt, wr, wb, flags; }
        [System.Runtime.InteropServices.DllImport("user32")] static extern IntPtr MonitorFromWindow(IntPtr h, int f); [System.Runtime.InteropServices.DllImport("user32")] static extern bool GetMonitorInfoW(IntPtr m, ref MI i);
        static Window win; static ScrollViewer view; static bool dirty = true, byHand, mine; static Size need; static string last = "";

        internal static void Watch(Window w)
        {
            if (w.SizeToContent != SizeToContent.Manual || !(w.Content is FrameworkElement) || w.ReadLocalValue(Control.TemplateProperty) != DependencyProperty.UnsetValue) return; win = w;
            w.Template = (ControlTemplate)XamlReader.Parse("<ControlTemplate xmlns='http://schemas.microsoft.com/winfx/2006/xaml/presentation' xmlns:x='http://schemas.microsoft.com/winfx/2006/xaml' TargetType='Window'><Border Background='{TemplateBinding Background}'><AdornerDecorator><ScrollViewer x:Name='FitView' Focusable='False' VerticalScrollBarVisibility='Disabled' HorizontalScrollBarVisibility='Disabled'><ContentPresenter/></ScrollViewer></AdornerDecorator></Border></ControlTemplate>");
            var t = new DispatcherTimer(DispatcherPriority.Background) { Interval = TimeSpan.FromMilliseconds(200) }; t.Tick += (s, e) => { if (dirty && w.IsVisible && w.WindowState != WindowState.Minimized) { dirty = false; Now(); } };
            w.ContentRendered += (s, e) => { Now(); t.Start(); }; w.LayoutUpdated += (s, e) => dirty = true; w.SizeChanged += (s, e) => { if (!mine && w.IsLoaded && view != null) byHand = true; Mode(); };
        }

        static IEnumerable<FrameworkElement> Below(DependencyObject o) { int n = VisualTreeHelper.GetChildrenCount(o); for (int i = 0; i < n; i++) { var c = VisualTreeHelper.GetChild(o, i); var f = c as FrameworkElement; if (f != null && f.Visibility != Visibility.Visible) continue; if (f != null) yield return f; foreach (var x in Below(c)) yield return x; } }
        static bool Scrolls(FrameworkElement f) { var b = f as System.Windows.Controls.TextBox; return f is ListBox || f is DataGrid || f is TreeView || f is RichTextBox || f is ScrollViewer && f != view && f.TemplatedParent == null || b != null && b.AcceptsReturn; }

        /// What can't be seen completely: cut off by the window or by something around it. What can be scrolled to doesn't count.
        internal static List<KeyValuePair<FrameworkElement, string>> Cut()
        {
            var o = new List<KeyValuePair<FrameworkElement, string>>(); if (win == null || !(win.Content is FrameworkElement)) return o; var root = (FrameworkElement)win.Content;
            foreach (var e in new[] { root }.Concat(Below(root)))
            {
                var t = e as TextBlock; string name = t != null ? t.Text : e is ContentControl && ((ContentControl)e).Content is string ? (string)((ContentControl)e).Content : e.Name; if (t != null ? string.IsNullOrWhiteSpace(t.Text) : !(e is ButtonBase || e is System.Windows.Controls.TextBox || e is PasswordBox || e is Selector || e is Slider || e is DatePicker || e is ProgressBar || e is Label || e is TreeView)) continue;
                if (e.TemplatedParent != null && t == null) continue; if (Scrolls(e) && e.ActualHeight < 48 && double.IsNaN(e.Height) && double.IsInfinity(e.MaxHeight) && Below(e).OfType<ScrollViewer>().Any(x => x.ScrollableHeight > 0)) { o.Add(new KeyValuePair<FrameworkElement, string>(e, name + " (squeezed flat)")); continue; }
                var full = new Rect(e.RenderSize); bool cut = false; if (full.Width < 1 || full.Height < 1) { if (t != null || e is ButtonBase) o.Add(new KeyValuePair<FrameworkElement, string>(e, name)); continue; }
                for (DependencyObject a = e; a != null && a != view; a = VisualTreeHelper.GetParent(a))
                {
                    if (a is ScrollContentPresenter) break; var f = a as FrameworkElement; if (f == null) continue; var g = LayoutInformation.GetLayoutClip(f); if (g == null) continue; var r = a == e ? full : e.TransformToAncestor(f).TransformBounds(full); var b = g.Bounds; b.Inflate(2, 2); if (!b.Contains(r)) { cut = true; break; }
                }
                if (cut) o.Add(new KeyValuePair<FrameworkElement, string>(e, name));
            }
            return o;
        }

        /// A list in there keeps its height and its own scroll bar: with many entries it would push everything else out.
        static void Hold(FrameworkElement o) { foreach (var x in new[] { o }.Concat(Below(o))) if (Scrolls(x) && double.IsNaN(x.Height) && double.IsInfinity(x.MaxHeight)) x.MaxHeight = Math.Max(110, x.ActualHeight); }

        /// A fixed size around something that needs more room becomes its smallest size: nothing gets smaller, what was cut off gets its place.
        static void Loosen(FrameworkElement e)
        {
            bool high = false, wide = false; var full = new Rect(e.RenderSize); var way = new List<FrameworkElement>();
            for (DependencyObject a = e; a != null && a != view && !(a is ScrollContentPresenter); a = VisualTreeHelper.GetParent(a))
            {
                var f = a as FrameworkElement; if (f == null) continue; way.Add(f); var g = LayoutInformation.GetLayoutClip(f); if (g == null) continue; var r = a == e ? full : e.TransformToAncestor(f).TransformBounds(full); var b = g.Bounds; b.Inflate(2, 2);
                if (r.Top < b.Top || r.Bottom > b.Bottom) high = true; if (r.Left < b.Left || r.Right > b.Right) wide = true;
            }
            foreach (var f in way)
            {
                if (f == win.Content || f.TemplatedParent != null) continue; if (high) Hold(f);
                if (high) { if (f.ReadLocalValue(FrameworkElement.HeightProperty) is double && !double.IsNaN(f.Height)) { f.MinHeight = Math.Max(f.MinHeight, f.Height); f.Height = double.NaN; } if (!Scrolls(f) && f.ReadLocalValue(FrameworkElement.MaxHeightProperty) is double) f.MaxHeight = double.PositiveInfinity; }
                if (wide) { if (f.ReadLocalValue(FrameworkElement.WidthProperty) is double && !double.IsNaN(f.Width)) { f.MinWidth = Math.Max(f.MinWidth, f.Width); f.Width = double.NaN; } if (f.ReadLocalValue(FrameworkElement.MaxWidthProperty) is double) f.MaxWidth = double.PositiveInfinity; }
                var p = VisualTreeHelper.GetParent(f) as Grid; if (p == null || p.TemplatedParent != null) continue; if (high && p.RowDefinitions.Skip(Grid.GetRow(f)).Take(Grid.GetRowSpan(f)).Any(d => d.Height.IsAbsolute)) Hold(p);
                if (high) foreach (var d in p.RowDefinitions.Skip(Grid.GetRow(f)).Take(Grid.GetRowSpan(f))) { if (d.Height.IsAbsolute) { d.MinHeight = Math.Max(d.MinHeight, d.Height.Value); d.Height = GridLength.Auto; } d.MaxHeight = double.PositiveInfinity; }
                if (wide) foreach (var d in p.ColumnDefinitions.Skip(Grid.GetColumn(f)).Take(Grid.GetColumnSpan(f))) { if (d.Width.IsAbsolute) { d.MinWidth = Math.Max(d.MinWidth, d.Width.Value); d.Width = GridLength.Auto; } d.MaxWidth = double.PositiveInfinity; }
            }
        }

        static Size Measure(FrameworkElement root, double width)
        {
            var back = new List<Action>(); Action<FrameworkElement, DependencyProperty, double> put = (f, p, v) => { object was = f.ReadLocalValue(p); if (was is Expression) return; f.SetValue(p, v); back.Add(() => { if (was == DependencyProperty.UnsetValue) f.ClearValue(p); else f.SetValue(p, was); }); };
            foreach (var f in new[] { root }.Concat(Below(root)).ToList())
            {
                if (Scrolls(f)) { if (double.IsNaN(f.Height)) { put(f, FrameworkElement.MinHeightProperty, Math.Max(f.MinHeight, Math.Min(110, f.MaxHeight))); put(f, FrameworkElement.MaxHeightProperty, Math.Max(f.MinHeight, Math.Min(110, f.MaxHeight))); } }
                if (double.IsInfinity(width) && double.IsNaN(f.Width) && f.MinWidth < 240 && f.MaxWidth > 240 && (Scrolls(f) || f is System.Windows.Controls.TextBox || f is WrapPanel || f is TextBlock && (((TextBlock)f).TextWrapping != TextWrapping.NoWrap || ((TextBlock)f).TextTrimming != TextTrimming.None))) put(f, FrameworkElement.MaxWidthProperty, 240);
            }
            put(root, FrameworkElement.HeightProperty, double.NaN); put(root, FrameworkElement.WidthProperty, double.NaN);
            Action all = () => { foreach (var f in new[] { root }.Concat(Below(root)).ToList()) f.InvalidateMeasure(); };
            all(); root.Measure(new Size(width, double.PositiveInfinity)); var s = root.DesiredSize; back.Reverse(); foreach (var b in back) b(); all(); view.InvalidateMeasure(); return s;
        }

        static Rect Screen()
        {
            var src = (HwndSource)PresentationSource.FromVisual(win); var i = new MI(); i.size = System.Runtime.InteropServices.Marshal.SizeOf(i); if (src == null || !GetMonitorInfoW(MonitorFromWindow(src.Handle, 2), ref i)) return SystemParameters.WorkArea;
            var m = src.CompositionTarget.TransformFromDevice; return new Rect(m.Transform(new Point(i.wl, i.wt)), m.Transform(new Point(i.wr, i.wb)));
        }

        // enough room: laid out as written; too little: its full size, and it scrolls
        static void Mode()
        {
            if (view == null) return; var root = win.Content as FrameworkElement; if (root == null) return; double w = view.ActualWidth, h = view.ActualHeight; bool down = need.Height > h + 1, over = need.Width > w + 1;
            view.VerticalScrollBarVisibility = down ? ScrollBarVisibility.Auto : ScrollBarVisibility.Disabled; view.HorizontalScrollBarVisibility = over ? ScrollBarVisibility.Auto : ScrollBarVisibility.Disabled;
            if (down) root.Height = Math.Max(1, need.Height - root.Margin.Top - root.Margin.Bottom); else root.ClearValue(FrameworkElement.HeightProperty); if (over) root.Width = Math.Max(1, need.Width - root.Margin.Left - root.Margin.Right); else root.ClearValue(FrameworkElement.WidthProperty);
        }

        internal static void Now()
        {
            try
            {
                if (view == null) { view = win.Template.FindName("FitView", win) as ScrollViewer; var c = win.Content as FrameworkElement; if (view == null || c == null || !double.IsNaN(c.Height) || !double.IsNaN(c.Width)) { view = null; return; } }
                var root = win.Content as FrameworkElement; if (root == null) return; var cut = Cut(); if (cut.Count == 0) return; string sig = string.Join("|", cut.Select(x => x.Value)) + view.ActualWidth + "x" + view.ActualHeight; if (sig == last) return; last = sig;
                foreach (var t in cut.Select(x => x.Key).OfType<TextBlock>()) if (t.TemplatedParent == null && t.TextWrapping == TextWrapping.NoWrap && t.TextTrimming == TextTrimming.None && !(VisualTreeHelper.GetParent(t) is ContentPresenter)) t.TextWrapping = TextWrapping.Wrap;
                win.UpdateLayout(); cut = Cut(); if (cut.Count == 0) return;
                foreach (var x in cut) Loosen(x.Key); win.UpdateLayout(); if (Cut().Count == 0) return;
                double wide = Measure(root, double.PositiveInfinity).Width, w = Math.Max(view.ActualWidth, wide); var screen = Screen(); double edgeW = win.ActualWidth - view.ActualWidth, edgeH = win.ActualHeight - view.ActualHeight; bool grow = win.WindowState == WindowState.Normal && !byHand;
                if (grow) w = Math.Min(w, screen.Width - edgeW); need = new Size(wide, Measure(root, Math.Max(w, wide)).Height);
                if (grow)
                {
                    double nw = Math.Max(win.ActualWidth, Math.Min(screen.Width, need.Width + edgeW)), nh = Math.Max(win.ActualHeight, Math.Min(screen.Height, need.Height + edgeH)); mine = true;
                    if (win.MaxWidth < nw) win.MaxWidth = nw; if (win.MaxHeight < nh) win.MaxHeight = nh; win.Width = nw; win.Height = nh; if (win.Left + nw > screen.Right) win.Left = Math.Max(screen.Left, screen.Right - nw); if (win.Top + nh > screen.Bottom) win.Top = Math.Max(screen.Top, screen.Bottom - nh); win.UpdateLayout(); mine = false;
                }
                Mode(); win.UpdateLayout();
            }
            catch (Exception x) { mine = false; Frame.Note("notes.txt", "fit: " + x.Message); }
        }

        /// For the try-out: what is cut off now, and what at a small size.
        internal static string Report(bool small)
        {
            if (win == null) return ""; if (!small) { Now(); return string.Join("\n", Cut().Select(x => x.Value.Trim()).Where(x => x != "").Distinct().Take(12)); }
            double w = win.Width, h = win.Height; bool was = byHand; mine = true; byHand = true; win.Width = Math.Max(win.MinWidth, 420); win.Height = Math.Max(win.MinHeight, 320); win.UpdateLayout(); Mode(); win.UpdateLayout(); last = ""; Now(); win.UpdateLayout(); string s = string.Join("\n", Cut().Select(x => x.Value.Trim()).Where(x => x != "").Distinct().Take(12));
            win.Width = w; win.Height = h; win.UpdateLayout(); Mode(); win.UpdateLayout(); mine = false; byHand = was; last = ""; return s;
        }
    }

    /// A program is open once for each folder of entries. Two windows would each write their own whole list, and the last one would win. A second start brings the open window to the front and ends.
    /// The name comes from the folder alone, so two copies of the same program count as one. Windows itself gives the place free when a program crashes.
    public static class KryoOne
    {
        static System.Threading.Mutex mine; static System.Threading.EventWaitHandle ask, here; static bool own; static System.Threading.EventWaitHandle build;          // build = there as long as a window of exactly this version is open
        [DllImport("user32")] static extern bool AllowSetForegroundWindow(int who);
        [DllImport("user32")] static extern bool SetForegroundWindow(IntPtr h);
        [DllImport("user32")] static extern bool ShowWindow(IntPtr h, int how);
        [DllImport("user32")] static extern bool IsIconic(IntPtr h);

        internal static bool First()
        {
            if (Frame.Test != null && !File.Exists(System.IO.Path.Combine(Frame.Test, "only-one"))) return true;          // the try-out opens and closes it in quick turns
            try
            {
                string n; using (var h = System.Security.Cryptography.SHA256.Create()) n = "Local\\KryoApp-" + BitConverter.ToString(h.ComputeHash(Encoding.UTF8.GetBytes(System.IO.Path.GetFullPath(Store.Folder).ToLowerInvariant()))).Replace("-", "").Substring(0, 40);
                mine = new System.Threading.Mutex(false, n); ask = new System.Threading.EventWaitHandle(false, System.Threading.EventResetMode.AutoReset, n + "-ask"); here = new System.Threading.EventWaitHandle(false, System.Threading.EventResetMode.ManualReset, n + "-here");
                int i; try { i = mine.WaitOne(0) ? 0 : 9; } catch (System.Threading.AbandonedMutexException) { i = 0; }          // the one before crashed: the place is ours
                string b = n + "-" + Assembly.GetExecutingAssembly().ManifestModule.ModuleVersionId.ToString("N");
                while (i != 0 && !Same(b))          // the program was changed while the version before is still open: never bring the old one to the front as if it were the new one
                {
                    try { if (mine.WaitOne(0)) { i = 0; break; } } catch (System.Threading.AbandonedMutexException) { i = 0; break; }          // it was closed just now
                    string w = Store.Words("Die vorige Version von \u201e{0}\u201c ist noch offen. Bitte schlie\u00dfe ihr Fenster und dr\u00fccke dann OK.", "La versi\u00f3n anterior de \u00ab{0}\u00bb sigue abierta. Cierra su ventana y pulsa Aceptar.", "La version pr\u00e9c\u00e9dente de \u00ab {0} \u00bb est encore ouverte. Ferme sa fen\u00eatre, puis appuie sur OK.", "La versione precedente di \u00ab{0}\u00bb \u00e8 ancora aperta. Chiudi la sua finestra e premi OK.", "The version before of \u201c{0}\u201d is still open. Please close its window, then press OK.").Replace("{0}", Store.Name);
                    Frame.Note("said.txt", w); if (Frame.Test == null && System.Windows.MessageBox.Show(w, Store.Name, MessageBoxButton.OKCancel, MessageBoxImage.Information, MessageBoxResult.OK) != MessageBoxResult.OK) return false;
                    try { i = mine.WaitOne(Frame.Test == null ? 3000 : 8000) ? 0 : 9; } catch (System.Threading.AbandonedMutexException) { i = 0; }
                    if (i != 0 && Frame.Test != null) return false;
                }
                if (i != 0)
                {
                    here.Reset(); AllowSetForegroundWindow(-1); ask.Set();
                    try { i = System.Threading.WaitHandle.WaitAny(new System.Threading.WaitHandle[] { mine, here }, 8000); } catch (System.Threading.AbandonedMutexException) { i = 0; }          // 0 = it was just closing
                }
                if (i == 0) { own = true; build = new System.Threading.EventWaitHandle(false, System.Threading.EventResetMode.ManualReset, b); ask.Reset(); return true; }
                if (i != 1 && Frame.Test == null) System.Windows.MessageBox.Show("\u201c" + Store.Name + "\u201d is already open, but it doesn\u2019t answer right now. Please wait a moment and try again.", Store.Name);
                return false;
            }
            catch (Exception) { return true; }          // Windows doesn't allow it here: Save still looks whether somebody else wrote
        }

        static bool Same(string b) { for (int k = 0; ; k++) { try { System.Threading.EventWaitHandle.OpenExisting(b).Close(); return true; } catch (System.Threading.WaitHandleCannotBeOpenedException) { if (k > 4) return false; } System.Threading.Thread.Sleep(100); } }          // a moment of patience: the other one may be starting right now

        internal static void Listen(Window w)
        {
            if (!own) return;
            System.Threading.ThreadPool.RegisterWaitForSingleObject(ask, (o, late) => w.Dispatcher.BeginInvoke(new Action(() =>
            {
                try { var h = new WindowInteropHelper(w).Handle; if (IsIconic(h)) ShowWindow(h, 9); else if (!w.IsVisible) w.Show(); w.Activate(); SetForegroundWindow(h); } catch (Exception) { }
                Frame.Note("said.txt", "came to the front"); here.Set();
            })), null, -1, false);
        }

        internal static void Leave() { if (!own) return; own = false; try { build.Close(); mine.ReleaseMutex(); } catch (Exception) { } }
    }

    /// Saving. Store.Save("notes", list) and Store.Load("notes", new List<Note>()) keep things in AppData under the program's name.
    public static class Store
    {
        public static string Name { get { var a = (AssemblyProductAttribute)Attribute.GetCustomAttribute(Assembly.GetExecutingAssembly(), typeof(AssemblyProductAttribute)); return a != null ? a.Product : "Program"; } }
        public static string Folder { get { var own = Assembly.GetExecutingAssembly().GetCustomAttributes(typeof(AssemblyMetadataAttribute), false).OfType<AssemblyMetadataAttribute>().FirstOrDefault(x => x.Key == "keep"); string n = string.Concat((own != null ? own.Value : Name).Split(System.IO.Path.GetInvalidFileNameChars())); return System.IO.Path.Combine(Frame.Test != null ? System.IO.Path.Combine(Frame.Test, "AppData") : Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), n); } }
        static string At(string key) { return System.IO.Path.Combine(Folder, string.Concat(key.Split(System.IO.Path.GetInvalidFileNameChars())) + (key.EndsWith(".json") ? "" : ".json")); }
        public static void Save<T>(string key, T what) { Save(key, (object)what); }
        // what this version can't take over whole is never written over: it stays as it is, and what is entered from now on goes beside it (.next)
        static readonly HashSet<string> held = new HashSet<string>(); static bool told;
        static string Last(string key) { string p = At(key); while (File.Exists(p + ".next")) p += ".next"; return p; }          // what is read is always the last list there is
        public static void Save(string key, object value)
        {
            Directory.CreateDirectory(Folder); string a = At(key), p = Last(key), s = Json.Write(value); string[] me; bool known = seen.TryGetValue(a, out me);
            if (known && !held.Contains(me[0]) && File.Exists(me[0]) && Stamp(me[0]) == me[1]) p = me[0];          // each window stays with its own file, also when another one has begun a second one
            else if (held.Contains(p)) p = Free(p);
            else if (known && !Small(key) && File.Exists(p))          // somebody else wrote here since it was read: both stay
            {
                string was = null; try { was = Take(p); } catch (Exception) { }
                if (was != s)
                {
                    if (value is IList) { p = Free(p); Tell(Words("Diese Eintr\u00e4ge wurden inzwischen auch an anderer Stelle ge\u00e4ndert. Es geht nichts verloren: Beides ist gespeichert und kommt beim n\u00e4chsten Start zusammen.", "Estas entradas tambi\u00e9n se cambiaron en otro lugar. No se pierde nada: todo est\u00e1 guardado y se unir\u00e1 la pr\u00f3xima vez que abras el programa.", "Ces entr\u00e9es ont aussi \u00e9t\u00e9 modifi\u00e9es ailleurs. Rien n\u2019est perdu : tout est enregistr\u00e9 et sera r\u00e9uni au prochain d\u00e9marrage.", "Queste voci sono state modificate anche altrove. Non si perde nulla: tutto \u00e8 salvato e verr\u00e0 riunito al prossimo avvio.", "These entries were also changed somewhere else. Nothing is lost: both are saved and come together the next time you open the program.")); }
                    else { if (was == null || !Aside(p, was)) p = Free(p); Tell(Words("Diese Daten wurden inzwischen auch an anderer Stelle ge\u00e4ndert. Es gilt, was hier steht. Die andere Fassung liegt als Kopie im Ordner des Programms.", "Estos datos tambi\u00e9n se cambiaron en otro lugar. Vale lo que hay aqu\u00ed. La otra versi\u00f3n queda como copia en la carpeta del programa.", "Ces donn\u00e9es ont aussi \u00e9t\u00e9 modifi\u00e9es ailleurs. Ce qui est affich\u00e9 ici est utilis\u00e9. L\u2019autre version reste en copie dans le dossier du programme.", "Questi dati sono stati modificati anche altrove. Vale quello che c\u2019\u00e8 qui. L\u2019altra versione resta come copia nella cartella del programma.", "This was also changed somewhere else. What you see here is used. The other version stays as a copy in the program\u2019s folder.")); }
                }
            }
            try { Put(p, s); }
            catch (Busy) { if (Small(key)) return; held.Add(p); p = Free(p); Put(p, s); }          // held for long: what is new goes beside it and is there at the next start
            seen[a] = new[] { p, Stamp(p) };
        }
        static string Free(string p) { do p += ".next"; while (File.Exists(p)); return p; }
        /// The copy before (.old) is only replaced by a file that could be read: a broken one never takes the place of the last good one.
        static void Put(string p, string s) { string t = p + ".new"; File.WriteAllText(t, s, Encoding.UTF8); Patient(() => { if (File.Exists(p)) File.Replace(t, p, bad.Contains(p) ? null : p + ".old"); else File.Move(t, p); }); bad.Remove(p); }
        static readonly Dictionary<string, string[]> seen = new Dictionary<string, string[]>();          // which file was read or written last for a list, and how it looked then
        static readonly HashSet<string> bad = new HashSet<string>();          // what is there now can't be read
        static bool Small(string key) { return key == "look" || key == "window"; }          // colours and the place of the window: never worth a question
        static string Stamp(string p) { var f = new FileInfo(p); return f.Exists ? f.LastWriteTimeUtc.Ticks + " " + f.Length : "none"; }
        /// Another program (a virus scanner, a backup) holds the file, also after a second and a half of trying. That never means "there is nothing".
        class Busy : IOException { public Busy(Exception e) : base(e.Message, e) { } }
        static void Patient(Action f)
        {
            for (int n = 1; ; n++)
            {
                try { f(); return; }
                catch (FileNotFoundException) { throw; }
                catch (DirectoryNotFoundException) { throw; }
                catch (IOException e) { if (n > 9) throw new Busy(e); }
                catch (UnauthorizedAccessException e) { if (n > 9) throw new Busy(e); }
                System.Threading.Thread.Sleep(30 * n);
            }
        }
        static string Take(string p) { string s = null; Patient(() => { s = File.ReadAllText(p, Encoding.UTF8); }); return s; }
        internal static string Words(string de, string es, string fr, string it, string en) { switch (System.Globalization.CultureInfo.CurrentUICulture.TwoLetterISOLanguageName) { case "de": return de; case "es": return es; case "fr": return fr; case "it": return it; default: return en; } }
        static bool said;
        static void Tell(string w) { Frame.Note("said.txt", w); if (Frame.Test != null || said || Application.Current == null) return; said = true; Application.Current.Dispatcher.BeginInvoke(new Action(() => MessageBox.Show(w)), System.Windows.Threading.DispatcherPriority.ApplicationIdle); }
        /// true = try once more
        static bool Again(bool list)
        {
            if (!list)          // one thing that can't be put together later: only again, or not at all
            {
                string v = Words("Ein anderes Programm benutzt gerade die Datei mit deinen Daten, zum Beispiel eine Datensicherung. Es ist nichts verloren.\n\nOK = noch einmal versuchen\nAbbrechen = das Programm schlie\u00dfen", "Otro programa est\u00e1 usando el archivo con tus datos, por ejemplo una copia de seguridad. No se ha perdido nada.\n\nAceptar = intentarlo otra vez\nCancelar = cerrar el programa", "Un autre programme utilise le fichier de tes donn\u00e9es, par exemple une sauvegarde. Rien n\u2019est perdu.\n\nOK = r\u00e9essayer\nAnnuler = fermer le programme", "Un altro programma sta usando il file con i tuoi dati, per esempio un backup. Non si \u00e8 perso nulla.\n\nOK = riprovare\nAnnulla = chiudere il programma", "Another program is using the file with your data right now, for example a backup. Nothing is lost.\n\nOK = try again\nCancel = close the program");
                Frame.Note("said.txt", v); if (Frame.Test == null && System.Windows.MessageBox.Show(v, Name, MessageBoxButton.OKCancel, MessageBoxImage.Information, MessageBoxResult.OK) == MessageBoxResult.OK) return true;
                Environment.Exit(4);
            }
            string w = Words("Ein anderes Programm benutzt gerade die Datei mit deinen Eintr\u00e4gen, zum Beispiel eine Datensicherung. Es ist nichts verloren.\n\nJa = noch einmal versuchen\nNein = ohne sie anfangen. Sie bleiben gespeichert und sind beim n\u00e4chsten Start wieder da.", "Otro programa est\u00e1 usando el archivo con tus entradas, por ejemplo una copia de seguridad. No se ha perdido nada.\n\nS\u00ed = intentarlo otra vez\nNo = empezar sin ellas. Siguen guardadas y volver\u00e1n la pr\u00f3xima vez.", "Un autre programme utilise le fichier de tes entr\u00e9es, par exemple une sauvegarde. Rien n\u2019est perdu.\n\nOui = r\u00e9essayer\nNon = commencer sans elles. Elles restent enregistr\u00e9es et reviendront au prochain d\u00e9marrage.", "Un altro programma sta usando il file con le tue voci, per esempio un backup. Non si \u00e8 perso nulla.\n\nS\u00ec = riprovare\nNo = iniziare senza. Restano salvate e torneranno al prossimo avvio.", "Another program is using the file with your entries right now, for example a backup. Nothing is lost.\n\nYes = try again\nNo = start without them. They stay saved and are back the next time you open the program.");
            if (Frame.Test != null) { Frame.Note("said.txt", w); return false; }
            return System.Windows.MessageBox.Show(w, Name, MessageBoxButton.YesNo, MessageBoxImage.Information, MessageBoxResult.Yes) == MessageBoxResult.Yes;
        }
        public static T Load<T>(string key, T other)
        {
            while (true)
            {
                try { return Fetch(key, other); }
                catch (Busy)
                {
                    if (Small(key)) return other; if (Again(typeof(IList).IsAssignableFrom(typeof(T)))) continue;
                    string at = Last(key); held.Add(at); seen[At(key)] = new[] { at, Stamp(at) }; return other;          // it stays as it is; what is entered now goes beside it and comes together at the next start
                }
            }
        }
        static T Fetch<T>(string key, T other)
        {
            try { for (int i = 0; i < 20 && Bring(key, typeof(T)); i++) { } } catch (Busy) { throw; } catch (Exception) { }
            string at = Last(key); seen[At(key)] = new[] { at, Stamp(at) }; bad.Remove(at); foreach (string p in new[] { at, at + ".old" }) try
            {
                if (!File.Exists(p)) continue; string s = Take(p); var m = new Json.Move(); object v;
                try { v = Json.Carry(s, typeof(T), m); } catch (Exception) { if (p == at) bad.Add(at); if (!Aside(p, s) && p == at) held.Add(at); continue; }          // broken: the one before is taken, and this one is kept
                bool safe = !m.changed && m.lost.Count == 0 && m.dropped.Count == 0 || Aside(p, s); foreach (string x in m.dropped) Frame.Note("dropped.txt", x);
                if (m.lost.Count > 0 || !safe) { held.Add(at); Say(m); } else if (v == null) { if (p == at) bad.Add(at); continue; } return v == null || m.lost.Count > 0 && (v is IList && ((IList)v).Count == 0 || v is string || v.GetType().IsValueType) ? other : Once(key, p, at, s, (T)v);
            }
            catch (Busy) { throw; }
            catch (Exception) { }
            return other;
        }
        /// A list that was held back because the version of then couldn't read it all: when this one can, it comes in again, together with what was entered since.
        /// Entries whose days still have the older form (world time) are written down in the new one at once, so that they don't move when the PC changes its time zone later. The file as it was stays as .old.
        static T Once<T>(string key, string p, string at, string s, T v)
        {
            if (p != at || held.Contains(at)) return v; try { string n = Json.Out(s); if (n != s) { Put(at, n); seen[At(key)] = new[] { at, Stamp(at) }; } } catch (Exception) { } return v;
        }
        static bool Bring(string key, Type t)          // true = one came in, there may be another behind it
        {
            string p = At(key), later = p + ".next"; if (!File.Exists(later) || !File.Exists(p)) return false; string s = Take(p), l = Take(later); var m = new Json.Move();
            object v = Json.Carry(s, t, m); if (!(v is IList)) return false; if (m.lost.Count > 0) { Frame.Note("errors.txt", Lost(m)); return false; }
            var n = new Json.Move(); Json.Carry(l, t, n); string both = Json.Both(s, l, t); if (n.lost.Count > 0 || both == null || !Aside(p, s) || !Aside(later, l)) return false;
            Put(p, both); held.Remove(p); held.Remove(later); Patient(() => File.Delete(later)); Patient(() => File.Delete(later + ".old")); if (File.Exists(later + ".next")) { Patient(() => File.Move(later + ".next", later)); return true; } return false;
        }
        /// Before the way of saving changes: a copy each time (.before, .before2 ...), never over an older one. -> false when there is none
        static bool Aside(string p, string s)
        {
            try { for (int i = 1; ; i++) { string to = p + ".before" + (i == 1 ? "" : i.ToString()); if (!File.Exists(to)) { File.Copy(p, to); return true; } if (File.ReadAllText(to, Encoding.UTF8) == s) return true; } } catch (Exception) { return false; }
        }
        static string Lost(Json.Move m) { return "LOST: saved by the version before and not taken over: " + string.Join(", ", m.lost.Take(4)) + ". Everything saved must come along: keep a property with the name and type it had (a day that was text stays text), and add a new property beside it for what is new."; }
        static void Say(Json.Move m)
        {
            Frame.Note("errors.txt", Lost(m));
            if (Frame.Test != null || told || Application.Current == null) return; told = true; string w; switch (System.Globalization.CultureInfo.CurrentUICulture.TwoLetterISOLanguageName)
            {
                case "de": w = "Einige deiner fr\u00fcheren Eintr\u00e4ge passen nicht in diese Version. Es ist nichts gel\u00f6scht, sie sind noch genau so aufgehoben. Sag im Chat zu KryoSuite \u201ezur\u00fcck zur alten Version\u201c, dann sind sie wieder da."; break;
                case "es": w = "Algunas de tus entradas anteriores no encajan en esta versi\u00f3n. No se ha borrado nada, siguen guardadas tal como estaban. Dile a KryoSuite en el chat \u00abvuelve a la versi\u00f3n anterior\u00bb y volver\u00e1n."; break;
                case "fr": w = "Certaines de tes entr\u00e9es pr\u00e9c\u00e9dentes ne vont pas dans cette version. Rien n\u2019est effac\u00e9, elles sont gard\u00e9es telles quelles. Dis \u00e0 KryoSuite dans le chat \u00ab reviens \u00e0 la version pr\u00e9c\u00e9dente \u00bb et elles reviendront."; break;
                case "it": w = "Alcune delle tue voci precedenti non entrano in questa versione. Non \u00e8 stato cancellato nulla, sono conservate com\u2019erano. Di\u2019 a KryoSuite nella chat \u00abtorna alla versione precedente\u00bb e torneranno."; break;
                default: w = "Some of your earlier entries don\u2019t fit into this version. Nothing is deleted, they are kept just as they were. Say \u201cgo back to the version before\u201d to KryoSuite in the chat to have them back."; break;
            }
            Application.Current.Dispatcher.BeginInvoke(new Action(() => MessageBox.Show(w)), System.Windows.Threading.DispatcherPriority.ApplicationIdle);
        }
        public static T Load<T>(string key) { return Load(key, default(T)); }
        public static bool Has(string key) { return File.Exists(Last(key)); }
        public static void Delete(string key) { string a = At(key); seen.Remove(a); bad.Remove(a); if (File.Exists(a) && (held.Contains(a) || Last(key) != a)) Aside(a, File.ReadAllText(a, Encoding.UTF8)); for (string p = a; ; p += ".next") { held.Remove(p); bool more = File.Exists(p + ".next"); foreach (string x in new[] { p, p + ".old" }) if (File.Exists(x)) File.Delete(x); if (!more) return; } }
    }

    public static class Json
    {
        static JavaScriptSerializer Tool() { return new JavaScriptSerializer { MaxJsonLength = int.MaxValue, RecursionLimit = 200 }; }
        public static string Write(object v) { return Out(Tool().Serialize(v)); }
        /// Days and times are saved the way the clock on the wall shows them ("2026-12-25T00:00:00"), without a time zone: a birthday stays on its day, wherever the PC is.
        /// The T is written as \u0054. Every reader takes it for a T, and here it tells such a time from text that only looks like one. Other text can't look like that: a backslash in it is always doubled.
        internal static string Out(string s)
        {
            return System.Text.RegularExpressions.Regex.Replace(s, @"(?<="")\\/Date\((-?\d+)\)\\/(?="")", m =>
            {
                var d = Right(Zero.AddMilliseconds(long.Parse(m.Groups[1].Value, System.Globalization.CultureInfo.InvariantCulture))); string t = d.ToString("HH:mm:ss.fff", System.Globalization.CultureInfo.InvariantCulture);
                return d.ToString("yyyy-MM-dd", System.Globalization.CultureInfo.InvariantCulture) + "\\u0054" + (t.EndsWith(".000") ? t.Substring(0, 8) : t);
            });
        }
        /// Back into the form the reader of .NET knows, with the time zone of this PC. The older form is left as it is.
        static string In(string s)
        {
            return System.Text.RegularExpressions.Regex.Replace(s, @"(?<="")(\d{4}-\d\d-\d\d)\\u0054(\d\d:\d\d:\d\d(?:\.\d{3})?)(?="")", m =>
            {
                DateTime d; if (!DateTime.TryParseExact(m.Groups[1].Value + " " + m.Groups[2].Value, new[] { "yyyy-MM-dd HH:mm:ss", "yyyy-MM-dd HH:mm:ss.fff" }, System.Globalization.CultureInfo.InvariantCulture, System.Globalization.DateTimeStyles.None, out d)) return m.Value;
                return "\\/Date(" + ((DateTime.SpecifyKind(d, DateTimeKind.Local).ToUniversalTime().Ticks - Zero.Ticks) / 10000).ToString(System.Globalization.CultureInfo.InvariantCulture) + ")\\/";
            });
        }
        static readonly DateTime Zero = new DateTime(1970, 1, 1, 0, 0, 0, DateTimeKind.Utc);
        /// World time as the clock of this PC shows it. Where the clocks jump at midnight that day has no 0:00, and it stays the day all the same.
        static DateTime Right(DateTime d)
        {
            d = d.ToLocalTime(); if (d.Year < 2) return default(DateTime);
            return d.TimeOfDay == TimeSpan.FromHours(1) && TimeZoneInfo.Local.IsInvalidTime(DateTime.SpecifyKind(d.Date, DateTimeKind.Unspecified)) ? d.Date : d;
        }
        public static T Read<T>(string s) { return (T)Local(Tool().Deserialize<T>(In(s)), 0); }
        public static object Read(string s, Type t) { return Local(Tool().Deserialize(In(s), t), 0); }
        static object None(Type t) { return t.IsValueType ? Activator.CreateInstance(t) : null; }
        static bool Plain(Type t) { t = Nullable.GetUnderlyingType(t) ?? t; return t.IsPrimitive || t.IsEnum || t == typeof(string) || t == typeof(decimal) || t == typeof(DateTime) || t == typeof(TimeSpan) || t == typeof(Guid); }
        /// What another version saved, brought into the shape of this one. Whatever has no place or can't be read for sure is written down in Move, so that nothing goes without a word.
        public static object Carry(string s, Type t, Move m) { object raw = Tool().DeserializeObject(In(s)); m.Look(raw, ""); object v = m.Fit(raw, t, ""); return !m.changed && !m.own && m.lost.Count == 0 && m.dropped.Count == 0 && raw != null ? Read(s, t) : Local(v, 0); }
        public static object Carry(string s, Type t) { return Carry(s, t, new Move()); }
        /// Two lists as one: everything of the first, and of the second what isn't in the first yet (an entry that only has less in it is the same one). null = these are no lists
        public static string Both(string a, string b, Type t)
        {
            var x = Tool().DeserializeObject(In(a)) as object[]; var y = Tool().DeserializeObject(In(b)) as object[]; if (x == null || y == null) return null; var free = x.ToList(); var more = new List<object>(); var how = new Move(); how.Look(x, ""); var one = t != null && t.IsGenericType ? t.GetGenericArguments()[0] : typeof(object);
            foreach (var e in y) { int i = free.FindIndex(f => Within(e, f, one, how)); if (i < 0) { more.Add(e); continue; } var from = e as IDictionary<string, object>; var to = free[i] as IDictionary<string, object>; if (from != null && to != null) foreach (var z in from) if (!to.ContainsKey(z.Key)) to[z.Key] = z.Value; free.RemoveAt(i); } return Write(x.Concat(more).ToArray());
        }
        /// A field the older entry doesn't have: text, or one this version can fill = another entry. Only a number the program works out by itself may be new, and then some text has to be the same.
        static bool Within(object less, object full, Type one, Move how)
        {
            var a = less as IDictionary<string, object>; var b = full as IDictionary<string, object>; if (a == null) return Write(less) == Write(full); if (b == null) return a.Values.Any(v => Write(v) == Write(full)); bool any = false, text = false, extra = false;
            foreach (var x in a) { object w; if (Move.Nothing(x.Value)) continue; if (!b.TryGetValue(x.Key, out w)) { var p = one.GetProperty(x.Key); if (x.Value is string || p != null && p.CanWrite) return false; extra = true; continue; } if (Write(w) != Write(x.Value) && !how.Became(w, x.Value, x.Key)) return false; any = true; if (x.Value is string) text = true; } return any && (text || !extra);
        }
        public class Move
        {
            public bool changed, own;          // own = read here, because the usual way loses it; the same as before
           public readonly List<string> lost = new List<string>(), dropped = new List<string>(); readonly Dictionary<string, int> order = new Dictionary<string, int>();          // the order of the days in a field: 1 day first, 2 month first, 3 both were seen
            static readonly System.Globalization.CultureInfo Same = System.Globalization.CultureInfo.InvariantCulture; static readonly string[] Names = { "Name", "Title", "Text", "Item", "What", "Word", "Value", "Amount" };
            class Slot { public string name; public Type type; public Action<object, object> set; }
            object Lost(string at, object raw, Type t) { string w = raw is object[] || raw is System.Collections.IDictionary || raw is IDictionary<string, object> ? "a list or an entry" : "\"" + Convert.ToString(raw, Same) + "\""; w = (at == "" ? "" : at + " ") + w; if (!lost.Contains(w)) lost.Add(w); return None(t); }
            void Drop(string key) { if (!dropped.Contains(key)) dropped.Add(key); }
            internal static bool Nothing(object v)
            {
                if (v == null) return true; if (v is string) return ((string)v).Trim() == ""; if (v is bool) return !(bool)v; if (v is DateTime) return ((DateTime)v).Year < 2; var l = v as object[]; if (l != null) return l.All(Nothing); var d = v as IDictionary<string, object>; if (d != null) return d.Values.All(Nothing);
                decimal n; return decimal.TryParse(Convert.ToString(v, Same), System.Globalization.NumberStyles.Float, Same, out n) && n == 0;
            }
            static List<Slot> Slots(Type t) { return t.GetProperties().Where(x => x.CanWrite && x.GetSetMethod() != null && x.GetIndexParameters().Length == 0).Select(x => new Slot { name = x.Name, type = x.PropertyType, set = (o, v) => x.SetValue(o, v, null) }).Concat(t.GetFields(BindingFlags.Instance | BindingFlags.Public).Where(x => !x.IsInitOnly).Select(x => new Slot { name = x.Name, type = x.FieldType, set = (o, v) => x.SetValue(o, v) })).ToList(); }
            static bool Known(Type t, string key) { return t.GetMember(key, BindingFlags.Instance | BindingFlags.Public | BindingFlags.IgnoreCase).Length > 0; }
            static bool Alike(string a, string b) { a = a.Replace("_", "").ToLowerInvariant(); b = b.Replace("_", "").ToLowerInvariant(); return Math.Min(a.Length, b.Length) > 3 && (a.EndsWith(b) || b.EndsWith(a) || a.StartsWith(b) || b.StartsWith(a)); }
            static Slot Naming(IEnumerable<Slot> l) { var f = l.Where(x => x.type == typeof(string)).ToList(); return Names.Select(w => f.FirstOrDefault(x => string.Equals(x.name, w, StringComparison.OrdinalIgnoreCase))).FirstOrDefault(x => x != null) ?? f.FirstOrDefault(x => x.name.EndsWith("Name")) ?? f.FirstOrDefault(x => !x.name.EndsWith("Id", StringComparison.OrdinalIgnoreCase)) ?? f.FirstOrDefault(); }
            static string NameKey(IDictionary<string, object> d) { var f = d.Where(x => x.Value is string && ((string)x.Value).Trim() != "").Select(x => x.Key).ToList(); return Names.Select(w => f.FirstOrDefault(x => string.Equals(x, w, StringComparison.OrdinalIgnoreCase))).FirstOrDefault(x => x != null) ?? f.FirstOrDefault(x => x.EndsWith("Name")) ?? f.FirstOrDefault(x => !x.EndsWith("Id", StringComparison.OrdinalIgnoreCase)) ?? f.FirstOrDefault(); }
            static Slot Number(IEnumerable<Slot> l) { return l.FirstOrDefault(x => { var k = Nullable.GetUnderlyingType(x.type) ?? x.type; return (k.IsPrimitive || k == typeof(decimal)) && k != typeof(bool) && k != typeof(char) && !x.name.EndsWith("Id", StringComparison.OrdinalIgnoreCase); }); }

            /// The text of then and the day or number this version made of it are the same thing.
            public bool Became(object text, object v, string at)
            {
                var s = text as string; if (s == null || v is string) return false; DateTime d; decimal n, w; if (v is DateTime) return Day(s, at, out d) && d == Right((DateTime)v);
                return !(v is bool) && KryoNum.Read(s.Trim(), out n) && decimal.TryParse(Convert.ToString(v, Same), System.Globalization.NumberStyles.Float, Same, out w) && n == w;
            }
            /// Kept for each sign (. / -) by itself: 12/25/2026 says nothing about 04.03.2026.
            /// 25/12 and 12/25 show how the days of this field were written, for the ones that could be both.
            public void Look(object raw, string at)
            {
                var l = raw as object[]; if (l != null) { foreach (var x in l) Look(x, at); return; } var d = raw as IDictionary<string, object>; if (d != null) { foreach (var x in d) Look(x.Value, x.Key); return; }
                var m = Parts(raw as string); if (m == null) return; int a = int.Parse(m.Groups[1].Value), b = int.Parse(m.Groups[2].Value), was; at += Sign((string)raw); order.TryGetValue(at, out was); if (a > 12 && b <= 12) order[at] = was | 1; else if (b > 12 && a <= 12) order[at] = was | 2;
            }
            static char Sign(string s) { return s[s.IndexOfAny(new[] { '.', '/', '-' })]; }
            static System.Text.RegularExpressions.Match Parts(string s) { if (s == null) return null; var m = System.Text.RegularExpressions.Regex.Match(s.Trim(), @"^(\d{1,2})\s?[./-]\s?(\d{1,2})\s?[./-]\s?(\d{4}|\d{2})(?:,?\s+(\d{1,2}:\d{2}(?::\d{2})?(?:\s?[AaPp][Mm])?))?$"); return m.Success ? m : null; }
            /// A day somebody typed. Only when it is certain: 04.03.2026 is March for a German and nothing we could know on an American PC, unless the other entries show it.
            bool Day(string s, string at, out DateTime d)
            {
                d = default(DateTime); s = s.Trim(); var here = System.Globalization.CultureInfo.CurrentCulture; var m = Parts(s);
                if (m == null)
                {
                    if (System.Text.RegularExpressions.Regex.IsMatch(s, @"^\d{4}[-/.]\d{1,2}[-/.]\d{1,2}(?:$|[ T]\d)")) return DateTime.TryParse(s, Same, System.Globalization.DateTimeStyles.None, out d);
                    if (!System.Text.RegularExpressions.Regex.IsMatch(s, @"\p{L}{3}") || !System.Text.RegularExpressions.Regex.IsMatch(s, @"\d{4}") || !System.Text.RegularExpressions.Regex.IsMatch(s, @"(?<!\d)\d{1,2}(?!\d)")) return false;          // "4. March 2026", never "March" or "soon"
                    foreach (string c in new[] { here.Name, "", "de-DE", "fr-FR", "es-ES", "it-IT" }) if (DateTime.TryParse(s, new System.Globalization.CultureInfo(c), System.Globalization.DateTimeStyles.None, out d)) return true; return false;
                }
                int a = int.Parse(m.Groups[1].Value), b = int.Parse(m.Groups[2].Value), y = int.Parse(m.Groups[3].Value), seen; char sign = Sign(s); order.TryGetValue(at + sign, out seen); int all = 0; foreach (char c in "./-") { int one; if (order.TryGetValue(at + c, out one)) all |= one; } if (sign == '-' && m.Groups[3].Length == 2 && a > 12) return false;          // 26-03-04: the year can stand in front
                if (y < 100) y = here.Calendar.ToFourDigitYear(y);
                string own = here.DateTimeFormat.ShortDatePattern; bool dayFirst = own.IndexOf('d') < own.IndexOf('M'), monthFirst = !dayFirst && own.IndexOf('M') < own.IndexOf('y');
                bool day; if (a > 12 || a == b) day = true; else if (b > 12) day = false; else if (seen == 1) day = true; else if (seen == 2) day = false; else if (seen == 3) return false; else if (sign == '.' ? dayFirst : dayFirst && (all & 2) == 0) day = true; else if (sign != '.' && monthFirst && (all & 1) == 0) day = false; else return false;
                try { d = new DateTime(y, day ? b : a, day ? a : b); } catch (ArgumentException) { return false; }
                if (m.Groups[4].Success) { DateTime time; if (!DateTime.TryParse(m.Groups[4].Value, Same, System.Globalization.DateTimeStyles.NoCurrentDateDefault, out time)) return false; d = d.Add(time.TimeOfDay); } return true;
            }
            object Value(object raw, Type t, string at)
            {
                var k = Nullable.GetUnderlyingType(t) ?? t; string w = (raw is string ? (string)raw : Convert.ToString(raw, Same)).Trim(); decimal n; DateTime d; TimeSpan p; var any = System.Text.RegularExpressions.RegexOptions.IgnoreCase;
                if (t == typeof(string)) { if (raw is string) return raw; changed = true; if (raw is DateTime) { var l = Right((DateTime)raw); return l.Year < 2 ? "" : l.ToString(l.TimeOfDay == TimeSpan.Zero ? "d" : "g"); } return raw is bool ? w : Convert.ToString(raw, System.Globalization.CultureInfo.CurrentCulture); }
                if (raw is string && (w == "" || w == "-" || w == "\u2013") && k != typeof(char) && k != typeof(bool)) { changed = true; return None(t); }
                if (k == typeof(DateTime)) { if (raw is DateTime) return raw; if (raw is string && Day(w, at, out d)) { changed = true; return d; } return Nothing(raw) ? None(t) : Lost(at, raw, t); }
                if (k == typeof(TimeSpan)) { if (raw is string && TimeSpan.TryParse(w, Same, out p)) { changed = true; return p; } return Nothing(raw) ? None(t) : Lost(at, raw, t); }
                if (k == typeof(bool)) { if (raw is bool) return raw; changed = true; if (System.Text.RegularExpressions.Regex.IsMatch(w, "^(?:true|yes|ja|x|1|done|oui|s[i\u00ed]|\u2713|\u2714)$", any)) return true; if (System.Text.RegularExpressions.Regex.IsMatch(w, "^(?:false|no|nein|0|non|-)$", any)) return false; return Lost(at, raw, t); }
                if (k.IsEnum && raw is string) { changed = true; try { return Enum.Parse(k, w, true); } catch (Exception) { return Lost(at, raw, t); } }
                if (k == typeof(char) || k == typeof(Guid)) try { return Tool().ConvertToType(raw, t); } catch (Exception) { return Lost(at, raw, t); }
                if (raw is DateTime) return Lost(at, raw, t);
                if (raw is string) { changed = true; if (!KryoNum.Read(w, out n)) return Lost(at, raw, t); }
                else if (raw is bool) { changed = true; n = (bool)raw ? 1 : 0; }
                else if (!decimal.TryParse(w, System.Globalization.NumberStyles.Float, Same, out n)) { try { return Convert.ChangeType(raw, k, Same); } catch (Exception) { return Lost(at, raw, t); } }
                try { if (k.IsEnum) return Enum.ToObject(k, (int)n); if (k == typeof(double) || k == typeof(float) || k == typeof(decimal)) return Convert.ChangeType(raw is string || raw is bool ? n : raw, k, Same); if (n != Math.Truncate(n)) { Lost(at, raw, t); n = Math.Round(n, MidpointRounding.AwayFromZero); } return Convert.ChangeType(n, k, Same); } catch (Exception) { return Lost(at, raw, t); }
            }
            object Other(object raw, Type t, string at) { try { return Tool().ConvertToType(raw, t); } catch (Exception) { return Nothing(raw) ? None(t) : Lost(at, raw, t); } }

            public object Fit(object raw, Type t, string at)
            {
                if (raw == null) return None(t); var many = raw as object[]; var one = raw as IDictionary<string, object>;
                if (Plain(t))
                {
                    if (one == null && many == null) return Value(raw, t, at);
                    if (one != null && (Nullable.GetUnderlyingType(t) ?? t) == typeof(TimeSpan) && one.ContainsKey("Ticks")) { own = true; return new TimeSpan(Convert.ToInt64(one["Ticks"])); }
                    if (Nothing(raw)) return None(t); changed = true;
                    if (many != null) { var parts = many.Where(x => x != null).ToList(); if (t == typeof(string) && parts.All(x => !(x is IDictionary<string, object>) && !(x is object[]))) return string.Join(", ", parts.Select(x => (string)Value(x, t, at))); return parts.Count == 1 ? Fit(parts[0], t, at) : Lost(at, raw, t); }
                    string main = t == typeof(string) ? NameKey(one) : null; if (main == null) { var f = one.Where(x => !Nothing(x.Value) && !(x.Value is IDictionary<string, object>) && !(x.Value is object[]) && (t == typeof(string) || !(x.Value is string))).ToList(); if (f.Count == 0 || f.Count > 1 && t != typeof(string)) return Lost(at, raw, t); main = f[0].Key; }
                    foreach (var x in one) if (x.Key != main && !Nothing(x.Value)) Drop(x.Key); return Value(one[main], t, main);
                }
                if (t == typeof(object)) return Other(raw, t, at); var g = t.IsGenericType ? t.GetGenericTypeDefinition() : null;
                if (g == typeof(IDictionary<,>) || g == typeof(Dictionary<,>) || g == typeof(SortedDictionary<,>))
                {
                    var a = t.GetGenericArguments(); var to = (IDictionary)Activator.CreateInstance(t.IsInterface ? typeof(Dictionary<,>).MakeGenericType(a) : t);
                    if (one != null) { foreach (var x in one) { object key = a[0] == typeof(string) ? x.Key : Value(x.Key, a[0], at); if (key == null || to.Contains(key)) Lost(at, x.Key, a[0]); else to[key] = Fit(x.Value, a[1], x.Key); } return to; }
                    if (many == null || a[0] != typeof(string)) return Nothing(raw) ? to : Lost(at, raw, t); changed = true;
                    foreach (var x in many.Where(z => z != null)) { var e = x as IDictionary<string, object>; string key = e == null ? null : NameKey(e); if (key == null || to.Contains(e[key])) { Lost(at, x, t); continue; } to[e[key]] = Plain(a[1]) ? Fit(e.Where(y => y.Key != key).ToDictionary(y => y.Key, y => y.Value), a[1], key) : Fit(x, a[1], key); } return to;
                }
                if (typeof(IDictionary).IsAssignableFrom(t)) return Other(raw, t, at);
                if (typeof(IEnumerable).IsAssignableFrom(t))
                {
                    var inner = t.IsArray ? t.GetElementType() : t.IsGenericType && t.GetGenericArguments().Length == 1 ? t.GetGenericArguments()[0] : null; if (inner == null || inner == typeof(object) || inner.IsAbstract) return Other(raw, t, at);
                    var all = many == null ? Spread(raw, one, inner, at) : many.Where(x => x != null).ToList(); if (many == null) changed = true; else if (all.Count < many.Length) own = true;
                    var list = (IList)Activator.CreateInstance(typeof(List<>).MakeGenericType(inner)); foreach (var x in all) { var y = Fit(x, inner, at); if (y != null) list.Add(y); else Lost(at, x, inner); }          // as many as before, or it is written down
                    if (t.IsArray) { var r = Array.CreateInstance(inner, list.Count); list.CopyTo(r, 0); return r; } if (t.IsAssignableFrom(list.GetType())) return list; try { return Activator.CreateInstance(t, list); } catch (Exception) { return Other(raw, t, at); }
                }
                if (t.IsAbstract || !t.IsValueType && t.GetConstructor(Type.EmptyTypes) == null) return Other(raw, t, at);
                var can = Slots(t); var o = Activator.CreateInstance(t); if (one != null) return Entry(one, t, o, can, at);
                changed = true; if (Nothing(raw)) return o;
                if (many != null) { var lists = can.Where(x => x.type != typeof(string) && typeof(IEnumerable).IsAssignableFrom(x.type)).ToList(); if (lists.Count == 1) { lists[0].set(o, Fit(raw, lists[0].type, lists[0].name)); return o; } return many.Length == 1 ? Fit(many[0], t, at) : Lost(at, raw, t); }
                // a plain word or number that has become an entry: it goes where the name stands
                var best = raw is string ? Naming(can) : raw is DateTime ? can.FirstOrDefault(x => (Nullable.GetUnderlyingType(x.type) ?? x.type) == typeof(DateTime)) : Number(can) ?? Naming(can); if (best == null) return Lost(at, raw, t); best.set(o, Fit(raw, best.type, best.name)); return o;
            }
            /// One thing was saved, a list is wanted: {People: [..]} or {"Anna": 3, "Ben": 4} or really one entry.
            List<object> Spread(object raw, IDictionary<string, object> one, Type inner, string at)
            {
                if (one == null) return Nothing(raw) ? new List<object>() : new List<object> { raw }; if (one.Count == 0) return new List<object>();
                var lists = one.Where(x => x.Value is object[] && (Plain(inner) || !Known(inner, x.Key))).ToList();
                if (lists.Count > 0) { foreach (var x in one) if (!lists.Any(y => y.Key == x.Key) && !Nothing(x.Value)) Drop(x.Key); if (lists.Count(x => !Nothing(x.Value)) > 1) Lost(at, raw, inner); return lists.SelectMany(x => ((object[])x.Value).Where(y => y != null)).ToList(); }
                if (Plain(inner)) { foreach (var x in one) if (!Nothing(x.Value)) Drop(x.Key); return one.Keys.Cast<object>().ToList(); } if (one.Keys.Any(x => Known(inner, x))) return new List<object> { raw };
                var can = Slots(inner); var name = Naming(can); var number = Number(can); if (name == null) return new List<object> { raw }; var made = new List<object>();
                foreach (var x in one)
                {
                    var d = x.Value as IDictionary<string, object>; var e = d != null ? new Dictionary<string, object>(d) : new Dictionary<string, object>(); made.Add(e); if (e.ContainsKey(name.name) && !Nothing(e[name.name])) continue; e[name.name] = x.Key; if (d != null || Nothing(x.Value)) continue;
                    var s = x.Value is string ? can.FirstOrDefault(y => y.type == typeof(string) && y != name) : x.Value is bool ? can.FirstOrDefault(y => y.type == typeof(bool)) : number; if (s != null) e[s.name] = x.Value; else Lost(x.Key, x.Value, inner);
                }
                return made;
            }
            object Entry(IDictionary<string, object> one, Type t, object o, List<Slot> can, string at)
            {
                var free = can.Where(x => !one.Keys.Any(y => string.Equals(y, x.name, StringComparison.OrdinalIgnoreCase))).ToList(); var no = one.Where(x => !Known(t, x.Key) && x.Key != "__type" && !Nothing(x.Value)).Select(x => x.Key).ToList(); int put = 0, gone = 0;
                foreach (var x in one)
                {
                    var s = can.FirstOrDefault(y => y.name == x.Key) ?? can.FirstOrDefault(y => string.Equals(y.name, x.Key, StringComparison.OrdinalIgnoreCase));
                    if (s == null)
                    {
                        if (!no.Contains(x.Key)) continue;          // worked out by the entry itself, or empty
                        // FullName that is now called Name: only words and days, and only when it can be no other
                        var near = x.Value is string || x.Value is DateTime ? free.Where(y => (y.type == typeof(string) || (Nullable.GetUnderlyingType(y.type) ?? y.type) == typeof(DateTime)) && Alike(x.Key, y.name)).ToList() : new List<Slot>();
                        if (near.Count == 1 && no.Count == 1) { s = near[0]; changed = true; } else { Drop(x.Key); gone++; continue; }
                    }
                    if (x.Value == null) { if (!s.type.IsValueType) try { s.set(o, null); } catch (Exception) { } continue; }
                    try { s.set(o, Fit(x.Value, s.type, x.Key)); if (!Nothing(x.Value)) put++; } catch (Exception) { if (!Nothing(x.Value)) Lost(x.Key, x.Value, typeof(object)); }
                }
                if (put == 0 && gone > 0) Lost(at, one, typeof(object)); return o;          // an entry with nothing in it is no entry
            }
        }
        static object Local(object o, int deep)           // times come back in world time: turn them into this PC's time
        {
            if (o == null || deep > 6 || o is string || o.GetType().IsPrimitive) return o; if (o is DateTime) return ((DateTime)o).Kind == DateTimeKind.Utc ? Right((DateTime)o) : o;
            var l = o as IList; if (l != null) { for (int i = 0; i < l.Count; i++) { var n = Local(l[i], deep + 1); if (l[i] is DateTime) l[i] = n; } return o; } var d = o as IDictionary; if (d != null) { foreach (var k in d.Keys.Cast<object>().ToList()) { var n = Local(d[k], deep + 1); if (d[k] is DateTime) d[k] = n; } return o; }
            if (o.GetType().Assembly == typeof(Json).Assembly) foreach (var p in o.GetType().GetProperties()) if (p.CanRead && p.GetIndexParameters().Length == 0) try { var v = p.GetValue(o, null); if (v is DateTime) { if (p.CanWrite) p.SetValue(o, Local(v, 0), null); } else if (v != null && !(v is DependencyObject)) Local(v, deep + 1); } catch (Exception) { }
            return o;
        }
    }

    /// Folders of this PC. During the try-out they all lie in the throwaway folder.
    public static class Places
    {
        public static string Get(Environment.SpecialFolder f) { if (Frame.Test == null) return Environment.GetFolderPath(f); string p = System.IO.Path.Combine(Frame.Test, f.ToString()); Directory.CreateDirectory(p); return p; }
        public static string Get(Environment.SpecialFolder f, Environment.SpecialFolderOption o) { return Get(f); }
    }

    // ---- the usual dialogs, in the program's own look. While it is being tried out nobody is there to answer, so they answer themselves inside the throwaway folder.
    public static class MessageBox
    {
        public static MessageBoxResult Show(string t) { return Show(null, t, Store.Name, MessageBoxButton.OK, MessageBoxImage.None, MessageBoxResult.None); }
        public static MessageBoxResult Show(string t, string c) { return Show(null, t, c, MessageBoxButton.OK, MessageBoxImage.None, MessageBoxResult.None); }
        public static MessageBoxResult Show(string t, string c, MessageBoxButton b) { return Show(null, t, c, b, MessageBoxImage.None, MessageBoxResult.None); }
        public static MessageBoxResult Show(string t, string c, MessageBoxButton b, MessageBoxImage i) { return Show(null, t, c, b, i, MessageBoxResult.None); }
        public static MessageBoxResult Show(string t, string c, MessageBoxButton b, MessageBoxImage i, MessageBoxResult d) { return Show(null, t, c, b, i, d); }
        public static MessageBoxResult Show(Window o, string t) { return Show(o, t, Store.Name, MessageBoxButton.OK, MessageBoxImage.None, MessageBoxResult.None); }
        public static MessageBoxResult Show(Window o, string t, string c) { return Show(o, t, c, MessageBoxButton.OK, MessageBoxImage.None, MessageBoxResult.None); }
        public static MessageBoxResult Show(Window o, string t, string c, MessageBoxButton b) { return Show(o, t, c, b, MessageBoxImage.None, MessageBoxResult.None); }
        public static MessageBoxResult Show(Window o, string t, string c, MessageBoxButton b, MessageBoxImage i) { return Show(o, t, c, b, i, MessageBoxResult.None); }
        public static MessageBoxResult Show(Window o, string t, string c, MessageBoxButton b, MessageBoxImage i, MessageBoxResult d)
        {
            var yes = b == MessageBoxButton.OK || b == MessageBoxButton.OKCancel ? MessageBoxResult.OK : MessageBoxResult.Yes; var no = b == MessageBoxButton.YesNo ? MessageBoxResult.No : MessageBoxResult.Cancel;
            if (Frame.Test != null) { Frame.Note("said.txt", c + ": " + t); return yes; }
            var back = b == MessageBoxButton.OK ? MessageBoxResult.OK : no;
            var a = Ask.Window(c, o); var p = new StackPanel { Margin = new Thickness(24, 20, 24, 18) }; p.Children.Add(new TextBlock { Text = t, TextWrapping = TextWrapping.Wrap, MaxWidth = 440, FontSize = 15 }); var row = new StackPanel { Orientation = Orientation.Horizontal, HorizontalAlignment = HorizontalAlignment.Right, Margin = new Thickness(0, 22, 0, 0) }; p.Children.Add(row);
            Action<string, MessageBoxResult, bool, bool> add = (text, r, main, esc) => { var x = new Button { Content = text, MinWidth = 88, Margin = new Thickness(8, 0, 0, 0), IsDefault = main, IsCancel = esc }; x.Click += (s, e) => { back = r; a.Close(); }; row.Children.Add(x); };
            if (b == MessageBoxButton.OK) add("OK", MessageBoxResult.OK, true, true); else if (b == MessageBoxButton.OKCancel) { add("OK", MessageBoxResult.OK, true, false); add("Cancel", MessageBoxResult.Cancel, false, true); } else { add("Yes", MessageBoxResult.Yes, true, false); add("No", MessageBoxResult.No, false, b == MessageBoxButton.YesNo); if (b == MessageBoxButton.YesNoCancel) add("Cancel", MessageBoxResult.Cancel, false, true); }
            a.Content = p; a.ShowDialog(); return back;
        }
    }
    /// Ask.Text("New name", "Name:", "old") = what was typed, or null after Cancel.
    public static class Ask
    {
        internal static Window Window(string title, Window owner) { var w = new Window { Title = title ?? "", SizeToContent = SizeToContent.WidthAndHeight, ResizeMode = ResizeMode.NoResize, ShowInTaskbar = false, MinWidth = 300 }; owner = owner ?? (Application.Current == null ? null : Application.Current.Windows.OfType<Window>().FirstOrDefault(x => x.IsActive && x != w)); if (owner != null && owner.IsLoaded) { w.Owner = owner; w.WindowStartupLocation = WindowStartupLocation.CenterOwner; } else w.WindowStartupLocation = WindowStartupLocation.CenterScreen; Frame.Dress(w); return w; }
        public static string Text(string title, string question, string start = "")
        {
            if (Frame.Test != null) { Frame.Note("said.txt", title + ": " + question); return string.IsNullOrEmpty(start) ? "Test name" : start + " 2"; }
            string back = null; var a = Window(title, null); var t = new TextBox { Text = start ?? "", MinWidth = 320, Margin = new Thickness(0, 8, 0, 18) }; var p = new StackPanel { Margin = new Thickness(24, 20, 24, 18) }; p.Children.Add(new TextBlock { Text = question, TextWrapping = TextWrapping.Wrap, MaxWidth = 440 }); p.Children.Add(t); var row = new StackPanel { Orientation = Orientation.Horizontal, HorizontalAlignment = HorizontalAlignment.Right }; p.Children.Add(row);
            var ok = new Button { Content = "OK", IsDefault = true, MinWidth = 88 }; ok.Click += (s, e) => { back = t.Text; a.Close(); }; var no = new Button { Content = "Cancel", IsCancel = true, MinWidth = 88, Margin = new Thickness(8, 0, 0, 0) }; row.Children.Add(ok); row.Children.Add(no); a.Content = p; a.Loaded += (s, e) => { t.Focus(); t.SelectAll(); }; a.ShowDialog(); return back;
        }
        public static string Folder(string title = "Choose a folder") { var d = new OpenFolderDialog { Title = title }; return d.ShowDialog() == true ? d.FolderName : null; }
    }
    public abstract class FileAsk
    {
        public string Filter { get; set; } public string FileName { get; set; } public string Title { get; set; } public string DefaultExt { get; set; } public string InitialDirectory { get; set; } public int FilterIndex { get; set; } public bool Multiselect { get; set; } public bool AddExtension { get; set; } public bool CheckFileExists { get; set; } public bool CheckPathExists { get; set; } public bool OverwritePrompt { get; set; } public bool RestoreDirectory { get; set; } public bool ValidateNames { get; set; }
        public string[] FileNames { get; set; } public string SafeFileName { get { return System.IO.Path.GetFileName(FileName ?? ""); } } public string[] SafeFileNames { get { return (FileNames ?? new string[0]).Select(x => System.IO.Path.GetFileName(x)).ToArray(); } }
        protected FileAsk() { FileName = ""; FilterIndex = 1; AddExtension = CheckPathExists = OverwritePrompt = true; }
        protected abstract Microsoft.Win32.FileDialog Real(); protected abstract string Pretend(string ext);
        public bool? ShowDialog() { return ShowDialog(null); }
        public bool? ShowDialog(Window owner)
        {
            if (Frame.Test != null) { string ext = DefaultExt ?? ""; if (ext == "" && !string.IsNullOrEmpty(Filter)) { var q = Filter.Split('|'); if (q.Length > 1) ext = q[1].Split(';')[0].Replace("*", ""); } ext = ext.Trim().TrimStart('.'); if (ext == "" || ext == "*") ext = "txt"; FileName = Pretend(ext); FileNames = new[] { FileName }; Frame.Note("said.txt", (this is SaveFileDialog ? "asked where to save: " : "asked which file to open: ") + FileName); return true; }
            var d = Real(); d.Filter = Filter ?? ""; d.FileName = FileName ?? ""; if (Title != null) d.Title = Title; if (DefaultExt != null) d.DefaultExt = DefaultExt; if (InitialDirectory != null) d.InitialDirectory = InitialDirectory; d.FilterIndex = FilterIndex; d.AddExtension = AddExtension; var r = owner == null ? d.ShowDialog() : d.ShowDialog(owner); FileName = d.FileName; FileNames = d.FileNames; FilterIndex = d.FilterIndex; return r;
        }
    }
    public class OpenFileDialog : FileAsk { protected override Microsoft.Win32.FileDialog Real() { return new Microsoft.Win32.OpenFileDialog { Multiselect = Multiselect }; } protected override string Pretend(string ext) { string p = System.IO.Path.Combine(Frame.Test, "saved." + ext); if (File.Exists(p)) return p; p = System.IO.Path.Combine(Frame.Test, "sample." + ext); if (!File.Exists(p)) File.WriteAllText(p, ext == "json" ? "[]" : ext == "csv" ? "name,number\r\nApple,3\r\nPear,5\r\n" : "First line\r\nSecond line\r\n"); return p; } }
    public class SaveFileDialog : FileAsk { protected override Microsoft.Win32.FileDialog Real() { return new Microsoft.Win32.SaveFileDialog { OverwritePrompt = OverwritePrompt }; } protected override string Pretend(string ext) { return System.IO.Path.Combine(Frame.Test, "saved." + ext); } }
    public class OpenFolderDialog
    {
        public string Title { get; set; } public string FolderName { get; set; } public string InitialDirectory { get; set; } public bool Multiselect { get; set; } public string SelectedPath { get { return FolderName; } set { FolderName = value; } } public string Description { get { return Title; } set { Title = value; } } public bool ShowNewFolderButton { get; set; } public string SafeFolderName { get { return System.IO.Path.GetFileName(FolderName ?? ""); } }
        public bool? ShowDialog(Window owner) { return ShowDialog(); }
        public bool? ShowDialog()
        {
            if (Frame.Test != null) { FolderName = System.IO.Path.Combine(Frame.Test, "sample folder"); Directory.CreateDirectory(FolderName); foreach (string n in new[] { "holiday 1.jpg", "holiday 2.jpg", "Shopping list.txt" }) { string p = System.IO.Path.Combine(FolderName, n); if (!Directory.EnumerateFiles(FolderName).Skip(2).Any()) File.WriteAllText(p, "sample"); } Frame.Note("said.txt", "asked for a folder: " + FolderName); return true; }
            // the modern folder window, which Windows only offers through an interface
            var d = (IFileOpenDialog)new FileOpenDialogRCW(); uint o; d.GetOptions(out o); d.SetOptions(o | 0x20 | 0x40); if (!string.IsNullOrEmpty(Title)) d.SetTitle(Title); var w = Application.Current == null ? null : Application.Current.Windows.OfType<Window>().FirstOrDefault(x => x.IsActive);
            if (d.Show(w == null ? IntPtr.Zero : new WindowInteropHelper(w).Handle) != 0) return false; IShellItem it; d.GetResult(out it); string s; it.GetDisplayName(0x80058000, out s); FolderName = s; return true;
        }
        [ComImport, Guid("DC1C5A9C-E88A-4dde-A5A1-60F82A20AEF7")] class FileOpenDialogRCW { }
        [ComImport, Guid("42f85136-db7e-439c-85f1-e4075d135fc8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)] interface IFileOpenDialog { [PreserveSig] int Show(IntPtr h); void a1(uint n, IntPtr p); void a2(uint i); void a3(out uint i); void a4(IntPtr p, out uint c); void a5(uint c); void SetOptions(uint o); void GetOptions(out uint o); void a6(IShellItem i); void a7(IShellItem i); void a8(out IShellItem i); void a9(out IShellItem i); void b1([MarshalAs(UnmanagedType.LPWStr)] string s); void b2([MarshalAs(UnmanagedType.LPWStr)] out string s); void SetTitle([MarshalAs(UnmanagedType.LPWStr)] string s); void b3([MarshalAs(UnmanagedType.LPWStr)] string s); void b4([MarshalAs(UnmanagedType.LPWStr)] string s); void GetResult(out IShellItem i); }
        [ComImport, Guid("43826D1E-E718-42EE-BC55-A1E261C37BFE"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)] interface IShellItem { void a1(IntPtr p, ref Guid a, ref Guid b, out IntPtr c); void a2(out IShellItem i); void GetDisplayName(uint n, [MarshalAs(UnmanagedType.LPWStr)] out string s); }
    }
    public class FolderBrowserDialog : OpenFolderDialog, IDisposable { public void Dispose() { } }
    public class PrintDialog { readonly System.Windows.Controls.PrintDialog d = Frame.Test == null ? new System.Windows.Controls.PrintDialog() : null; public bool? ShowDialog() { if (d == null) { Frame.Note("said.txt", "asked how to print"); return false; } return d.ShowDialog(); } public double PrintableAreaWidth { get { return d == null ? 700 : d.PrintableAreaWidth; } } public double PrintableAreaHeight { get { return d == null ? 1000 : d.PrintableAreaHeight; } } public void PrintVisual(Visual v, string n) { if (d != null) d.PrintVisual(v, n); } public void PrintDocument(System.Windows.Documents.DocumentPaginator p, string n) { if (d != null) d.PrintDocument(p, n); } }
    public static class Clipboard
    {
        static string mine = "";
        public static void SetText(string t) { if (Frame.Test != null) { mine = t ?? ""; Frame.Note("said.txt", "copied: " + t); return; } for (int i = 0; ; i++) try { System.Windows.Clipboard.SetDataObject(t ?? "", true); return; } catch (COMException) { if (i > 4) throw; System.Threading.Thread.Sleep(60); } }
        public static string GetText() { return Frame.Test != null ? mine : System.Windows.Clipboard.GetText(); } public static bool ContainsText() { return Frame.Test != null ? mine != "" : System.Windows.Clipboard.ContainsText(); } public static void Clear() { if (Frame.Test == null) System.Windows.Clipboard.Clear(); mine = ""; }
        public static void SetImage(BitmapSource b) { if (Frame.Test == null) System.Windows.Clipboard.SetImage(b); else Frame.Note("said.txt", "copied a picture"); } public static bool ContainsImage() { return Frame.Test == null && System.Windows.Clipboard.ContainsImage(); } public static BitmapSource GetImage() { return Frame.Test == null ? System.Windows.Clipboard.GetImage() : null; }
    }
    /// Opens a file, folder or web address in the program Windows uses for it. Nothing is opened during the try-out.
    public static class Opener
    {
        public static Process Open(string what) { if (Frame.Test != null) { Frame.Note("said.txt", "wants to open: " + what); return null; } return Process.Start(new ProcessStartInfo(what) { UseShellExecute = true }); }
        public static Process Open(string what, string with) { if (Frame.Test != null) { Frame.Note("said.txt", "wants to open: " + what + " " + with); return null; } return Process.Start(what, with); }
        public static Process Open(ProcessStartInfo i) { if (Frame.Test != null) { Frame.Note("said.txt", "wants to open: " + i.FileName + " " + i.Arguments); return null; } return Process.Start(i); }
    }

    /// Newer C# that this compiler doesn't have, written another way by KryoSuite.
    public static class Old
    {
        public static R With<T, R>(T o, Func<T, R> f) where T : class { return o == null ? default(R) : f(o); }
        public static R Or<T, R>(T o, Func<T, object> f, R other) where T : class { if (o == null) return other; var r = f(o); return r == null ? other : (R)r; }
        public static void Do<T>(T o, Action<T> f) where T : class { if (o != null) f(o); }
    }
}

// the names newer programs use for the same things
namespace System.Text.Json
{
    public class JsonSerializerOptions { public bool WriteIndented { get; set; } public bool PropertyNameCaseInsensitive { get; set; } }
    public static class JsonSerializer { public static string Serialize(object v) { return KryoApp.Json.Write(v); } public static string Serialize(object v, JsonSerializerOptions o) { return KryoApp.Json.Write(v); } public static string Serialize<T>(T v) { return KryoApp.Json.Write(v); } public static string Serialize<T>(T v, JsonSerializerOptions o) { return KryoApp.Json.Write(v); } public static T Deserialize<T>(string s) { return KryoApp.Json.Read<T>(s); } public static T Deserialize<T>(string s, JsonSerializerOptions o) { return KryoApp.Json.Read<T>(s); } }
}
namespace Newtonsoft.Json
{
    public enum Formatting { None, Indented }
    public static class JsonConvert { public static string SerializeObject(object v) { return KryoApp.Json.Write(v); } public static string SerializeObject(object v, Formatting f) { return KryoApp.Json.Write(v); } public static T DeserializeObject<T>(string s) { return KryoApp.Json.Read<T>(s); } }
}
