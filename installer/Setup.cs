// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// Setup.cs - the one file a person double-clicks. Installs, repairs and removes KryoSuite in any folder, without admin rights.
// Built with the C# compiler that is part of Windows; needs only what every Windows 10 and 11 has. The program files lie behind the program itself as a zip.
// /quiet /dir="folder" /repair /desktop /close /uninstall /removechats /removeoutput /removemodels   (and for tests: /menu="folder" /desk="folder" /key="registry key" /noregister)
// Exit codes: 0 done, 2 not enough room, 3 still running, 4 this file is damaged, 5 something else, 6 a newer KryoSuite is there, 7 this folder can't be used
using System; using System.Collections.Generic; using System.Diagnostics; using System.Drawing; using System.IO; using System.IO.Compression; using System.Linq; using System.Management; using System.Net; using System.Reflection;
using System.Runtime.InteropServices; using System.Runtime.InteropServices.ComTypes; using System.Security.Cryptography; using System.Text; using System.Threading; using System.Windows.Forms; using Microsoft.Win32;
[assembly: AssemblyTitle("KryoSuite Setup")] [assembly: AssemblyProduct("KryoSuite")] [assembly: AssemblyCompany(Built.Maker)] [assembly: AssemblyCopyright("Copyright " + Built.Since + " " + Built.Maker)] [assembly: AssemblyVersion(Built.Version + ".0")] [assembly: AssemblyFileVersion(Built.Version + ".0")]

class Plain : Exception { public int Code; public Plain(int code, string text) : base(text) { Code = code; } }      // text = a plain sentence for the person

class Part : Stream {       // a piece of a file, read as if it were a file of its own
  Stream s; long at, len, pos; public Part(Stream s, long at, long len) { this.s = s; this.at = at; this.len = len; }
  public override bool CanRead { get { return true; } } public override bool CanSeek { get { return true; } } public override bool CanWrite { get { return false; } } public override long Length { get { return len; } }
  public override long Position { get { return pos; } set { pos = value; } } public override void Flush() { }
  public override long Seek(long o, SeekOrigin w) { pos = w == SeekOrigin.Begin ? o : w == SeekOrigin.Current ? pos + o : len + o; return pos; }
  public override int Read(byte[] b, int o, int n) { if (pos >= len) return 0; s.Position = at + pos; int k = s.Read(b, o, (int)Math.Min(n, len - pos)); pos += k; return k; }
  public override void SetLength(long v) { throw new NotSupportedException(); } public override void Write(byte[] b, int o, int n) { throw new NotSupportedException(); }
}

class Row { public string Hash, Path; public long Size; }

[ComImport, Guid("00021401-0000-0000-C000-000000000046")] class ShellLink { }
[ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("000214F9-0000-0000-C000-000000000046")] interface IShellLinkW {
  void GetPath(IntPtr f, int n, IntPtr d, uint g); void GetIDList(out IntPtr p); void SetIDList(IntPtr p); void GetDescription(IntPtr s, int n); void SetDescription([MarshalAs(UnmanagedType.LPWStr)] string s);
  void GetWorkingDirectory(IntPtr s, int n); void SetWorkingDirectory([MarshalAs(UnmanagedType.LPWStr)] string s); void GetArguments(IntPtr s, int n); void SetArguments([MarshalAs(UnmanagedType.LPWStr)] string s);
  void GetHotkey(out short k); void SetHotkey(short k); void GetShowCmd(out int c); void SetShowCmd(int c); void GetIconLocation(IntPtr s, int n, out int i); void SetIconLocation([MarshalAs(UnmanagedType.LPWStr)] string s, int i);
  void SetRelativePath([MarshalAs(UnmanagedType.LPWStr)] string s, uint r); void Resolve(IntPtr h, uint f); void SetPath([MarshalAs(UnmanagedType.LPWStr)] string s);
}

static class Work {
  public const string Name = "KryoSuite", Version = Built.Label, New = ".kryosuite-new", Mine = "KryoSuite-Setup.exe";
  static readonly string[] Ours = { "app", "runtime", "setup", "licenses", "guide", "extras" };
  public static string Key = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\KryoSuite", Begun = @"Software\KryoSuite";
  public static string Menu = Environment.GetFolderPath(Environment.SpecialFolder.Programs), Desk = Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory); public static bool Register = true, Icon = false, Inside = false; public static string Args = "";
  public static Action<string, double> Tell = (t, d) => { };
  public static string Me { get { return Application.ExecutablePath; } }
  [DllImport("kernel32", CharSet = CharSet.Unicode, SetLastError = true)] static extern bool GetDiskFreeSpaceEx(string p, out ulong free, out ulong total, out ulong all);

  // ---- the files behind this program
  static long End(Stream f) {
    var r = new BinaryReader(f); f.Position = 0x3C; int pe = r.ReadInt32(); f.Position = pe + 6; int n = r.ReadUInt16(); f.Position = pe + 20; int opt = r.ReadUInt16(); long end = 0;
    for (int i = 0; i < n; i++) { f.Position = pe + 24 + opt + 40 * i + 16; long size = r.ReadUInt32(), at = r.ReadUInt32(); end = Math.Max(end, at + size); } return end; }
  static ZipArchive Open(Stream f) {
    try { long e = End(f); f.Position = e; var r = new BinaryReader(f); if (Encoding.ASCII.GetString(r.ReadBytes(8)) != "KRYOPAY1") throw new InvalidDataException(); long n = r.ReadInt64(); if (n <= 0 || e + 16 + n > f.Length) throw new InvalidDataException(); return new ZipArchive(new Part(f, e + 16, n), ZipArchiveMode.Read); }
    catch (Exception x) { if (x is Plain) throw; throw Damaged(); } }
  static Plain Damaged() { return new Plain(4, "This setup file is damaged or incomplete. Please copy or download it again."); }
  /// "#+ ": a file in a folder that setups before 0.2.18 don't know. Meeting such a folder in the list, they take the KryoSuite for not installed and put the old version over the newer one; a line with # they skip.
  /// A folder that this setup doesn't know is skipped here in the same way, so the next new folder can't bring that back.
  static List<Row> Rows(TextReader t) { var l = new List<Row>(); string s; while ((s = t.ReadLine()) != null) { bool later = s.StartsWith("#+ "); if (later) s = s.Substring(3); else if (s.StartsWith("#")) continue; var p = s.Split(new[] { ' ' }, 3); if (p.Length == 3 && (!later || Safe(p[2].Replace('/', '\\')))) l.Add(new Row { Hash = p[0], Size = long.Parse(p[1]), Path = p[2].Replace('/', '\\') }); } return l; }
  /// The second line of our list. No other program writes it.
  public const string Mark = "# KryoSuite file list 7c1f4c0e-2f5b-4d0a-9a55-6e1f0b8d2a93";
  static readonly string[] Known = { @"setup\start.py", @"setup\conf.py", @"app\home\places.py", @"app\home\home_server.py", @"app\home\KryoSuite.ps1", @"app\home\web\index.html" };
  /// A list file, only when it is really ours: version, mark, and nothing but places inside our folders.
  static List<Row> List(string f) { try { if (!File.Exists(f)) return null; using (var t = new StreamReader(f, Encoding.UTF8)) { var v = t.ReadLine(); if (v == null || !v.StartsWith("# version ") || t.ReadLine() != Mark) return null; var l = Rows(t); return l.Count > 0 && l.All(r => Safe(r.Path)) ? l : null; } } catch (Exception e) { if (e is IOException || e is UnauthorizedAccessException || e is FormatException) return null; throw; } }
  /// The KryoSuite in a folder: our own list, and at least one of our own program files beside it with the checksum from the list. Else null: somebody else's folder.
  public static List<Row> Installed(string dir) {
    var l = List(Path.Combine(dir, @"setup\files.txt")); if (l == null) return null; var half = List(Path.Combine(dir, New, "files.txt"));      // an update that was cut off: some files are the new ones already
    return l.Concat(half ?? new List<Row>()).Any(r => Known.Contains(r.Path, StringComparer.OrdinalIgnoreCase) && Same(Path.Combine(dir, r.Path), r)) ? l : null; }
  /// All checksums we know for the files in this folder: place -> checksums.
  static ILookup<string, string> Sums(string dir) { return (List(Path.Combine(dir, @"setup\files.txt")) ?? new List<Row>()).Concat(List(Path.Combine(dir, New, "files.txt")) ?? new List<Row>()).Concat(Self(Path.Combine(dir, @"setup\files.txt"))).Concat(Self(Path.Combine(dir, New, "files.txt"))).ToLookup(r => r.Path, r => r.Hash, StringComparer.OrdinalIgnoreCase); }
  /// The checksum of the copy of this program in setup\, written down as "# setup <checksum>".
  static IEnumerable<Row> Self(string f) { var o = new List<Row>(); if (List(f) != null) foreach (var s in File.ReadAllLines(f)) if (s.StartsWith("# setup ")) o.Add(new Row { Hash = s.Substring(8).Trim(), Path = @"setup\" + Mine }); return o; }
  public static string Aside = null;
  /// Does the way to this place inside the folder lead through a link? Then what is there belongs to another place and is never touched.
  static bool Through(string dir, string path) { var at = dir; foreach (var x in path.Split('\\')) { at = Path.Combine(at, x); if (Directory.Exists(at) && Linked(at)) return true; } return false; }
  /// Makes room at a place. Only a file that is ours, unchanged, is deleted; every other one is moved to the folder "set-aside" and stays there.
  static bool Scanner(Exception e) { int c = Marshal.GetHRForException(e) & 0xFFFF; return c == 225 || c == 226; }      // a virus scanner has blocked this file: it is the scanner's now
  static void Clear(string dir, string path, ILookup<string, string> sums) {
    var f = Path.Combine(dir, path); if (!File.Exists(f) || Through(dir, path)) return; bool ours = false; if (sums[path].Any()) { var h = ""; var was = Stamp(f); try { Try(() => h = Hash(f)); } catch (IOException e) { if (Scanner(e)) return; throw; } ours = sums[path].Contains(h) && Drop(f, was); } if (!ours) Keep(dir, f, path); }
  /// Moves a file that isn't ours to the folder "set-aside".
  static void Keep(string dir, string f, string path) {
    if (Aside == null) Aside = Path.Combine(dir, "set-aside", DateTime.Now.ToString("yyyyMMdd-HHmmss")); var to = Path.Combine(Aside, path); Directory.CreateDirectory(Path.GetDirectoryName(to)); for (int i = 2; File.Exists(to); i++) to = Path.Combine(Aside, path + "." + i); Try(() => File.Move(f, to)); }
  static string Said(string a) { var b = Aside == null ? null : "Files that KryoSuite didn't know, or that were changed, were not deleted. They are in " + Aside + "."; return a == null ? b : b == null ? a : a + " " + b; }
  /// The version in a folder; "0" = there, but it doesn't say.
  public static string Has(string dir) { try { using (var t = new StreamReader(Path.Combine(dir, @"setup\files.txt"), Encoding.UTF8)) { var s = t.ReadLine() ?? ""; return s.StartsWith("# version ") ? s.Substring(10).Trim() : "0"; } } catch (Exception) { return "0"; } }
  public static int Than(string dir) { Version a, b; if (!System.Version.TryParse(Has(dir).Split(' ')[0], out a)) a = new Version(0, 0); System.Version.TryParse(Built.Version, out b); return a.CompareTo(b); }      // 1 = the one in the folder is newer
  static bool Safe(string p) { return !p.Contains("..") && !p.Contains(":") && !p.StartsWith("\\") && Ours.Contains(p.Split('\\')[0].ToLowerInvariant()); }
  static string Hash(string f) { using (var h = SHA256.Create()) using (var s = new FileStream(f, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete, 1 << 20)) return Hex(h.ComputeHash(s)); }
  static string Hex(byte[] b) { return BitConverter.ToString(b).Replace("-", "").ToLowerInvariant(); }
  static bool Same(string f, Row r) { try { return new FileInfo(f).Exists && new FileInfo(f).Length == r.Size && Hash(f) == r.Hash; } catch (IOException) { return false; } catch (UnauthorizedAccessException) { return false; } }

  // ---- where
  public static string Before() { try { using (var k = Registry.CurrentUser.OpenSubKey(Key)) { var d = k == null ? null : k.GetValue("InstallLocation") as string; return d != null && Installed(d) != null ? d : null; } } catch (Exception) { return null; } }
  public static string Usual() {
    if (Register) try { using (var k = Registry.CurrentUser.OpenSubKey(Begun)) { var d = k == null ? null : k.GetValue("Begun") as string; if (d != null && Directory.Exists(Path.Combine(d, New))) return d; } } catch (Exception) { }      // an install that was cut off goes on where it was
    var l = Environment.GetEnvironmentVariable("LOCALAPPDATA"); if (!string.IsNullOrEmpty(l) && Directory.Exists(l)) return Path.Combine(l, "Programs", Name); return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", Name); }
  /// The name of the service that copies this folder to the internet, as far as Windows and the folder names tell; else null.
  static string Cloud(string dir) {
    string d = dir.TrimEnd('\\') + "\\"; Func<string, bool> under = o => !string.IsNullOrEmpty(o) && o.Length > 3 && d.StartsWith(o.TrimEnd('\\') + "\\", StringComparison.OrdinalIgnoreCase);
    foreach (var n in new[] { "OneDrive", "OneDriveConsumer", "OneDriveCommercial" }) if (under(Environment.GetEnvironmentVariable(n))) return "OneDrive";
    foreach (var n in new[] { "LOCALAPPDATA", "APPDATA" }) try { foreach (System.Text.RegularExpressions.Match m in System.Text.RegularExpressions.Regex.Matches(File.ReadAllText(Path.Combine(Environment.GetEnvironmentVariable(n) ?? "", @"Dropbox\info.json")), "\"(?:path|root_path)\"\\s*:\\s*(\"(?:[^\"\\\\]|\\\\.)*\")")) if (under(Plain_(m.Groups[1].Value))) return "Dropbox"; } catch (Exception) { }
    try { if (new DriveInfo(Path.GetPathRoot(dir)).VolumeLabel.StartsWith("Google Drive", StringComparison.OrdinalIgnoreCase)) return "Google Drive"; } catch (Exception) { }
    foreach (var x in d.ToLowerInvariant().Split('\\')) { if (x == "dropbox" || x.StartsWith("dropbox (")) return "Dropbox"; if (x == "google drive" || x == "googledrive" || x == "my drive" || x == "meine ablage" || x.StartsWith("google drive (")) return "Google Drive"; if (x == "onedrive" || x.StartsWith("onedrive - ")) return "OneDrive"; if (x == "iclouddrive" || x == "icloud drive") return "iCloud"; }
    return null; }
  /// A text out of a settings file, without its quotes and backslashes.
  static string Plain_(string q) { return System.Text.RegularExpressions.Regex.Replace(q.Substring(1, q.Length - 2), @"\\(u([0-9a-fA-F]{4})|.)", m => m.Groups[2].Success ? ((char)Convert.ToInt32(m.Groups[2].Value, 16)).ToString() : m.Groups[1].Value); }
  // ---- what a removal leaves behind
  const string Left = "kryosuite-left.txt", LeftMark = "# KryoSuite left these here 2d9b7f36-41c8-4f6e-b0a7-93e5c1d84a0f";
  // ---- a removal that has begun its last steps: from here on nothing else shows that this was KryoSuite, so this note goes last
  const string Going = @"setup\removing.txt", GoingMark = "# KryoSuite is being removed 7c41e0b2-5d3a-4f19-9b86-2ad07f6e1c35";
  static string[] Begun_(string dir) {
    try { var f = Path.Combine(dir, Going); if (Through(dir, "setup") || !File.Exists(f) || new FileInfo(f).Length > 1000000) return null; var l = File.ReadAllLines(f, Encoding.UTF8);
      return l.Length > 3 && l[1] == GoingMark && string.Equals(l[2], dir.TrimEnd('\\'), StringComparison.OrdinalIgnoreCase) ? l.Skip(3).ToArray() : null; } catch (IOException) { return null; } catch (UnauthorizedAccessException) { return null; } }
  static void Begin_(string dir, bool chats, bool output, bool models, List<string> where, List<string> away) {
    try { using (var o = File.Create(Path.Combine(dir, Going))) { var b = Encoding.UTF8.GetBytes(string.Join("\n", new[] { "KryoSuite is being removed from this folder. If this stays, please remove it once more.", GoingMark, dir.TrimEnd('\\'), (chats ? "c" : "") + (output ? "o" : "") + (models ? "m" : "") + "." }.Concat(MadeIn == null ? new string[0] : new[] { "made " + MadeIn }).Concat(where.Select(x => "where " + x)).Concat(away.Select(x => "away " + x))) + "\n"); o.Write(b, 0, b.Length); o.Flush(true); } } catch (IOException) { } catch (UnauthorizedAccessException) { } }
  /// Only an empty folder "setup" of ours is left: nothing beside it, or beside our own note for this very folder.
  static bool Shell_(string dir) {
    try { var d = Path.Combine(dir, "setup"); if (!Directory.Exists(d) || Linked(d) || Directory.EnumerateFileSystemEntries(d).Any()) return false; if (Directory.EnumerateFileSystemEntries(dir).Count() == 1) return true;
      var f = Path.Combine(dir, Left); if (!IsLeft(f)) return false; var l = File.ReadAllLines(f, Encoding.UTF8); return l.Length > 2 && string.Equals(l[2], dir.TrimEnd('\\'), StringComparison.OrdinalIgnoreCase); } catch (IOException) { return false; } catch (UnauthorizedAccessException) { return false; } }
  /// In "setup" lies nothing but that note, or nothing at all: then the folder is ours and goes. A file of the person's in it stays and is named.
  static bool Bare_(string dir) { try { var d = Path.Combine(dir, "setup"); return Directory.Exists(d) && !Linked(d) && Directory.EnumerateFileSystemEntries(d).All(x => x.Equals(Path.Combine(dir, Going), StringComparison.OrdinalIgnoreCase)) && (Begun_(dir) != null || Shell_(dir)); } catch (IOException) { return false; } catch (UnauthorizedAccessException) { return false; } }
  static bool IsLeft(string f) { try { return File.Exists(f) && File.ReadLines(f, Encoding.UTF8).Skip(1).FirstOrDefault() == LeftMark; } catch (IOException) { return false; } catch (UnauthorizedAccessException) { return false; } }
  /// What is in the folder now: its own entries and those of data\, without our note and without a half-done install.
  static List<string> There(string dir) {
    var o = Directory.EnumerateFileSystemEntries(dir).Select(Path.GetFileName).Where(n => n != New && n != Left && !(n == "setup" && Bare_(dir))).ToList(); var data = Path.Combine(dir, "data");
    if (Directory.Exists(data)) { if (Linked(data)) o.Add("data>"); else o.AddRange(Directory.EnumerateFileSystemEntries(data).Select(x => @"data\" + Path.GetFileName(x))); } return o; }
  /// Written at the end of a removal that left something: our mark, this very folder, and every name that stayed. A file of that name that isn't ours is never touched.
  static void Note(string dir) {
    var f = Path.Combine(dir, Left); if (!Directory.Exists(dir) || File.Exists(f) && !IsLeft(f)) return;
    try { var l = There(dir); if (l.Count == 0) { Drop(f); return; } File.WriteAllLines(f, new[] { "KryoSuite was removed from this folder. What is still here is yours. With this note the next KryoSuite finds it again; you may delete the note.", LeftMark, dir }.Concat(l), new UTF8Encoding(false)); } catch (IOException) { } catch (UnauthorizedAccessException) { } }
  /// Only what our own removal left: the note is ours, was written for this very folder, and nothing has come into it since. Anything else is somebody else's folder.
  static bool Leftovers(string dir) {
    var f = Path.Combine(dir, Left); if (!IsLeft(f)) return false; var l = File.ReadAllLines(f, Encoding.UTF8); if (l.Length < 4 || !string.Equals(l[2], dir.TrimEnd('\\'), StringComparison.OrdinalIgnoreCase)) return false;
    var known = new HashSet<string>(l.Skip(3), StringComparer.OrdinalIgnoreCase); return There(dir).All(known.Contains); }
  /// Other people's files are in there: not KryoSuite, not what it left behind, not an install that was cut off.
  static bool Foreign(string d) {
    if (!Directory.Exists(d) || !Directory.EnumerateFileSystemEntries(d).Any() || Installed(d) != null || Leftovers(d) || Begun_(d) != null || Shell_(d)) return false;
    if (List(Path.Combine(d, New, "files.txt")) != null || Directory.Exists(Path.Combine(d, New)) && Directory.GetFileSystemEntries(d).Length == 1) return false;
    try { var s = Read(Path.Combine(d, "kryosuite.json")); return !new[] { "version", "ports", "setup", "home" }.All(k => s.Contains("\"" + k + "\"")); } catch (Exception) { return true; } }
  /// The folder that will really be used: a folder with other things in it gets a KryoSuite folder of its own.
  public static string Place(string dir) {
    try { return Place_(dir); }
    catch (UnauthorizedAccessException) { throw new Plain(7, "Windows doesn't let KryoSuite look into that folder. Please choose another one."); }
    catch (System.Security.SecurityException) { throw new Plain(7, "Windows doesn't let KryoSuite look into that folder. Please choose another one."); }
    catch (IOException) { throw new Plain(7, "That folder or drive can't be read. Please choose another one."); } }
  static string Place_(string dir) {
    try { dir = Path.GetFullPath(dir.Trim().Trim('"')); } catch (Exception) { throw new Plain(7, "That isn't a folder name Windows knows."); }
    if (dir.StartsWith(@"\\")) throw new Plain(7, "Please choose a folder on this PC, not one on the network.");
    if (!Directory.Exists(Path.GetPathRoot(dir))) throw new Plain(7, "There is no drive " + Path.GetPathRoot(dir) + " on this PC, or it is empty. Please choose another one.");
    if (Installed(dir) == null) { DriveInfo at = null; try { at = new DriveInfo(Path.GetPathRoot(dir)); } catch (ArgumentException) { }
      if (at != null && at.DriveType == DriveType.Network) throw new Plain(7, "Drive " + dir.Substring(0, 2) + " is on another computer. Please choose a folder on this PC.");
      if (at != null && at.DriveType == DriveType.CDRom) throw new Plain(7, "Nothing can be saved on drive " + dir.Substring(0, 2) + ". Please choose another one.");
      if (at != null && at.IsReady && at.DriveFormat.StartsWith("FAT", StringComparison.OrdinalIgnoreCase)) throw new Plain(7, "Drive " + dir.Substring(0, 2) + " can't hold files over 4 GB (it is formatted as " + at.DriveFormat + "), and most models are larger. Please choose another drive."); }
    var cloud = Cloud(dir); if (cloud != null && Installed(dir) == null) throw new Plain(7, cloud + " copies that folder to the internet, and your chats would go along. Please choose a folder outside " + cloud + ".");
    if (Path.GetPathRoot(dir) == dir || Foreign(dir)) { dir = Path.Combine(dir, Name); if (Foreign(dir)) throw new Plain(7, "There are other files in that folder. Please choose an empty one."); }
    return dir.TrimEnd('\\'); }

  // ---- is it running?
#if HOOKS
  static int silent = int.Parse(Environment.GetEnvironmentVariable("KRYO_NO_ANSWER") ?? "0");      // so many questions stay without an answer
#endif
  /// Asks Windows (WMI). Now and then it never answers, so every question has a time limit and is asked up to three times. null = no answer at all.
  static List<Dictionary<string, object>> Ask(string scope, string query) {
    for (int i = 0; i < 3; i++) {
      List<Dictionary<string, object>> got = null; Exception bad = null; var done = new ManualResetEvent(false);
      new Thread(() => { try {
#if HOOKS
        if (Interlocked.Decrement(ref silent) >= 0) Thread.Sleep(Timeout.Infinite);
#endif
        var l = new List<Dictionary<string, object>>(); using (var q = new ManagementObjectSearcher(scope, query)) using (var all = q.Get()) foreach (ManagementBaseObject o in all) using (o) { var r = new Dictionary<string, object>(); foreach (PropertyData x in o.Properties) r[x.Name] = x.Value; l.Add(r); } got = l; }
        catch (Exception e) { bad = e; } finally { done.Set(); } }) { IsBackground = true }.Start();
      if (done.WaitOne(6000)) { if (bad != null) throw bad; return got; } }
    return null; }
  public static List<Process> Running(string dir) {
    var hit = new List<Process>(); int me = Process.GetCurrentProcess().Id; string d = dir.TrimEnd('\\') + "\\";
    var engine = Engine(dir); var child = new List<int[]>(); var ours = new HashSet<int>();
    try { var every = Ask(@"root\cimv2", "SELECT ProcessId, ParentProcessId, CreationDate, ExecutablePath, CommandLine FROM Win32_Process");
      if (every == null) throw new Plain(3, "Windows doesn't say right now which programs are open, so nothing was changed. Please try again in a moment. If it stays like this, restart the PC.");
      foreach (var o in every) {
      int id = Convert.ToInt32(o["ProcessId"]); string exe = o["ExecutablePath"] as string ?? "", cmd = o["CommandLine"] as string ?? "", n = Path.GetFileName(exe).ToLowerInvariant(); if (id == me) continue;
      bool inside = exe.StartsWith(d, StringComparison.OrdinalIgnoreCase) && n != Mine.ToLowerInvariant(), uses = (n == "powershell.exe" || n == "wscript.exe" || new[] { "msedge.exe", "brave.exe", "chrome.exe", "vivaldi.exe", "chromium.exe" }.Contains(n) || n == "llama-server.exe") && (cmd.IndexOf(d + "app\\", StringComparison.OrdinalIgnoreCase) >= 0 || cmd.IndexOf(d + "data\\", StringComparison.OrdinalIgnoreCase) >= 0);
      bool runs = engine != null && (engine[2] == id.ToString() && Born(o) != 0 && Math.Abs(Born(o) - double.Parse(engine[3])) < 1500 || n != "powershell.exe" && Regex_(cmd, "--port\"?\\s+\"?" + engine[0] + "(\\D|$)") && Long(Preset(cmd)).Equals(engine[1], StringComparison.OrdinalIgnoreCase));
      if (n == "llama-server.exe" && (inside || uses) || runs) ours.Add(id); child.Add(new[] { id, Convert.ToInt32(o["ParentProcessId"]) });
      if (inside || uses || runs) try { hit.Add(Process.GetProcessById(id)); } catch (ArgumentException) { } } } catch (ManagementException) { }
    foreach (var c in child) if (ours.Contains(c[1]) && !hit.Any(p => p.Id == c[0])) try { var p = Process.GetProcessById(c[0]); if (Is(p, "llama-server") && p.StartTime >= Process.GetProcessById(c[1]).StartTime) hit.Add(p); } catch (Exception) { }
    return hit; }
  static double Born(Dictionary<string, object> o) { try { return (ManagementDateTimeConverter.ToDateTime((string)o["CreationDate"]).ToUniversalTime() - new DateTime(1970, 1, 1)).TotalMilliseconds; } catch (Exception) { return 0; } }
  static string Preset(string cmd) { var m = System.Text.RegularExpressions.Regex.Match(cmd, "--models-preset\"?\\s+(?:\"([^\"]+)\"|(\\S+))"); return m.Groups[1].Value + m.Groups[2].Value; }
  [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern uint GetLongPathName(string s, StringBuilder l, uint n);
  static string Long(string s) { try { if (s == "") return ""; s = Path.GetFullPath(s); var b = new StringBuilder(2000); return GetLongPathName(s, b, 2000) > 0 ? b.ToString() : s; } catch (Exception) { return s; } }
  /// This install's chat engine wherever it lies: our port and our list of models, or the one we noted when we started it (number, beginning). The program alone says nothing, the person may use the same one. null = none is set up.
  static string[] Engine(string dir) {
    try { var j = Json(Path.Combine(dir, "kryosuite.json")); object v, e, l; if (j == null || !j.TryGetValue("engine_exe", out e) || !(e is string) || (string)e == "") return null;
      int port = 8080; if (j.TryGetValue("ports", out v) && v is Dictionary<string, object> && ((Dictionary<string, object>)v).TryGetValue("engine", out v)) port = Convert.ToInt32(v);
      Func<string, string> full = s => Path.GetFullPath(Path.Combine(dir, Environment.ExpandEnvironmentVariables(s)));
      string data = j.TryGetValue("data", out v) && v is string && (string)v != "" ? full((string)v) : Path.Combine(dir, "data"), pid = "", born = "0"; var r = Json(Path.Combine(data, @"run\engine.json")); if (r != null && r.ContainsKey("pid") && r.ContainsKey("born")) { pid = Convert.ToString(r["pid"]); born = Convert.ToInt64(r["born"]).ToString(); }
      return new[] { port.ToString(), Long(j.TryGetValue("models_ini", out l) && l is string && (string)l != "" ? full((string)l) : Path.Combine(data, "models.ini")), pid, born }; } catch (Exception) { return null; } }
  /// Properly: tray and watchdog go, the app is asked to save and leave, the window is closed; only what is still there after that is ended.
  public static void Close(string dir) {
    var l = Running(dir); if (l.Count == 0) return; Tell("Closing KryoSuite", 0);
    foreach (var p in l.Where(p => (Is(p, "pythonw") || Is(p, "python")) && Setting(p, dir))) End(p);      // the setup in KryoSuite's own window goes before its window: it stands in for the app at the app's port, so the wait below took 12 s for nothing, and it may ask "keep going?" when its window goes. What it has fetched stays
    foreach (var p in l.Where(p => Is(p, "powershell") || Is(p, "wscript"))) End(p);
    int port = 8200; try { var m = System.Text.RegularExpressions.Regex.Match(Read(Path.Combine(dir, "kryosuite.json")), "\"app\"\\s*:\\s*(\\d{2,5})\\b"); if (m.Success) port = int.Parse(m.Groups[1].Value); } catch (Exception) { }
    int id = Listener(port); var app = l.FirstOrDefault(p => p.Id == id);      // only our own program is asked, never another one that happens to use this port
    if (app != null) try { var r = (HttpWebRequest)WebRequest.Create("http://127.0.0.1:" + port + "/api/quit"); r.Method = "POST"; r.Proxy = null; r.Timeout = 4000; r.ContentType = "application/json"; r.ContentLength = 2; using (var s = r.GetRequestStream()) s.Write(new[] { (byte)'{', (byte)'}' }, 0, 2); using (r.GetResponse()) { } } catch (Exception) { }
    if (l.Any(p => Is(p, "KryoSuite"))) try { var own = Path.Combine(dir, @"app\home\window\KryoSuite.exe"); if (FileVersionInfo.GetVersionInfo(own).FileMajorPart >= 2) using (var q = Process.Start(new ProcessStartInfo(own, "--end") { UseShellExecute = false, WorkingDirectory = dir })) q.WaitForExit(10000); } catch (Exception) { }      // window and icon in one program since 0.2.21: it takes both away itself, so no dead icon stays beside the clock
    foreach (var p in l.Where(p => new[] { "msedge", "brave", "chrome", "vivaldi", "chromium", "KryoSuite" }.Any(n => Is(p, n)))) try { p.CloseMainWindow(); } catch (Exception) { }
    if (app != null) try { app.WaitForExit(12000); } catch (Exception) { }
    for (int i = 0; i < 4; i++) { l = Running(dir); if (l.Count == 0) return; if (i == 0) Thread.Sleep(500); else foreach (var p in l) End(p); Thread.Sleep(200); } }
  static bool Setting(Process p, string dir) { try { foreach (var o in Ask(@"root\cimv2", "SELECT CommandLine FROM Win32_Process WHERE ProcessId = " + p.Id) ?? new List<Dictionary<string, object>>()) return (o["CommandLine"] as string ?? "").IndexOf(dir.TrimEnd('\\') + @"\setup\start.py", StringComparison.OrdinalIgnoreCase) >= 0; } catch (Exception) { } return false; }
  static bool Is(Process p, string n) { try { return string.Equals(p.ProcessName, n, StringComparison.OrdinalIgnoreCase); } catch (Exception) { return false; } }
  static void End(Process p) { try { p.Kill(); p.WaitForExit(5000); } catch (Exception) { } }
  static int Listener(int port) { try { foreach (var o in Ask(@"root\StandardCimv2", "SELECT OwningProcess FROM MSFT_NetTCPConnection WHERE State = 2 AND LocalPort = " + port) ?? new List<Dictionary<string, object>>()) return Convert.ToInt32(o["OwningProcess"]); } catch (Exception) { } return 0; }
  static void NotRunning(string dir) { if (Running(dir).Count > 0) throw new Plain(3, "KryoSuite is still open. It has to be closed first."); }

  static void Try(Action a) { for (int i = 0; ; i++) try { a(); return; } catch (Exception e) { if (!(e is IOException || e is UnauthorizedAccessException) || i >= 40 || Full(e) || Scanner(e)) throw; Thread.Sleep(100); } }
  static bool Full(Exception e) { int c = Marshal.GetHRForException(e) & 0xFFFF; return c == 112 || c == 39; }
  /// Size and times, taken before the checksum. If they differ right before deleting, the file was exchanged meanwhile and stays.
  static string Stamp(string f) { var i = new FileInfo(f); return i.Exists ? i.Length + "|" + i.LastWriteTimeUtc.Ticks + "|" + i.CreationTimeUtc.Ticks : ""; }
  /// Deletes a file only if it is still the one that was checked; looked at again before every try. false = it was exchanged and is still there.
  static bool Drop(string f, string was) {
#if HOOKS
    var h = Environment.GetEnvironmentVariable("KRYO_SWAP"); if (h != null && f.EndsWith(h, StringComparison.OrdinalIgnoreCase)) File.WriteAllText(f, "EXCHANGED BY THE PERSON");
#endif
    bool gone = true; Try(() => { if (!File.Exists(f)) return; if (Stamp(f) != was) { gone = false; return; } File.SetAttributes(f, FileAttributes.Normal); File.Delete(f); }); return gone; }
  public static void Drop(string f) { if (File.Exists(f)) Try(() => { try { File.SetAttributes(f, FileAttributes.Normal); File.Delete(f); } catch (FileNotFoundException) { } catch (DirectoryNotFoundException) { } }); }      // gone by itself meanwhile (a lock of the window's page part): that is what was wanted

  // ---- install, update and repair are the same: every file that is missing or different is put right
  public static string Install(string dir) { return Alone(() => Install_(dir)); }
  /// Two setups at the same time would take each other's half-copied files away.
  static string Alone(Func<string> work) {
    using (var m = new Mutex(false, @"Local\KryoSuite-Setup-Work")) { bool mine; try { mine = m.WaitOne(3000); } catch (AbandonedMutexException) { mine = true; } if (!mine) throw new Plain(3, "Another KryoSuite setup is still at work. Please wait until it is done."); Aside = null; try { return work(); } finally { m.ReleaseMutex(); } } }
  static string Install_(string dir) {
    string fresh = Path.Combine(dir, New); bool there = Directory.Exists(dir), had = Directory.Exists(fresh); bool made = false, placing = false, whole = false; var names = new List<Row>(); if (had && Linked(fresh)) throw new Plain(7, "The folder " + New + " in there is a link to another place. Please choose another folder.");
    try {
      using (var f = File.OpenRead(Me)) using (var zip = Open(f)) {
        var core = zip.GetEntry("core.zip"); if (core == null) throw Damaged();
        using (var mem = new MemoryStream()) {
          using (var s = core.Open()) s.CopyTo(mem);
          using (var inner = new ZipArchive(mem, ZipArchiveMode.Read)) {
            List<Row> rows; using (var t = new StreamReader(inner.GetEntry("setup/files.txt").Open(), Encoding.UTF8)) rows = Rows(t);
            if (rows.Count == 0 || rows.Any(r => !Safe(r.Path))) throw Damaged();
            if (rows.Max(r => r.Path.Length) + dir.Length > 225) throw new Plain(7, "That folder's name is too long for Windows. Please choose a shorter one.");
            if (there && rows.Any(r => Through(dir, r.Path) || Through(fresh, r.Path))) throw new Plain(7, "A program folder in there is a link to another place. Please remove the link or choose another folder. Nothing was changed.");
            if (there) NotRunning(dir); if (Installed(dir) != null && Than(dir) > 0) throw new Plain(6, "The KryoSuite in that folder is newer (" + Has(dir) + ") than this setup file (" + Version + "). Nothing was changed.");
            try { Directory.CreateDirectory(fresh); made = true; Remember(dir); File.WriteAllText(Path.Combine(fresh, NewTest), ""); } catch (UnauthorizedAccessException) { throw new Plain(7, "Windows doesn't allow writing there. Please choose another folder."); }
            Tell("Checking what is there", 0); var old = Installed(dir); var todo = new List<Row>(); var lost = 0; long all = rows.Sum(r => r.Size) + 1, done = 0;
            foreach (var r in rows) { done += r.Size; if (!there || !Same(Path.Combine(dir, r.Path), r)) { if (Entry(zip, inner, r) != null || Same(Path.Combine(fresh, r.Path), r)) todo.Add(r); else lost++; } if (there) Tell("Checking what is there", done * 0.3 / all); }
            var waiting = new HashSet<string>(had ? todo.Where(r => Same(Path.Combine(fresh, r.Path), r)).Select(r => r.Path) : new string[0]); long need = todo.Where(r => !waiting.Contains(r.Path)).Sum(r => r.Size) + (300L << 20); ulong free, a, b; if (!GetDiskFreeSpaceEx(dir, out free, out a, out b)) free = ulong.MaxValue;
#if HOOKS
            var h = Environment.GetEnvironmentVariable("KRYO_FREE_MB"); if (h != null) free = ulong.Parse(h) << 20;
#endif
            if (free < (ulong)need) throw new Plain(2, string.Format("There isn't enough room on this drive. KryoSuite needs {0} MB, and {1} MB are free.", need >> 20, free >> 20));
            done = 0; all = todo.Sum(r => r.Size) + 1; names = rows.Concat(List(Path.Combine(fresh, NewNames)) ?? new List<Row>()).ToList(); var by = rows.ToDictionary(r => r.Path, StringComparer.OrdinalIgnoreCase);
            if (had) Unfinish(dir, names, (f1, p) => waiting.Contains(p), (f1, p) => { var e = by.ContainsKey(p) ? Entry(zip, inner, by[p]) : null; if (e == null) return false; using (var s = e.Open()) return Begins(f1, s); });
            using (var o = File.Create(Path.Combine(fresh, NewNames))) { var b2 = Encoding.UTF8.GetBytes("# version " + Version + "\n" + Mark + "\n" + string.Concat(names.Select(r => r.Hash + " " + r.Size + " " + r.Path + "\n").Distinct())); o.Write(b2, 0, b2.Length); o.Flush(true); }      // first the names: a copy that is cut off can be told from other files
#if HOOKS
            int n = 0, cut = 0;
#endif
            foreach (var r in todo) {
              string to = Path.Combine(fresh, r.Path); Directory.CreateDirectory(Path.GetDirectoryName(to)); if (waiting.Contains(r.Path)) { done += r.Size; continue; }      // from a try that was cut off
              try { using (var h2 = SHA256.Create()) { using (var s = Entry(zip, inner, r).Open()) using (var o = File.Create(to)) { var buf = new byte[1 << 20]; int k; while ((k = s.Read(buf, 0, buf.Length)) > 0) { o.Write(buf, 0, k); h2.TransformBlock(buf, 0, k, null, 0); done += k; Tell("Copying the files", 0.3 + 0.6 * done / all); } o.Flush(true); } h2.TransformFinalBlock(new byte[0], 0, 0); if (Hex(h2.Hash) != r.Hash) throw Damaged(); } } catch (Exception) { try { Drop(to); } catch (Exception) { } throw; }      // our own half copy
#if HOOKS
              h = Environment.GetEnvironmentVariable("KRYO_FULL_AFTER"); if (h != null && ++n >= int.Parse(h)) throw new IOException("full", unchecked((int)0x80070070)); Cut("KRYO_CUT_COPY", ref cut);
#endif
            }
            string mine = Path.Combine(dir, @"setup\" + Mine); bool self = string.Equals(Path.GetFullPath(Me), mine, StringComparison.OrdinalIgnoreCase); if (!self) Small(f, mem, Path.Combine(fresh, NewSelf)); var small = Hash(self ? mine : Path.Combine(fresh, NewSelf));
            using (var s = inner.GetEntry("setup/files.txt").Open()) using (var o = File.Create(Path.Combine(fresh, "files.txt"))) { s.CopyTo(o); var line = Encoding.UTF8.GetBytes("# setup " + small + "\n"); o.Write(line, 0, line.Length); o.Flush(true); } if (List(Path.Combine(fresh, "files.txt")) == null) throw Damaged(); var sums = Sums(dir);
            Tell("Putting them in place", 0.92);
            Free(dir, todo.Concat(old ?? new List<Row>()).Select(r => r.Path).Concat(self ? new[] { @"setup\files.txt" } : new[] { @"setup\files.txt", @"setup\" + Mine }).Distinct(StringComparer.OrdinalIgnoreCase), "Nothing was changed.");
            placing = true; if (!self) { Directory.CreateDirectory(Path.GetDirectoryName(mine)); Clear(dir, @"setup\" + Mine, sums); Try(() => File.Move(Path.Combine(fresh, NewSelf), mine)); }      // first: from here on this copy can finish the job
            foreach (var r in todo) { var t = Path.Combine(dir, r.Path); Directory.CreateDirectory(Path.GetDirectoryName(t)); Clear(dir, r.Path, sums); var from = Path.Combine(fresh, r.Path); Try(() => File.Move(from, t));
#if HOOKS
              Cut("KRYO_CUT_PLACE", ref cut);
#endif
            }
            if (old != null) { var now = new HashSet<string>(rows.Select(r => r.Path), StringComparer.OrdinalIgnoreCase); foreach (var r in old.Where(r => !now.Contains(r.Path))) Clear(dir, r.Path, sums); }
            if (there) { Caches(dir, rows.Concat(old ?? new List<Row>())); foreach (var o in Ours) Sweep(Path.Combine(dir, o)); }
            string list = Path.Combine(dir, @"setup\files.txt"); if (List(list) != null) Drop(list); else Clear(dir, @"setup\files.txt", sums); Try(() => File.Move(Path.Combine(fresh, "files.txt"), list)); whole = true;
            Tell("Making the Start menu entry", 0.97); Entries(dir, rows.Sum(r => r.Size));
            if (Begun_(dir) != null) Drop(Path.Combine(dir, Going)); if (IsLeft(Path.Combine(dir, Left))) Drop(Path.Combine(dir, Left)); return Said(lost > 0 ? "The program is in order. The small guide is damaged; double-click the setup file you got to bring it back. Until then the setup works with its plain buttons." : null);
          } } } }
    catch (InvalidDataException) { throw Damaged(); }
    catch (Exception e) { if (Full(e)) throw new Plain(2, "The drive is full. Please make some room and try again. " + (placing ? "Then start this file again; it goes on where it stopped." : there ? "What was there is as it was." : "Nothing was installed.")); if (e is UnauthorizedAccessException) throw new Plain(5, "Windows doesn't allow changing a file in that folder: " + e.Message); throw; }
    finally { bool tidy = whole || !placing && !had; if (tidy) Forget(); if (made && tidy) try { Unfinish(dir, names); } catch (Exception) { } if (!there) try { Sweep(dir); } catch (Exception) { } }
  }
  static void Remember(string dir) { if (Register) try { using (var k = Registry.CurrentUser.CreateSubKey(Begun)) k.SetValue("Begun", dir); } catch (Exception) { } }
  static void Forget() { if (Register) try { Registry.CurrentUser.DeleteSubKeyTree(Begun, false); } catch (Exception) { } }
#if HOOKS
  static void Cut(string name, ref int n) { var h = Environment.GetEnvironmentVariable(name); if (h != null && ++n >= int.Parse(h)) Process.GetCurrentProcess().Kill(); }      // like a power cut
#endif
  /// Python's own __pycache__ files, only those that belong to a program file of ours.
  static void Caches(string dir, IEnumerable<Row> rows) { foreach (var r in rows.Where(r => r.Path.EndsWith(".py", StringComparison.OrdinalIgnoreCase))) { var c = Path.Combine(dir, Path.GetDirectoryName(r.Path), "__pycache__"); if (Directory.Exists(c) && !Through(dir, c.Substring(dir.Length + 1))) foreach (var p in Directory.GetFiles(c, Path.GetFileNameWithoutExtension(r.Path) + ".*.pyc")) Drop(p); } }
  static ZipArchiveEntry Entry(ZipArchive zip, ZipArchive inner, Row r) { var n = r.Path.Replace('\\', '/'); return inner.GetEntry(n) ?? zip.GetEntry(n); }
  /// The copy that stays in the setup folder: this program with everything except the big guide, enough for repair and removing.
  static void Small(Stream me, MemoryStream core, string to) {
    using (var z = new MemoryStream()) { using (var a = new ZipArchive(z, ZipArchiveMode.Create, true)) { var c = a.CreateEntry("core.zip", CompressionLevel.NoCompression); c.LastWriteTime = new DateTimeOffset(2026, 12, 24, 0, 0, 0, TimeSpan.Zero); using (var s = c.Open()) core.WriteTo(s); }
      using (var o = File.Create(to)) { Bare(me, o); o.Write(Encoding.ASCII.GetBytes("KRYOPAY1"), 0, 8); o.Write(BitConverter.GetBytes(z.Length), 0, 8); z.WriteTo(o); o.Flush(true); } } }

  /// Only the program, without the files behind it.
  public static void Bare(Stream me, Stream o) { long e = End(me); me.Position = 0; var b = new byte[1 << 16]; while (e > 0) { int k = me.Read(b, 0, (int)Math.Min(b.Length, e)); if (k <= 0) throw Damaged(); o.Write(b, 0, k); e -= k; } }
  public static bool IsBare() { try { using (var f = new FileStream(Me, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete)) return End(f) >= f.Length; } catch (Exception) { return false; } }

  static void Link(string file, string dir, string args, string text) {
    var l = (IShellLinkW)new ShellLink(); l.SetPath(Path.Combine(dir, @"runtime\python\pythonw.exe")); l.SetArguments("\"" + Path.Combine(dir, @"setup\start.py") + "\"" + args); l.SetWorkingDirectory(dir); l.SetDescription(text); l.SetIconLocation(Path.Combine(dir, @"app\home\web\kryosuite.ico"), 0); ((IPersistFile)l).Save(file, true); }
  static void Entries(string dir, long size) {
    Directory.CreateDirectory(Menu); Link(Spot(Menu, "KryoSuite", dir), dir, "", "Opens KryoSuite"); Link(Spot(Menu, "KryoSuite setup", dir), dir, " --setup", "Models, extras and look"); Link(Spot(Menu, "KryoSuite readme", dir), dir, " --readme", "First steps, what's new, known issues"); if (Icon) { Directory.CreateDirectory(Desk); Link(Spot(Desk, "KryoSuite", dir), dir, "", "Opens KryoSuite"); }
    if (!Register) return; string me = "\"" + Path.Combine(dir, @"setup\" + Mine) + "\"";
    using (var k = Registry.CurrentUser.CreateSubKey(Key)) { k.SetValue("DisplayName", Name); k.SetValue("DisplayVersion", Version + " beta"); k.SetValue("Publisher", Built.Maker); k.SetValue("DisplayIcon", Path.Combine(dir, @"app\home\web\kryosuite.ico")); k.SetValue("InstallLocation", dir); k.SetValue("UninstallString", me + " /uninstall"); k.SetValue("ModifyPath", me); k.SetValue("EstimatedSize", (int)(size >> 10), RegistryValueKind.DWord); k.SetValue("NoRepair", 1, RegistryValueKind.DWord); } }
  // ---- P40: an update that KryoSuite asked for. The version before is kept until the new one has answered, and comes back by itself if it doesn't
  const string Old = ".kryosuite-before", OldList = "kept.txt", Whole = "all-kept.txt"; const int Patience = 240;
  static readonly string[] Prefs = { "kryosuite.json", @"data\data\settings.json" };
  static string Upd(string dir, string n) { return Path.Combine(dir, @"data\update", n); }
  static List<Row> Coming() { using (var f = File.OpenRead(Me)) using (var zip = Open(f)) using (var m = new MemoryStream()) { var c = zip.GetEntry("core.zip"); if (c == null) throw Damaged(); using (var s = c.Open()) s.CopyTo(m); using (var inner = new ZipArchive(m, ZipArchiveMode.Read)) using (var t = new StreamReader(inner.GetEntry("setup/files.txt").Open(), Encoding.UTF8)) return Rows(t); } }
  /// Our kept version: whole, and with a list that is ours. Else null.
  static List<Row> Kept(string dir) { var b = Path.Combine(dir, Old); if (!Directory.Exists(b) || Linked(b) || !File.Exists(Path.Combine(b, Whole))) return null; return List(Path.Combine(b, OldList)); }
  /// Only the files we put there ourselves go; anything else in that folder is set aside.
  static void Forget_(string dir) { var b = Path.Combine(dir, Old); if (!Directory.Exists(b) || Linked(b)) return; var by = (List(Path.Combine(b, OldList)) ?? new List<Row>()).ToLookup(r => r.Path, r => r.Hash, StringComparer.OrdinalIgnoreCase);
    foreach (var f in new[] { b }.Concat(Folders(b)).SelectMany(d => Directory.GetFiles(d)).ToList()) { var p = f.Substring(b.Length + 1); if (p == Whole || p == OldList || p == "files.txt" || Prefs.Contains(p, StringComparer.OrdinalIgnoreCase) || by[p].Any()) Drop(f); else Keep(dir, f, p); } Sweep(b); }
  /// Copies what will change or go. Nothing of the running version is touched yet, so a power cut here changes nothing.
  static void KeepOld(string dir, List<Row> old, List<Row> coming) {
    Forget_(dir); var now = coming.ToLookup(r => r.Path, r => r.Hash, StringComparer.OrdinalIgnoreCase); var go = old.Where(r => !now[r.Path].Contains(r.Hash) && Same(Path.Combine(dir, r.Path), r)).ToList(); var b = Path.Combine(dir, Old);
    foreach (var p in new[] { @"setup\" + Mine }) { var f = Path.Combine(dir, p); if (File.Exists(f)) go.Add(new Row { Hash = Hash(f), Size = new FileInfo(f).Length, Path = p }); }
    ulong free, x, y; if (GetDiskFreeSpaceEx(dir, out free, out x, out y) && free < (ulong)(go.Sum(r => r.Size) + (300L << 20))) throw new Plain(2, "There isn't enough room on this drive to keep the version before. Nothing was changed.");
    Directory.CreateDirectory(b); try { File.SetAttributes(b, FileAttributes.Directory | FileAttributes.NotContentIndexed); } catch (Exception) { }
    File.WriteAllText(Path.Combine(b, OldList), "# version " + Has(dir) + "\n" + Mark + "\n" + string.Concat(go.Select(r => r.Hash + " " + r.Size + " " + r.Path + "\n")), new UTF8Encoding(false)); File.Copy(Path.Combine(dir, @"setup\files.txt"), Path.Combine(b, "files.txt"), true);
    long all = go.Sum(r => r.Size) + 1, done = 0; foreach (var r in go) { var t = Path.Combine(b, r.Path); Directory.CreateDirectory(Path.GetDirectoryName(t)); File.Copy(Path.Combine(dir, r.Path), t, true); if (!Same(t, r)) throw new Plain(5, "The version before couldn't be kept. Nothing was changed."); done += r.Size; Tell("Keeping the version before", 0.1 * done / all); }
    foreach (var p in Prefs) { var f = Path.Combine(dir, p); if (!File.Exists(f)) continue; var t = Path.Combine(b, p); Directory.CreateDirectory(Path.GetDirectoryName(t)); File.Copy(f, t, true); }
    File.WriteAllText(Path.Combine(b, Whole), Has(dir)); }
  /// KryoSuite calls it "number"; the setups of 0.2.24 and 0.2.25 asked for "version" and so took back every update.
  static string Word = "";      // a random word given to every start; the KryoSuite that says it back is the one we started, also when Windows doesn't tell whose port it is
  /// What the setup waits for and how Windows answered: data\update\setup-log.txt. Steps, numbers and seconds only.
  static void Log(string dir, string say) { try { Directory.CreateDirectory(Path.Combine(dir, @"data\update")); var f = Upd(dir, "setup-log.txt"); if (File.Exists(f) && new FileInfo(f).Length > 200000) File.Delete(f); File.AppendAllText(f, DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss ", System.Globalization.CultureInfo.InvariantCulture) + say + "\r\n", new UTF8Encoding(false)); } catch (Exception) { } }
  static bool Other;      // it answered, but not as this version
  static bool IsNumber(Dictionary<string, object> j, string number) { foreach (var n in new[] { "number", "version" }) { object v; if (j != null && j.TryGetValue(n, out v) && (v as string ?? "").Split(' ')[0] == number.Split(' ')[0]) return true; } return false; }
  /// Does the KryoSuite in this folder answer at its own port, and with the right number? Only its own process counts, never another program there.
  static bool Answers(string dir, string number, int patience) {
    int port = 8200; try { var m = System.Text.RegularExpressions.Regex.Match(Read(Path.Combine(dir, "kryosuite.json")), "\"app\"\\s*:\\s*(\\d{2,5})\\b"); if (m.Success) port = int.Parse(m.Groups[1].Value); } catch (Exception) { }
    var t0 = DateTime.UtcNow; var end = t0.AddSeconds(patience); string last = ""; Action<string> note = w => { if (w != last) Log(dir, "after " + (int)(DateTime.UtcNow - t0).TotalSeconds + " s: " + w); last = w; };
    note("waiting for " + number + " at port " + port);
    while (DateTime.UtcNow < end) { Thread.Sleep(1500); string got = null; try {
      var r = (HttpWebRequest)WebRequest.Create("http://127.0.0.1:" + port + "/api/about"); r.Proxy = null; r.Timeout = 5000;
      using (var a = r.GetResponse()) using (var t = new StreamReader(a.GetResponseStream(), Encoding.UTF8)) got = t.ReadToEnd(); } catch (Exception) { note("nothing answers at the port yet"); continue; }
      try { var j = new System.Web.Script.Serialization.JavaScriptSerializer().Deserialize<Dictionary<string, object>>(got); object v; bool right = IsNumber(j, number), word = Word != "" && j != null && j.TryGetValue("began", out v) && v as string == Word;
        if (right && word) { note("it answers with the right number and with our own word"); return true; }
        // without the word (an older KryoSuite, or another program there) Windows has to say whose port it is
        var w0 = DateTime.UtcNow; bool ours = false; string how; try { int id = Listener(port); ours = id > 0 && Running(dir).Any(p => p.Id == id); how = id <= 0 ? "Windows names no program for the port" : ours ? "Windows says it is ours" : "Windows says it is another program"; } catch (Plain) { how = "Windows didn't say which programs are open"; }
        int took = (int)(DateTime.UtcNow - w0).TotalSeconds; note((right ? "the right number answers" : "something else answers") + ", without our word; " + how + (took > 2 ? " (it took " + took + " s)" : ""));
        if (word || ours) { if (right) return true; Other = true; } } catch (Exception) { note("the answer couldn't be read"); } }
    note("waited " + patience + " s, given up");
    return false; }
  /// Everything as it was before the update: the kept files, the list, the settings. Chats and creations stay as they are now.
  static void Back_(string dir) {
    var kept = Kept(dir); if (kept == null) throw new Plain(5, "There is no version to go back to."); var b = Path.Combine(dir, Old); var was = List(Path.Combine(b, "files.txt")); if (was == null) throw new Plain(5, "The kept version is damaged. Nothing was changed.");
    foreach (var r in kept) if (!Same(Path.Combine(b, r.Path), r)) throw new Plain(5, "The kept version is damaged. Nothing was changed.");      // looked at before anything is touched
    NotRunning(dir); Tell("Putting the version before back", 0.3); var sums = Sums(dir); var old = new HashSet<string>(was.Select(r => r.Path), StringComparer.OrdinalIgnoreCase); var now = (List(Path.Combine(dir, @"setup\files.txt")) ?? new List<Row>()).Concat(List(Path.Combine(dir, New, NewNames)) ?? new List<Row>()).ToList();
    foreach (var r in kept) { var t = Path.Combine(dir, r.Path); if (Same(t, r)) continue; Directory.CreateDirectory(Path.GetDirectoryName(t)); Clear(dir, r.Path, sums); Try(() => File.Copy(Path.Combine(b, r.Path), t, false)); }
    foreach (var r in now.Where(r => !old.Contains(r.Path)).GroupBy(r => r.Path.ToLowerInvariant()).Select(g => g.First())) if (File.Exists(Path.Combine(dir, r.Path))) Clear(dir, r.Path, sums);
    Caches(dir, was.Concat(now)); foreach (var o in Ours) Sweep(Path.Combine(dir, o)); var list = Path.Combine(dir, @"setup\files.txt"); Drop(list); Try(() => File.Copy(Path.Combine(b, "files.txt"), list)); Unfinish(dir, now);
    foreach (var p in Prefs) { var f = Path.Combine(b, p); if (File.Exists(f)) Try(() => File.Copy(f, Path.Combine(dir, p), true)); } Forget(); Entries(dir, was.Sum(r => r.Size)); }
  static void Note_(string dir, string why) { try { Directory.CreateDirectory(Path.Combine(dir, @"data\update")); File.WriteAllText(Upd(dir, "went-back.json"), "{\"version\": \"" + Built.Version + "\", \"why\": \"" + why + "\"}"); } catch (Exception) { } }
  /// null = the new version runs. A sentence = the one before is back.
  public static bool Stay = false;      // the person closed KryoSuite and the update came along: it is tried without a window, and afterwards it is closed again
  /// Every click on the button of 0.2.27 and 0.2.28 starts a setup of its own. They closed each other's KryoSuite, and the update was taken back. So: one for each folder, from the first look to the last; who comes meanwhile ends without a word.
  public static bool Only(string dir, Action work) {
    string n; using (var h = SHA256.Create()) n = BitConverter.ToString(h.ComputeHash(Encoding.UTF8.GetBytes(dir.TrimEnd('\\').ToLowerInvariant()))).Replace("-", "").Substring(0, 16);
    using (var m = new Mutex(false, @"Local\KryoSuite-Update-" + n)) { bool mine; try { mine = m.WaitOne(0); } catch (AbandonedMutexException) { mine = true; } if (!mine) return false; try { work(); } finally { m.ReleaseMutex(); } return true; } }
  /// This very version is there already: an earlier click has put it in. It is not closed again, only opened when it isn't.
  static bool Already(string dir) { if (Than(dir) != 0 || Directory.Exists(Path.Combine(dir, New))) return false; if (!Stay && Running(dir).Count == 0) Start(dir); return true; }
  public static string Update(string dir) {
    if (Installed(dir) != null && Already(dir)) return null;
    var old = Installed(dir); if (old == null) throw new Plain(5, "KryoSuite isn't in that folder."); if (Than(dir) > 0) throw new Plain(6, "The KryoSuite in that folder is newer (" + Has(dir) + ") than this setup file (" + Version + "). Nothing was changed.");
    bool begun = false; string why = null; Close(dir);
    try { Alone(() => { KeepOld(dir, old, Coming()); return null; }); begun = true; Install(dir); Tell(Stay ? "Trying the new version" : "Opening KryoSuite", 0.98); Start(dir); if (!Answers(dir, Built.Version, Wait)) why = Other ? "answered as another version" : "didn't answer"; }
    catch (Exception e) { if (!begun) { try { Start(dir); } catch (Exception) { } throw; } why = e is Plain ? "couldn't be put in" : Scanner(e) ? "a virus scanner stopped it" : "an error"; }
    if (why == null) { if (Stay) Close(dir); return null; }
    Close(dir); Alone(() => { Back_(dir); return null; }); Note_(dir, why); if (!Stay) Start(dir); return "The new version didn't start here, so the version before is back. Nothing is lost."; }
  /// By hand: back to the version before.
  public static string Back(string dir) { if (Kept(dir) == null) throw new Plain(5, "There is no version to go back to."); Close(dir); Alone(() => { Back_(dir); return null; }); Note_(dir, "by hand"); Start(dir); return null; }
#if HOOKS
  static int Wait { get { var w = Environment.GetEnvironmentVariable("KRYO_PATIENCE"); return w == null ? Patience : int.Parse(w); } }
#else
  const int Wait = Patience;
#endif
  /// What KryoSuite loaded for an update: only our own names.
  static void NoUpdate(string dir) { var d = Path.Combine(dir, @"data\update"); if (!Directory.Exists(d) || Linked(d) || Linked(Path.Combine(dir, "data"))) return; foreach (var f in Directory.GetFiles(d)) if (Regex_(Path.GetFileName(f), @"^(KryoSuite-Setup-\d+\.\d+\.\d+-x64\.exe(\.part)?|state\.json(\.new)?|went-back\.json)$")) Drop(f); Sweep(d); }

  // ---- remove: only files that this setup put there, and what the person ticked
  /// What the person made with KryoSuite; what belongs to chats and settings. Everything else in data\ is nobody's here: it stays and is named.
  public static readonly string[] Made = { "output", "workspace", "magic-projects", "skills" };
  static readonly string[] Talk = { "data", "config", "run", "backups", "logs", "uploads", "audits", "browser-output", "browser-profile", "window-profile", "window", "claude-config", "self-improve", "models.ini", "models.ini.new", "first-run-report.json", "first-run-report.txt", "start-problem.txt", "setup-page.txt", "how-to-change-anything.html", "how-to-change-anything.md", "reports", "opencode", "search", "makers", "features", "update", "problems.json", "engine-cards.json", "readme-seen.json", "model_facts.json" };      // every name KryoSuite writes straight into "data": what is missing here would stay after "Delete my chats and settings" (forget_all_test.py)
  /// Nothing begins while another program (a virus scanner, for example) holds one of our files. Only Windows' own "in use" (32, 33) is called that; a missing permission is named as one.
  static void Free(string dir, IEnumerable<string> paths, string end) {
    foreach (var p in paths) { var f = Path.Combine(dir, p); if (File.Exists(f)) try { Try(() => { using (new FileStream(f, FileMode.Open, FileAccess.Read, FileShare.None)) { } }); } catch (Exception e) { if (!(e is IOException || e is UnauthorizedAccessException)) throw; int c = Marshal.GetHRForException(e) & 0xFFFF; if (c == 225 || c == 226) continue; if (c != 32 && c != 33) throw new Plain(5, (e is UnauthorizedAccessException ? "Windows doesn't let this setup open " + f + ". The permissions of that file may have been changed; please allow reading it, then try again. " : "Windows can't read " + f + ": " + e.Message + " ") + end); throw new Plain(3, "Another program is using KryoSuite's files right now. Please wait a moment or close it, then try again. " + end); } } }
  public static string Remove(string dir, bool chats, bool output, bool models) { return Alone(() => Remove_(dir, chats, output, models)); }
  /// The page part of KryoSuite's window ends a few seconds after the window itself and holds its lock until then. Waited for before anything is removed, so that nothing stops in the middle.
  static void Closing(string dir) {
    var p = Path.Combine(dir, @"data\window-profile"); if (!Directory.Exists(p) || Linked(p)) return; var w = System.Diagnostics.Stopwatch.StartNew();
    while (true) {
      bool held = false; try { foreach (var f in Directory.GetFiles(p, "lockfile", SearchOption.AllDirectories)) try { using (new FileStream(f, FileMode.Open, FileAccess.Read, FileShare.None)) { } } catch (FileNotFoundException) { } catch (IOException) { held = true; } catch (UnauthorizedAccessException) { held = true; } } catch (DirectoryNotFoundException) { held = true; } catch (UnauthorizedAccessException) { held = true; }
      if (!held || !Directory.Exists(p)) return; if (w.ElapsedMilliseconds > 30000) throw new Plain(5, "KryoSuite's window is still closing. Please try again in a moment. Nothing was removed."); Tell("Waiting for KryoSuite's window to close", 0); Thread.Sleep(250); } }
  static string Remove_(string dir, bool chats, bool output, bool models) {
    var rows = Installed(dir); string[] was;
    if (rows == null && (was = Begun_(dir)) != null) { NotRunning(dir); MadeIn = was.Skip(1).Where(x => x.StartsWith("made ")).Select(x => x.Substring(5)).FirstOrDefault(); Func<string, List<string>> kept = k => was.Skip(1).Where(x => x.StartsWith(k)).Select(x => x.Substring(k.Length)).ToList(); return End(dir, List(Path.Combine(dir, @"setup\files.txt")) ?? new List<Row>(), was[0].Contains("c"), was[0].Contains("o"), was[0].Contains("m"), kept("where "), kept("away "), new List<string>()); }
    if (rows == null && Shell_(dir)) { Sweep(Path.Combine(dir, "setup")); Sweep(dir, false); return Said(null); }
    if (rows == null) throw new Plain(5, "KryoSuite isn't in that folder.");
    if (Through(dir, "setup")) throw new Plain(7, "The folder setup in there is a link to another place, so this may be another KryoSuite. Please remove the link first. Nothing was removed.");
    NotRunning(dir); if (chats) Closing(dir); Free(dir, rows.Select(r => r.Path).Concat(new[] { @"setup\" + Mine, @"setup\files.txt", "kryosuite.json" }), "Nothing was removed.");      // kryosuite.json, too: it says where chats and models lie, and a held one must not count as empty
    int i = 0; var sums = Sums(dir); var notes = new List<string>(); string data = Path.Combine(dir, "data"); bool link = Directory.Exists(data) && Linked(data); var where = chats || output ? Elsewhere(dir) : new List<string>(); var away = Away(dir); MadeIn = Creations(dir);      // read now: with the settings gone, nothing knows these places any more
    if (models) Tell("Checking which models and engine files came from KryoSuite", 0); var stamps = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase); var fetched = models ? Fetched(dir, rows, true, stamps) : new List<string>();      // worked out before anything is gone
    var last = Last_(rows);      // what KryoSuite is known by goes at the very end: if anything stops the removal, it can be tried again
    foreach (var r in rows.Except(last)) { Clear(dir, r.Path, sums); if (++i % 50 == 0) Tell("Removing the program", 0.8 * i / rows.Count); }
    Caches(dir, rows); Clear(dir, @"setup\" + Mine, sums); Drop(Path.Combine(dir, "kryosuite.json.new"));
    if (models) { Tell("Removing models and engine", 0.85); foreach (var p in fetched.OrderBy(p => p.EndsWith(EngineList) || p.EndsWith(AddedList))) if (Real(dir, p)) Drop(Path.Combine(dir, p), stamps[p]); foreach (var d in Models(dir)) if (!(link && d.StartsWith(data + "\\"))) Sweep(d);
    }
    if (link && (chats || output)) notes.Add("Your chats and files were NOT deleted: the data folder is a link to another place, " + Target(data) + ". Delete them there yourself if you want to.");
    if (output && !link) { Tell("Removing pictures, songs and pages", 0.9); foreach (var x in Made) Tree(Path.Combine(data, x)); }
    if (chats) { Tell("Removing chats and settings", 0.95); if (!link) foreach (var x in Talk) Tree(Path.Combine(data, x)); foreach (var f in Directory.GetFiles(dir, "kryosuite.json*")) if (System.Text.RegularExpressions.Regex.IsMatch(Path.GetFileName(f), @"^kryosuite\.json(\.new|\.damaged-\d{8}-\d{6}(-\d+)?)?$")) Drop(f); }      // exactly the names setup\conf.py writes
    if (Busy(dir)) Drop(Path.Combine(dir, BusyFile)); NoUpdate(dir); Forget_(dir);      // P40
    if ((chats || models) && !link && !Added(dir).Any(n => Directory.Exists(Path.Combine(dir, n))) && !Places_(dir).Any(p => !p.StartsWith("@") && (Directory.Exists(p) || !Directory.Exists(Path.GetPathRoot(p))))) Drop(Path.Combine(data, "features.json"));      // the list goes when nothing on it is left; until then the next KryoSuite needs it
    Begin_(dir, chats, output, models, where, away); return End(dir, rows, chats, output, models, where, away, notes); }
  static List<Row> Last_(List<Row> rows) { return rows.Where(r => Known.Concat(new[] { @"setup\offers.json" }).Contains(r.Path, StringComparer.OrdinalIgnoreCase)).ToList(); }
  /// The last steps. Each may already have been done by a removal that was cut off.
  static string End(string dir, List<Row> rows, bool chats, bool output, bool models, List<string> where, List<string> away, List<string> notes) {
    string data = Path.Combine(dir, "data"); bool link = Directory.Exists(data) && Linked(data); var sums = Sums(dir);
#if HOOKS
    int cut = 0; Cut("KRYO_CUT_END", ref cut);
#endif
    foreach (var r in Last_(rows)) Clear(dir, r.Path, sums);
#if HOOKS
    Cut("KRYO_CUT_END", ref cut);
#endif
    Drop(Path.Combine(dir, @"setup\files.txt")); Unfinish(dir, rows);
#if HOOKS
    Cut("KRYO_CUT_END", ref cut);
#endif
    if (where.Count > 0) notes.Add("NOT deleted, because it lies outside KryoSuite's folder: " + string.Join(", ", where) + ".");
    if (!link) Sweep(data, false);
    foreach (var o in Ours) Sweep(Path.Combine(dir, o)); Sweep(dir, false); var linked = rows.Select(r => r.Path.Split('\\')).SelectMany(x => Enumerable.Range(1, x.Length - 1).Select(k => string.Join("\\", x.Take(k)))).Distinct(StringComparer.OrdinalIgnoreCase).Where(x => Directory.Exists(Path.Combine(dir, x)) && Linked(Path.Combine(dir, x))).ToList();
    if (linked.Count > 0) notes.Add("Not touched, because it is a link to another place: " + string.Join(", ", linked) + ".");
    foreach (var n in new[] { Menu, Desk }.Where(Directory.Exists).SelectMany(d => Directory.GetFiles(d, "KryoSuite*.lnk")).ToList()) if (Ours_(n, dir)) Drop(n);
    if (Register) try { using (var k = Registry.CurrentUser.OpenSubKey(Key)) if (k != null && string.Equals(k.GetValue("InstallLocation") as string, dir, StringComparison.OrdinalIgnoreCase)) { k.Close(); Registry.CurrentUser.DeleteSubKeyTree(Key); } } catch (Exception) { } Forget();
#if HOOKS
    Cut("KRYO_CUT_END", ref cut);
#endif
    var stays = Stays(dir, models, (chats || output || models) && !(link && (chats || output)) && where.Count == 0, link, chats, output); if (MadeIn != null && Directory.Exists(MadeIn)) stays = (stays + "\n\nWhat you made is still in " + MadeIn + ". KryoSuite never deletes that folder.").Trim(); Note(dir);
#if HOOKS
    Cut("KRYO_CUT_END", ref cut);
#endif
    if (Begun_(dir) != null) Drop(Path.Combine(dir, Going));
#if HOOKS
    Cut("KRYO_CUT_END", ref cut);
#endif
    Sweep(Path.Combine(dir, "setup")); Sweep(dir, false); if (stays != "") notes.Insert(0, stays);
    foreach (var d in away) { if (!Directory.Exists(Path.GetPathRoot(d))) { notes.Add("KryoSuite also saved " + (Feat(d) ? "added features" : "models") + " in " + d + ". That drive isn't connected now."); continue; } var s = Count(d); if (s != 0) notes.Add("Your " + (Feat(d) ? "added features" : "models") + " in " + d + " are still there" + Big(s) + ". If you don't need them, delete that folder."); }
    return Said(notes.Count == 0 ? null : string.Join("\n\n", notes)); }
  static string Big(long s) { return s > 0 ? " (" + Gb(s) + ")" : ""; }
  /// The bytes in a folder, counted; links are not followed. -1 = something in it can't be read, so no number is named.
  public static long Count(string d) { try { return !Directory.Exists(d) || Linked(d) ? 0 : new[] { d }.Concat(Folders(d)).Sum(x => Directory.GetFiles(x).Sum(f => new FileInfo(f).Length)); } catch (Exception) { return -1; } }
  /// The folders "KryoSuite models" on other places, made by the setup when the person chose another drive. A model folder the person had before is not one of them and isn't mentioned.
  public static bool Feat(string d) { return Path.GetFileName(d).Equals("KryoSuite features", StringComparison.OrdinalIgnoreCase); }
  public static List<string> Away(string dir) {
    var o = new List<string>(); var j = Json(Path.Combine(dir, "kryosuite.json")) ?? new Dictionary<string, object>(); object v; var all = new List<string>();
    if (j.TryGetValue("model_dirs", out v) && v is System.Collections.ArrayList) all.AddRange(((System.Collections.ArrayList)v).OfType<string>());
    if (j.TryGetValue("setup", out v) && v is Dictionary<string, object> && ((Dictionary<string, object>)v).TryGetValue("drive", out v) && v is string && (string)v != "") all.Add(Path.Combine((string)v, "KryoSuite models"));
    all.AddRange(Places_(dir).Where(p => !p.StartsWith("@")));
    foreach (var s in all) try { var x = Path.GetFullPath(Path.Combine(dir, s)).Split('\\'); int i = Array.FindIndex(x, n => n.Equals("KryoSuite models", StringComparison.OrdinalIgnoreCase) || n.Equals("KryoSuite features", StringComparison.OrdinalIgnoreCase)); if (i < 1) continue; var d = string.Join("\\", x.Take(i + 1)); if (!(d + "\\").StartsWith(dir + "\\", StringComparison.OrdinalIgnoreCase) && (Directory.Exists(d) || !Directory.Exists(Path.GetPathRoot(d)) && all.Count > 0)) o.Add(d); } catch (Exception) { }
    return o.Distinct(StringComparer.OrdinalIgnoreCase).ToList(); }
  /// The last page: what is still in the folder and why. "" = nothing.
  static string Stays(string dir, bool models, bool ticked, bool link, bool chats, bool output) {
    if (!Directory.Exists(dir)) return ticked ? "What you ticked is gone." : ""; var data = Path.Combine(dir, "data"); var kept = new List<string>(); var other = new List<string>(); var root = new HashSet<string>(Models(dir), StringComparer.OrdinalIgnoreCase); bool talk = false, made = false, mods = false;
    Action<string> files = f => { if (!Directory.Exists(f) || Linked(f)) { other.Add(f.Substring(dir.Length + 1)); return; } try { var l = new[] { f }.Concat(Folders(f)).SelectMany(x => Directory.GetFiles(x).Concat(Directory.GetDirectories(x).Where(Linked))).ToList(); l.RemoveAll(x => x.Equals(Path.Combine(dir, Going), StringComparison.OrdinalIgnoreCase)); if (l.Count == 0) l.Add(f); other.AddRange(l.Select(x => x.Substring(dir.Length + 1))); } catch (Exception) { other.Add(f.Substring(dir.Length + 1)); } };
    foreach (var f in Directory.EnumerateFileSystemEntries(dir).Concat(!link && Directory.Exists(data) ? Directory.EnumerateFileSystemEntries(data) : new string[0]).ToList()) {
      var n = f.Substring(dir.Length + 1).ToLowerInvariant(); if (n == "data" || n == @"data\features.json" || n == "setup" && Bare_(dir) || n == Left && IsLeft(f)) continue;
      if (Ours.Contains(n) && Directory.Exists(f) && Linked(f)) continue;      // named in a sentence of its own
      if (n == "set-aside" && Aside != null) continue;                         // so is this one
      if (Regex_(n, @"^kryosuite\.json(\.new|\.damaged-\d{8}-\d{6}(-\d+)?)?$") || n.StartsWith("data\\") && Talk.Contains(n.Substring(5))) talk = true;
      else if (n.StartsWith("data\\") && Made.Contains(n.Substring(5))) made = true;
      else if (root.Contains(f) && !models) mods = true;
      else files(f); }
    if (talk) { kept.Add("chats"); kept.Add("settings"); } if (made) kept.Add("creations"); if (mods) { kept.Add("models"); kept.Add("the engine"); if (Directory.Exists(Path.Combine(dir, "features"))) kept.Add("added features"); }
    // "gone" is only said about what was looked for a moment ago and isn't there
    var still = link ? new List<string>() : (chats ? Talk : new string[0]).Concat(output ? Made : new string[0]).Select(x => Path.Combine(data, x)).Where(x => File.Exists(x) || Directory.Exists(x)).ToList();
    var say = still.Count > 0 ? "NOT everything you ticked could be deleted. Still there:\n" + string.Join("\n", still.Take(6)) + (still.Count > 6 ? "\nand " + (still.Count - 6) + " more" : "") + "\n\n" : ticked ? "What you ticked is gone. " : ""; var size = Big(Count(dir));
    if (kept.Count > 0) say += "Your " + (kept.Count == 1 ? kept[0] : string.Join(", ", kept.Take(kept.Count - 1)) + " and " + kept[kept.Count - 1]) + " are still in " + dir + size + ". If you install KryoSuite again, it finds them." + (other.Count == 0 && Aside == null ? " If you don't need them, delete that folder." : "");
    if (made) { var at = new[] { @"output\My Creations", "output" }.Select(x => Path.Combine(data, x)).FirstOrDefault(Directory.Exists); if (at != null) say += "\n\nWhat you made is in " + at; }
    if (other.Count > 0) say += (kept.Count > 0 ? "\n\nAlso there: " : "Still in " + dir + size + ": ") + "files KryoSuite didn't make or can't identify. Look through them before you delete the folder:\n" + string.Join("\n", other.Take(6).Select(x => Path.Combine(dir, x))) + (other.Count > 6 ? "\nand " + (other.Count - 6) + " more" : "");
    return say.Trim(); }
  static bool Regex_(string s, string rx) { return System.Text.RegularExpressions.Regex.IsMatch(s, rx); }
  /// Folders for chats, logs or output that the settings file puts outside KryoSuite's folder.
  /// The folder people find their creations in (creations.py), outside KryoSuite's own. Never deleted, by no tick; only said at the end.
  static string MadeIn;
  public static string Creations(string dir) {
    try { var m = System.Text.RegularExpressions.Regex.Match(Read(Path.Combine(dir, "kryosuite.json")), "\"creations\"\\s*:\\s*(\"(?:[^\"\\\\]|\\\\.)*\")"); if (!m.Success) return null; var p = Path.GetFullPath(Plain_(m.Groups[1].Value)); return (p + "\\").StartsWith(dir + "\\", StringComparison.OrdinalIgnoreCase) || !Directory.Exists(p) ? null : p; } catch (Exception) { return null; } }
  static List<string> Elsewhere(string dir) {
    var o = new List<string>(); try { var s = Read(Path.Combine(dir, "kryosuite.json")); foreach (var k in new[] { "data", "logs", "output" }) { var m = System.Text.RegularExpressions.Regex.Match(s, "\"" + k + "\"\\s*:\\s*(\"(?:[^\"\\\\]|\\\\.)*\")"); if (!m.Success) continue; var p = Path.GetFullPath(Path.Combine(dir, Environment.ExpandEnvironmentVariables(Plain_(m.Groups[1].Value)))); if (!(p + "\\").StartsWith(dir + "\\", StringComparison.OrdinalIgnoreCase) && Directory.Exists(p)) o.Add(p); } } catch (Exception) { } return o; }
  [DllImport("kernel32", CharSet = CharSet.Unicode, SetLastError = true)] static extern Microsoft.Win32.SafeHandles.SafeFileHandle CreateFile(string f, uint a, uint s, IntPtr p, uint h, uint fl, IntPtr t);
  [DllImport("kernel32", CharSet = CharSet.Unicode, SetLastError = true)] static extern uint GetFinalPathNameByHandle(Microsoft.Win32.SafeHandles.SafeFileHandle h, StringBuilder b, uint n, uint fl);
  /// Where a linked folder really is.
  static string Target(string d) { try { using (var h = CreateFile(d, 0, 7, IntPtr.Zero, 3, 0x02000000, IntPtr.Zero)) { var b = new StringBuilder(1024); if (h.IsInvalid || GetFinalPathNameByHandle(h, b, 1024, 0) == 0) return d; var s = b.ToString(); return s.StartsWith(@"\\?\") && !s.StartsWith(@"\\?\UNC") ? s.Substring(4) : s; } } catch (Exception) { return d; } }
  /// Does this entry open the KryoSuite in this folder? The one of another install stays.
  static bool Ours_(string lnk, string dir) { return Says(lnk).Any(s => s.IndexOf(dir + @"\setup\start.py", StringComparison.OrdinalIgnoreCase) >= 0 || s.IndexOf(dir + @"\runtime\python\pythonw.exe", StringComparison.OrdinalIgnoreCase) >= 0); }
  static string[] Says(string lnk) { try { var b = File.ReadAllBytes(lnk); return new[] { Encoding.Unicode.GetString(b), Encoding.Unicode.GetString(b, 1, b.Length - 1) }; } catch (Exception) { return new string[0]; } }
  /// The place for an entry. One of that name that belongs to something else stays as it is and ours is called "KryoSuite 2"; one that led to a KryoSuite that is gone is used again.
  static string Spot(string folder, string name, string dir) {
    for (int i = 1; ; i++) { var f = Path.Combine(folder, name + (i == 1 ? "" : " " + i) + ".lnk"); if (!File.Exists(f) || Ours_(f, dir)) return f;
      foreach (var s in Says(f)) { var m = System.Text.RegularExpressions.Regex.Match(s, @"([A-Za-z]:\\[^\0:*?""<>|]*)\\setup\\start\.py"); if (m.Success && Directory.Exists(Path.GetPathRoot(m.Groups[1].Value)) && !Directory.Exists(m.Groups[1].Value)) return f; } } }
  /// The places inside KryoSuite's own folder where models and engines lie. Only what Fetched() finds in them is ever deleted.
  static readonly string[] Engines = { "llama", "llama.new", "llama.old", "llama.done" };
  static string[] Models(string dir) { return Engines.Concat(new[] { "llama.zip", "features", "models", "models (put away)", @"data\models", @"data\models (put away)" }).Select(x => Path.Combine(dir, x)).ToArray(); }
  const string EngineList = "kryosuite-engine-files.json";      // written by setup\get.py: { place in the folder: [size, CRC-32] } of what came out of the publisher's zips
  /// A text file; when another program holds it for a moment, we wait up to four seconds instead of taking it for empty.
  static string Read(string f) { if (!File.Exists(f)) throw new FileNotFoundException(f); string s = null; Try(() => { using (var t = new StreamReader(new FileStream(f, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete), Encoding.UTF8)) s = t.ReadToEnd(); }); return s; }
  static Dictionary<string, object> Json(string f) { try { return new System.Web.Script.Serialization.JavaScriptSerializer { MaxJsonLength = 1 << 26 }.Deserialize<Dictionary<string, object>>(Read(f)); } catch (Exception) { return null; } }
  /// get.py puts this file there only while it changes the engine. Without it, with exactly this text, llama.new, llama.old and llama.done are somebody's own copies and nothing in them is ever deleted.
  const string BusyFile = "llama.changing", BusyText = "KryoSuite is changing the engine. This file goes away by itself.";
  /// A folder that is younger than the marker (by more than a minute) wasn't made by that engine change: it is the person's copy. Same rule as in get.py.
  static bool Then(string dir, string n) { try { var d = Path.Combine(dir, n); return Directory.Exists(d) && Directory.GetCreationTimeUtc(d) <= File.GetLastWriteTimeUtc(Path.Combine(dir, BusyFile)).AddSeconds(60); } catch (IOException) { return false; } catch (UnauthorizedAccessException) { return false; } }
  static bool Busy(string dir) { try { var f = Path.Combine(dir, BusyFile); if (!Real(dir, BusyFile) || new FileInfo(f).Length > 200) return false; var s = File.ReadAllText(f, Encoding.UTF8); return s == BusyText || s == BusyText + "\n" || s == BusyText + "\r\n"; } catch (IOException) { return false; } catch (UnauthorizedAccessException) { return false; } }
  /// A file that is really inside: no way out of the folder in its name, no link on the way to it.
  /// Only ordinary names: Windows itself drops dots and spaces at the end of a name, so ".. " and "..." would lead out of the folder, too.
  static bool Plainly(string p) { return p != "" && p.Split('\\').All(x => x != "" && !x.EndsWith(".") && !x.EndsWith(" ") && x.IndexOfAny(Path.GetInvalidFileNameChars()) < 0); }
  static bool Real(string dir, string p) {
    if (!Plainly(p)) return false;
    var at = dir; foreach (var x in p.Split('\\')) { at = Path.Combine(at, x); if (!File.Exists(at) && !Directory.Exists(at) || Linked(at)) return false; } return File.Exists(at); }
  static readonly uint[] Table = Enumerable.Range(0, 256).Select(n => { uint c = (uint)n; for (int k = 0; k < 8; k++) c = (c & 1) != 0 ? 0xEDB88320 ^ (c >> 1) : c >> 1; return c; }).ToArray();
  static long Crc(string f) { uint c = 0xFFFFFFFF; using (var s = new FileStream(f, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete, 1 << 20)) { var b = new byte[1 << 20]; int k; while ((k = s.Read(b, 0, b.Length)) > 0) for (int i = 0; i < k; i++) c = Table[(c ^ b[i]) & 255] ^ (c >> 8); } return c ^ 0xFFFFFFFF; }
  /// The files in the model and engine folders that KryoSuite itself fetched and nobody changed since. Whatever can't be proved is not in here, so it is the person's and stays.
  /// Models: only at the very place where the setup puts an offered model, and only with the publisher's checksum. Engine: only what is on the list from the publisher's zips, same size and content, and our copies of Microsoft's files.
  /// sure = false looks at names and sizes only: quick, for the number in the window, never for deleting.
  public static List<string> Fetched(string dir, List<Row> rows, bool sure, Dictionary<string, string> stamps = null) {      // stamps: each file's size and times from before its checksum
    var o = new List<string>(); Action<string, Func<string, bool>> take = (p, same) => { try { if (!Real(dir, p)) return; var f = Path.Combine(dir, p); var was = Stamp(f); if (!same(f)) return; o.Add(p); if (stamps != null) stamps[p] = was; } catch (IOException) { } catch (UnauthorizedAccessException) { } };
    var known = rows.FirstOrDefault(r => r.Path.ToLowerInvariant() == @"setup\offers.json"); var file = Path.Combine(dir, @"setup\offers.json");
    if (known != null && Same(file, known)) try { foreach (Dictionary<string, object> a in (System.Collections.IEnumerable)Json(file)["offers"]) {
      var at = (string)a["kind"] == "engine" ? "llama.zip" : @"models\" + System.Text.RegularExpressions.Regex.Replace((string)a["name"], "[^A-Za-z0-9.]+", "-").Trim('-');
      foreach (Dictionary<string, object> x in (System.Collections.IEnumerable)a["files"]) { long size = Convert.ToInt64(x["bytes"]); var sum = (string)x["sha256"]; var p = at + "\\" + (string)x["file"];
        take(p, f => new FileInfo(f).Length == size && (!sure || Hash(f) == sum)); take(p + ".kryosuite-part", f => new FileInfo(f).Length <= size); } } } catch (Exception e) { if (!(e is KeyNotFoundException || e is InvalidCastException || e is FormatException || e is NullReferenceException)) throw; }
    var busy = Busy(dir); foreach (var n in Engines) { if (n != "llama" && !(busy && Then(dir, n))) continue; var was = Stamp(Path.Combine(dir, n, EngineList)); var l = Json(Path.Combine(dir, n, EngineList)); if (l == null || !Real(dir, n + "\\" + EngineList)) continue;
      foreach (var x in l) { long size, crc; try { var v = ((System.Collections.IEnumerable)x.Value).Cast<object>().ToArray(); size = Convert.ToInt64(v[0]); crc = Convert.ToInt64(v[1]); } catch (Exception) { continue; }
        if (x.Key.ToLowerInvariant() != EngineList) take(n + "\\" + x.Key.Replace('/', '\\'), f => new FileInfo(f).Length == size && (!sure || Crc(f) == crc)); }      // also in .new: a file that was cut off can't be told from a person's, so it stays
      { var ms = new HashSet<string>(rows.Where(r => r.Path.StartsWith(@"runtime\python\", StringComparison.OrdinalIgnoreCase)).Select(r => Path.GetFileName(r.Path) + "|" + r.Hash), StringComparer.OrdinalIgnoreCase); var top = Path.Combine(dir, n);
        foreach (var f in new[] { top }.Concat(Folders(top)).SelectMany(d => Directory.GetFiles(d, "*140*.dll")).ToList()) take(f.Substring(dir.Length + 1), g => ms.Contains(Path.GetFileName(g) + "|" + Hash(g))); }
      o.Add(n + "\\" + EngineList); if (stamps != null) stamps[n + "\\" + EngineList] = was; }
    foreach (var n in Added(dir)) {      // what "Add features" brought: only a folder that data\features.json names, only the files on the note in it, only with the size and time they had then
      var l = Json(Path.Combine(dir, n, AddedList)); object v; if (l == null || !Real(dir, n + "\\" + AddedList) || !l.TryGetValue("about", out v) || (v as string) != "KryoSuite put these files here" || !l.TryGetValue("files", out v) || !(v is Dictionary<string, object>)) continue;
      var files = (Dictionary<string, object>)v; var py = new HashSet<string>(StringComparer.OrdinalIgnoreCase); var top = Path.Combine(dir, n);
      foreach (var x in files) { long size; double time; try { var a = ((System.Collections.IEnumerable)x.Value).Cast<object>().ToArray(); size = Convert.ToInt64(a[0]); time = Convert.ToDouble(a[1]); } catch (Exception) { continue; }
        var p = x.Key.Replace('/', '\\'); if (p.EndsWith(".py", StringComparison.OrdinalIgnoreCase)) py.Add(p); if (!p.Equals(AddedList, StringComparison.OrdinalIgnoreCase)) take(n + "\\" + p, f => new FileInfo(f).Length == size && Math.Abs((File.GetLastWriteTimeUtc(f) - new DateTime(1970, 1, 1)).TotalSeconds - time) < 2.1); }
      foreach (var c in Folders(top).Where(d => Path.GetFileName(d) == "__pycache__").ToList()) foreach (var f in Directory.GetFiles(c, "*.pyc")) { var up = Path.GetDirectoryName(c); if (py.Contains((up.Length > top.Length ? up.Substring(top.Length + 1) + "\\" : "") + Path.GetFileName(f).Split('.')[0] + ".py")) take(f.Substring(dir.Length + 1), g => true); }      // Python makes these beside our files
      take(n + "\\" + AddedList, f => true); }
    return o.Distinct(StringComparer.OrdinalIgnoreCase).ToList(); }
  const string AddedList = "kryosuite-part.json";      // written by setup\more.py into every folder it makes
  /// Where "Add features" put things, as data\features.json has it: "@\features\name" = inside this folder, else a whole path.
  static List<string> Places_(string dir) { object v; var j = Json(Path.Combine(dir, @"data\features.json")); return j != null && j.TryGetValue("where", out v) && v is Dictionary<string, object> ? ((Dictionary<string, object>)v).Values.OfType<string>().Where(p => p.Trim() != "" && p.IndexOfAny(Path.GetInvalidPathChars()) < 0).ToList() : new List<string>(); }
  static List<string> Added(string dir) { return Places_(dir).Where(p => Regex_(p, @"^@\\(features|models)\\[^\\/:]+$")).Select(p => p.Substring(2)).Where(Plainly).Distinct(StringComparer.OrdinalIgnoreCase).ToList(); }
  public static long FetchedSize(string dir) { try { var l = Installed(dir); return l == null ? 0 : Fetched(dir, l, false).Where(p => !p.EndsWith(EngineList)).Sum(p => new FileInfo(Path.Combine(dir, p)).Length); } catch (Exception) { return 0; } }
  const string NewTest = "kryosuite-check.tmp", NewSelf = "kryosuite-setup.tmp", NewNames = "kryosuite-names.txt";
  /// Empties the folder of a half-done install. Only what a KryoSuite setup copied there, by checksum, goes; anything else is set aside, whatever its name.
  /// before = the copying begins: whole copies stay where they are, and a copy that was cut off is known by being the beginning of our own file.
  static void Unfinish(string dir, IEnumerable<Row> more, Func<string, string, bool> whole = null, Func<string, string, bool> cut = null) {
    var fresh = Path.Combine(dir, New); if (!Directory.Exists(fresh) || Linked(fresh)) return; bool before = whole != null;
    var ours = more.Concat(List(Path.Combine(fresh, NewNames)) ?? new List<Row>()).Concat(List(Path.Combine(fresh, "files.txt")) ?? new List<Row>()).ToLookup(r => r.Path, r => r.Hash, StringComparer.OrdinalIgnoreCase);
    foreach (var f in new[] { fresh }.Concat(Folders(fresh)).SelectMany(d => Directory.GetFiles(d)).ToList()) { var p = f.Substring(fresh.Length + 1); if (before && whole(f, p)) continue;
      if (p == NewTest || p == NewSelf || (p == NewNames || p == "files.txt") && (List(f) != null || new FileInfo(f).Length == 0)) { if (!before) Drop(f); continue; }
      bool mine = false; if (ours[p].Any()) { var h = ""; var was = Stamp(f); Try(() => h = Hash(f)); mine = (ours[p].Contains(h) || cut != null && cut(f, p)) && Drop(f, was); } if (!mine) Keep(dir, f, p); }
    if (!before) Sweep(fresh); }
  /// Is this file the beginning of that one?
  static bool Begins(string f, Stream s) { using (var a = new FileStream(f, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete)) { var x = new byte[1 << 16]; var y = new byte[1 << 16]; int k; while ((k = a.Read(x, 0, x.Length)) > 0) { int n = 0, m; while (n < k && (m = s.Read(y, n, k - n)) > 0) n += m; if (n < k) return false; for (int i = 0; i < k; i++) if (x[i] != y[i]) return false; } return true; } }
  static bool Linked(string d) { return (File.GetAttributes(d) & FileAttributes.ReparsePoint) != 0; }
  static IEnumerable<string> Folders(string d) { foreach (var x in Directory.GetDirectories(d)) if (!Linked(x)) { yield return x; foreach (var y in Folders(x)) yield return y; } }
  static void Tree(string d) { if (File.Exists(d)) { Drop(d); return; } if (!Directory.Exists(d)) return; if (Linked(d)) { Directory.Delete(d); return; } foreach (var f in Directory.GetFiles(d)) Drop(f); foreach (var x in Directory.GetDirectories(d)) Tree(x); Try(() => Directory.Delete(d)); }
  /// Takes away empty folders only.
  static void Sweep(string d, bool deep = true) { if (!Directory.Exists(d) || Linked(d)) return; if (deep) foreach (var x in Directory.GetDirectories(d)) Sweep(x); if (!Directory.EnumerateFileSystemEntries(d).Any()) try { Directory.Delete(d); } catch (IOException) { } }

  /// "It takes 736 MB. Drive D: has 120.4 GB free." and, when it won't fit, that too - before the click.
  static long takes = -1;
  public static string Room(string dir) {
    try { if (takes < 0) using (var f = new FileStream(Me, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete)) using (var zip = Open(f)) using (var m = new MemoryStream()) { using (var s = zip.GetEntry("core.zip").Open()) s.CopyTo(m); using (var inner = new ZipArchive(m, ZipArchiveMode.Read)) using (var x = new StreamReader(inner.GetEntry("setup/files.txt").Open(), Encoding.UTF8)) takes = Rows(x).Sum(r => r.Size); }
      string root = Path.GetPathRoot(Path.GetFullPath(dir)); ulong free, a, b; if (!GetDiskFreeSpaceEx(root, out free, out a, out b)) return "It takes " + Gb(takes) + ".";
      return "It takes " + Gb(takes) + ". Drive " + root.TrimEnd('\\') + " has " + Gb((long)free) + " free" + (free < (ulong)(takes + (300L << 20)) ? ": that isn't enough. Please choose another drive." : ".") + " Models need more room later; you choose them yourself."; }
    catch (Exception) { return ""; } }
  public static string Gb(long b) { return b >= 1000L << 20 ? (b / 1073741824.0).ToString("0.0") + " GB" : ((b + (1 << 20) - 1) >> 20) + " MB"; }
  public static void Start(string dir, string more = "") { Word = Guid.NewGuid().ToString("N"); var i = new ProcessStartInfo(Path.Combine(dir, @"runtime\python\pythonw.exe"), "\"" + Path.Combine(dir, @"setup\start.py") + "\"" + more) { WorkingDirectory = dir, UseShellExecute = false }; i.EnvironmentVariables["KRYO_STARTED_BY"] = Word; if (Stay) i.EnvironmentVariables["KRYO_NO_WINDOW"] = "1"; Process.Start(i); }
}

class Page : Form {
  Label head = new Label(), text = new Label(), state = new Label(); TextBox where = new TextBox(); Button pick = new Button(), main = new Button(), second = new Button(), close = new Button(); ProgressBar bar = new ProgressBar(); CheckBox chats = new CheckBox(), output = new CheckBox(), models = new CheckBox(), desk = new CheckBox(); string dir, mode, was = "new"; bool busy;
#if HOOKS
  static bool Yes = false;      // the test presses the buttons by itself; nobody is there to answer
#else
  const bool Yes = false;
#endif
  public Page(string at0, string first) {      // names of their own: a parameter called "dir" once hid the field, and the folder chosen with Change was lost
    SuspendLayout(); dir = at0; Text = "KryoSuite Setup " + Work.Version; Icon = Icon.ExtractAssociatedIcon(Work.Me); Font = new Font("Segoe UI", 10F); AutoScaleDimensions = new SizeF(96F, 96F); AutoScaleMode = AutoScaleMode.Dpi; ClientSize = new Size(560, 400); FormBorderStyle = FormBorderStyle.FixedDialog; MaximizeBox = false; StartPosition = FormStartPosition.CenterScreen; BackColor = Color.FromArgb(13, 17, 23); ForeColor = Color.FromArgb(230, 237, 246);
    head.UseMnemonic = text.UseMnemonic = state.UseMnemonic = false; Put(head, 28, 22, 504, 40); head.Font = new Font("Segoe UI Semibold", 17F); Put(text, 28, 70, 504, 104); text.ForeColor = Color.FromArgb(170, 182, 200); Put(where, 28, 178, 370, 28); where.BackColor = Color.FromArgb(27, 36, 51); where.ForeColor = ForeColor; where.BorderStyle = BorderStyle.FixedSingle; where.AccessibleName = "Folder"; Put(pick, 410, 174, 122, 34); pick.Text = "Change…";
    Put(desk, 28, 218, 504, 26); desk.Text = "Also put an icon on the Desktop"; Put(chats, 28, 178, 504, 26); Put(output, 28, 206, 504, 26); Put(models, 28, 234, 504, 26); Put(bar, 28, 268, 504, 12); bar.Maximum = 1000; Put(state, 28, 286, 504, 50); Put(close, 28, 346, 110, 36); Put(second, 250, 346, 130, 36); Put(main, 392, 346, 140, 36); main.BackColor = Color.FromArgb(124, 196, 255); main.ForeColor = Color.FromArgb(6, 18, 31); main.Font = new Font("Segoe UI Semibold", 10F);
    pick.Click += (s, e) => { string got = null; try { using (var d = new FolderBrowserDialog { Description = "Where should KryoSuite live?", SelectedPath = Directory.Exists(where.Text) ? where.Text : "" }) if (d.ShowDialog(this) == DialogResult.OK) got = d.SelectedPath; } catch (Exception) { state.Text = "Windows can't show its folder list. Please type the folder into the box."; }
      if (got != null) try { dir = Work.Place(got); Show_("new"); } catch (Plain x) { where.Text = got; state.Text = x.Message; } };
    close.Click += (s, e) => Close(); main.Click += (s, e) => Main_(); second.Click += (s, e) => { if (this.mode == "have" && Work.Inside) { Helper.Start(Work.Args); Close(); } else if (this.mode == "have") Show_("remove"); else if (this.mode == "remove") Show_("have"); }; FormClosing += (s, e) => { if (busy) e.Cancel = true; }; AcceptButton = main; Show_(first); ResumeLayout(false); PerformLayout(); }
  /// Windows Forms enlarges the labels twice on scaled displays; this puts them where they belong.
  protected override void OnLoad(EventArgs e) { base.OnLoad(e); float k = ClientSize.Width / 560F; Action<Control, int, int, int, int> at = (c, x, y, w, h) => c.SetBounds((int)(x * k), (int)(y * k), (int)(w * k), (int)(h * k)); at(head, 28, 22, 504, 44); at(text, 28, 70, 504, 106); at(state, 28, 286, 504, 54); }
  void Put(Control c, int x, int y, int w, int h) { c.SetBounds(x, y, w, h); var b = c as Button; if (b != null) { b.FlatStyle = FlatStyle.Flat; b.FlatAppearance.BorderColor = Color.FromArgb(60, 75, 100); b.BackColor = Color.FromArgb(27, 36, 51); } Controls.Add(c); }
  public void Show_(string m) {
    mode = m; where.Visible = pick.Visible = desk.Visible = m == "new"; chats.Visible = output.Visible = models.Visible = m == "remove"; main.Enabled = true; bar.Visible = false; state.Text = ""; second.Visible = m == "have" || m == "remove" && !Work.IsBare(); close.Visible = true; close.Text = "Close"; main.Visible = true;
    if (m == "new") { head.Text = "Install KryoSuite " + Work.Version + " beta"; text.Text = "Your own AI on your own PC. Your chats and files stay on this PC.\nA beta: it isn't finished. Free software (GNU GPL 3 or later).\n\nIt will be put into this folder. No admin rights are needed.\n" + Work.Room(dir); where.Text = dir; main.Text = "Install"; }
    if (m == "have") { int than = Work.Than(dir); bool other = than == 0 && Work.Has(dir) != Work.Version; head.Text = than < 0 || other ? "Update to KryoSuite " + Work.Version : than > 0 ? "A newer KryoSuite is here" : "KryoSuite " + Work.Version + " is here"; main.Text = than < 0 || other ? "Update" : "Repair"; main.Visible = than <= 0; second.Text = "Remove…";
      text.Text = dir + "\n\n" + (than != 0 || other ? "You have " + (Work.Has(dir) == "0" ? "an older one" : Work.Has(dir)) + ", this is " + Work.Version + "." + (than > 0 ? " There is nothing to do." : "") : "Repair puts back every program file that is missing or damaged.") + " Your chats, settings and models stay as they are."; }
    if (m == "remove") { head.Text = "Remove KryoSuite"; text.Text = "KryoSuite will be removed. Everything below stays in the folder unless you tick it. What you tick is deleted for good.\n" + dir; chats.Text = "Delete my chats and settings"; string mi = Work.Creations(dir); output.Text = mi == null ? "Delete the pictures, songs, pages, projects and skills I made" : "Delete the creations, projects and skills in KryoSuite\u0027s own folder"; if (mi != null) text.Text += "\nWhat you made stays in " + mi; long s = Work.FetchedSize(dir); models.Text = (Directory.Exists(Path.Combine(dir, "features")) ? "Delete models, engine and features KryoSuite downloaded (frees " : "Delete the models and the engine KryoSuite downloaded (frees ") + Work.Gb(s) + ")"; models.Visible = s > 0; output.Visible = Work.Made.Any(x => Directory.Exists(Path.Combine(dir, "data", x))); main.Text = "Remove"; second.Text = "Back";
      var far = Work.Away(dir).Where(Directory.Exists).ToList(); if (far.Count > 0) { var sum = far.Select(Work.Count).ToList(); state.Text = (far.All(Work.Feat) ? "The added features" : far.Any(Work.Feat) ? "The models and added features" : "The models") + " you saved on drive " + string.Join(" and ", far.Select(d => d.Substring(0, 2)).Distinct()) + (sum.All(x => x > 0) ? " (" + Work.Gb(sum.Sum()) + ")" : "") + " stay."; } }
    if (m == "done" && was != "new") { head.Text = "KryoSuite is in order"; text.Text = "It is in this folder:\n" + dir + "\n\nYour chats, settings and models are as they were."; main.Text = "Open KryoSuite"; }
    if (m == "done" && was == "new") { head.Text = "KryoSuite is installed"; text.Text = "It is in this folder:\n" + dir + "\n\nOnly its Start menu entry" + (Work.Icon ? " and Desktop icon are" : " is") + " kept by Windows itself. Next: choose a model. KryoSuite shows you how."; main.Text = "Open KryoSuite"; }
    if (m == "gone") { head.Text = "KryoSuite was removed"; text.Text = "Thanks for trying it."; main.Text = "Open the folder"; main.Visible = Directory.Exists(dir); } }
  void Main_() {
    if (mode == "done") { Work.Start(dir); Close(); return; }
    if (mode == "gone") { try { Process.Start("explorer.exe", "\"" + dir + "\""); } catch (Exception) { } Close(); return; }
    var go = mode; if (go == "new") try { dir = Work.Place(where.Text); where.Text = dir; if (Work.Installed(dir) != null) { Show_("have"); return; } } catch (Plain x) { state.Text = x.Message; return; }
    if (go == "remove" && (chats.Checked || output.Checked || models.Checked) && !Yes && MessageBox.Show(this, "Delete this for good?\n\n" + (chats.Checked ? "- all chats and settings, and the files you added to chats\n" : "") + (output.Checked ? "- all pictures, songs, pages, projects and skills in KryoSuite\u0027s own folder (the folders output, workspace, magic-projects and skills)\n" + (Work.Creations(dir) == null ? "" : "  NOT deleted: what is in " + Work.Creations(dir) + "\n") : "") + (models.Checked ? "- the models, the engine and the added features KryoSuite downloaded. What you put there yourself stays, and so does everything KryoSuite isn't sure about.\n" : "") + "\n" + dir, "KryoSuite", MessageBoxButtons.YesNo, MessageBoxIcon.Warning, MessageBoxDefaultButton.Button2) != DialogResult.Yes) return;
    int open; try { open = Directory.Exists(dir) ? Work.Running(dir).Count : 0; } catch (Plain x) { state.Text = x.Message; return; }
    if (open > 0) { if (MessageBox.Show(this, "KryoSuite is still open. Close it now?\n\nAn answer that is being written will stop.", "KryoSuite", MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes) return; }
    if (go == "new") text.Text = "KryoSuite is being put into this folder:\n" + dir; busy = true; bar.Visible = true; foreach (var b in new[] { main, second, close, pick }) b.Enabled = false; chats.Enabled = output.Enabled = models.Enabled = where.Enabled = desk.Enabled = false; bool c = chats.Checked, o = output.Checked, l = models.Checked; Work.Icon = desk.Checked;
    Work.Tell = (t, d) => { try { BeginInvoke((Action)(() => { state.Text = t; bar.Value = Math.Max(0, Math.Min(1000, (int)(d * 1000))); })); } catch (InvalidOperationException) { } };
    new Thread(() => { string say = null; bool ok = false; try { if (Directory.Exists(dir)) Work.Close(dir); say = go == "remove" ? Work.Remove(dir, c, o, l) : Work.Install(dir); ok = true; } catch (Exception e) { say = e is Plain ? e.Message : "Something went wrong: " + e.Message; }
      Invoke((Action)(() => { busy = false; foreach (var b in new[] { main, second, close, pick }) b.Enabled = true; chats.Enabled = output.Enabled = models.Enabled = where.Enabled = desk.Enabled = true; was = go; if (ok) Show_(go == "remove" ? "gone" : "done"); bar.Visible = false; if (ok && say != null) { text.Height = state.Bottom - text.Top; text.Text += "\n\n" + say; } else state.Text = say ?? ""; })); }) { IsBackground = true }.Start(); }
#if HOOKS
  /// Presses the main button by itself, off the screen, and closes when the work is done.
  public void Auto(bool all) { Yes = true; StartPosition = FormStartPosition.Manual; Location = new Point(-4000, -4000); ShowInTaskbar = false; var t = new System.Windows.Forms.Timer { Interval = 200 }; var first = true;
    t.Tick += (s, e) => { if (busy) return; t.Stop(); if (first) { first = false; if (all) models.Checked = true; main.PerformClick(); t.Start(); } else { Said = text.Text; if (Picture != null) using (var b = new Bitmap(Width, Height)) { DrawToBitmap(b, new Rectangle(0, 0, Width, Height)); b.Save(Picture); } Close(); } }; Shown += (s, e) => t.Start(); }
  public string Picture, Said = "";
  public string Now { get { return mode + "|" + state.Text + "|" + Said; } }
  public void Shot(string f) { StartPosition = FormStartPosition.Manual; Location = new Point(-4000, -4000); ShowInTaskbar = false; Show(); Application.DoEvents(); using (var b = new Bitmap(Width, Height)) { DrawToBitmap(b, new Rectangle(0, 0, Width, Height)); b.Save(f); } }
#endif
}

/// The small window during an update: one line and a bar, no buttons. It closes itself when the new KryoSuite is open; only when the old one had to come back it stays and says so.
class Going : Form {
  Label head = new Label(), state = new Label(); ProgressBar bar = new ProgressBar(); Button ok = new Button(); bool busy = true; public int Code = 0; public string Said = "";
  public Going(string dir, bool back) {
    SuspendLayout(); Text = "KryoSuite"; Icon = Icon.ExtractAssociatedIcon(Work.Me); Font = new Font("Segoe UI", 10F); AutoScaleDimensions = new SizeF(96F, 96F); AutoScaleMode = AutoScaleMode.Dpi; ClientSize = new Size(440, 150); FormBorderStyle = FormBorderStyle.FixedDialog; MaximizeBox = false; StartPosition = FormStartPosition.CenterScreen; BackColor = Color.FromArgb(13, 17, 23); ForeColor = Color.White;
    head.UseMnemonic = state.UseMnemonic = false; head.SetBounds(22, 18, 396, 28); head.Font = new Font("Segoe UI Semibold", 12F); head.Text = back ? "Going back to the version before" : "Updating KryoSuite to " + Work.Version; bar.SetBounds(22, 54, 396, 10); bar.Maximum = 1000; state.SetBounds(22, 72, 396, 40); state.ForeColor = Color.FromArgb(170, 182, 200); state.Text = "This takes a minute or two. KryoSuite opens again by itself.";
    ok.SetBounds(318, 112, 100, 30); ok.Text = "Close"; ok.Visible = false; ok.FlatStyle = FlatStyle.Flat; ok.Click += (s, e) => Close(); Controls.AddRange(new Control[] { head, bar, state, ok }); ResumeLayout(false); PerformLayout(); FormClosing += (s, e) => { if (busy && e.CloseReason == CloseReason.UserClosing) e.Cancel = true; };
    Work.Tell = (t, d) => { try { BeginInvoke((Action)(() => { state.Text = t + (t.EndsWith(".") ? "" : " \u2026"); bar.Value = Math.Max(0, Math.Min(1000, (int)(d * 1000))); })); } catch (InvalidOperationException) { } };
    Shown += (s, e) => new Thread(() => { try { Said = (back ? Work.Back(dir) : Work.Update(dir)) ?? ""; } catch (Exception x) { Code = x is Plain ? ((Plain)x).Code : 5; Said = x is Plain ? x.Message : "Something went wrong: " + x.Message; }
      try { Invoke((Action)(() => { busy = false; if (Said == "") { Close(); return; } head.Text = Code == 0 ? "The version before is back" : "KryoSuite wasn't updated"; state.Text = Said; bar.Visible = false; ok.Visible = true; AcceptButton = ok; ok.Focus(); })); } catch (InvalidOperationException) { } }) { IsBackground = false }.Start(); }
}

/// A program can't delete itself, so a small copy (only this program, without the files behind it, 70 KB) in the temp folder does the removing.
/// It stays there until Windows tidies up or a KryoSuite setup starts again: no trick with a hidden command window to make it vanish, virus scanners dislike those.
static class Helper {
  public static void Tidy() { try { foreach (var old in Directory.GetFiles(Path.GetTempPath(), "KryoSuite-Remove-*.exe")) try { if (System.Text.RegularExpressions.Regex.IsMatch(Path.GetFileName(old), @"^KryoSuite-Remove-\d+\.exe$") && FileVersionInfo.GetVersionInfo(old).FileDescription == "KryoSuite Setup") File.Delete(old); } catch (Exception) { } } catch (Exception) { } }
  public static void Start(string args) {
    string t = Path.Combine(Path.GetTempPath(), "KryoSuite-Remove-" + Process.GetCurrentProcess().Id + ".exe"); using (var f = new FileStream(Work.Me, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete)) using (var o = File.Create(t)) Work.Bare(f, o);
    Process.Start(new ProcessStartInfo(t, args) { UseShellExecute = false, WorkingDirectory = Path.GetTempPath() }); }
}

static class Program {
  [STAThread] static int Main(string[] a) {
    Func<string, bool> has = n => a.Any(x => string.Equals(x, n, StringComparison.OrdinalIgnoreCase)); Func<string, string> val = n => a.Where(x => x.StartsWith(n + "=", StringComparison.OrdinalIgnoreCase)).Select(x => x.Substring(n.Length + 1).Trim('"')).FirstOrDefault();
    if (val("/menu") != null) Work.Menu = val("/menu"); if (val("/desk") != null) Work.Desk = val("/desk"); if (val("/key") != null) { Work.Key = val("/key") + @"\Uninstall"; Work.Begun = val("/key") + @"\Begun"; } Work.Register = !has("/noregister"); Work.Icon = has("/desktop"); Work.Stay = has("/closed"); string me = Path.GetFullPath(Work.Me), own = Path.GetDirectoryName(Path.GetDirectoryName(me)); bool inside = Path.GetFileName(Path.GetDirectoryName(me)).ToLowerInvariant() == "setup" && own != null && Work.Installed(own) != null;
    string dir = val("/dir") ?? (inside ? own : Work.Before() ?? Work.Usual()); bool quiet = has("/quiet"); Helper.Tidy(); Application.EnableVisualStyles();
    try {
      dir = Work.Place(dir); bool have = Work.Installed(dir) != null;
      Work.Inside = inside && string.Equals(own, dir, StringComparison.OrdinalIgnoreCase); Work.Args = string.Join(" ", a.Where(x => !x.StartsWith("/dir", StringComparison.OrdinalIgnoreCase) && !string.Equals(x, "/uninstall", StringComparison.OrdinalIgnoreCase)).Select(x => "\"" + x + "\"")) + " /uninstall \"/dir=" + dir + "\"";
      if (Work.Inside && has("/uninstall")) { Helper.Start(Work.Args); return 0; }
      if (have && !quiet && (has("/update") || has("/back"))) { int code = 0; Work.Only(dir, () => { using (var g = new Going(dir, has("/back"))) { Application.Run(g); code = g.Code; } }); return code; }
      if (have && quiet && (has("/update") || has("/back"))) { string w = null; Work.Only(dir, () => { w = has("/back") ? Work.Back(dir) : Work.Update(dir); }); if (w != null) Console.WriteLine(w); return 0; }
      if (quiet) { if (has("/close") && Directory.Exists(dir)) Work.Close(dir); string say = has("/uninstall") ? Work.Remove(dir, has("/removechats"), has("/removeoutput"), has("/removemodels")) : Work.Install(dir); if (say != null) Console.WriteLine(say); return 0; }
#if HOOKS
      if (val("/shots") != null) { foreach (var m in new[] { "new", "have", "remove", "done", "gone" }) using (var p = new Page(dir, m)) p.Shot(Path.Combine(val("/shots"), "setup-" + m + ".png")); return 0; }
      if (val("/auto") != null) using (var p = new Page(dir, val("/auto"))) { p.Picture = val("/picture"); p.Auto(has("/all")); Application.Run(p); Console.WriteLine(p.Now); return 0; }
#endif
      Application.Run(new Page(dir, has("/uninstall") && have ? "remove" : have ? "have" : "new")); return 0; }
    catch (Exception e) { int c = e is Plain ? ((Plain)e).Code : 5; if (quiet) Console.WriteLine(e is Plain ? e.Message : "Something went wrong: " + e.Message); else MessageBox.Show(e is Plain ? e.Message : "Something went wrong: " + e.Message, "KryoSuite Setup", MessageBoxButtons.OK, MessageBoxIcon.Warning); return c; } }
}
