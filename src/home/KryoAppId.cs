// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// KryoAppId.cs - gives the KryoSuite window its own taskbar identity.
// Windows groups and pins taskbar buttons by AppUserModelID. The KryoSuite window is drawn by Edge, so by default it pins as
// "Microsoft Edge". Setting our own ID + relaunch command/icon/name on the window makes it show and pin as "KryoSuite"
// with the snowflake icon, and a pinned KryoSuite button starts KryoSuite.vbs (the normal launcher).
using System;
using System.Runtime.InteropServices;

namespace Kryo {
  [StructLayout(LayoutKind.Sequential, Pack = 4)]
  public struct PROPERTYKEY { public Guid fmtid; public uint pid; public PROPERTYKEY(Guid g, uint p) { fmtid = g; pid = p; } }

  [StructLayout(LayoutKind.Explicit, Size = 24)]
  public struct PROPVARIANT { [FieldOffset(0)] public ushort vt; [FieldOffset(8)] public IntPtr p; }

  [ComImport, Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  public interface IPropertyStore {
    [PreserveSig] int GetCount(out uint c);
    [PreserveSig] int GetAt(uint i, out PROPERTYKEY k);
    [PreserveSig] int GetValue(ref PROPERTYKEY k, out PROPVARIANT v);
    [PreserveSig] int SetValue(ref PROPERTYKEY k, ref PROPVARIANT v);
    [PreserveSig] int Commit();
  }

  public static class AppId {
    static readonly Guid FMT = new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3");
    [DllImport("shell32.dll")] static extern int SHGetPropertyStoreForWindow(IntPtr hwnd, ref Guid iid, [MarshalAs(UnmanagedType.Interface)] out IPropertyStore ps);
    [DllImport("ole32.dll")] static extern int PropVariantClear(ref PROPVARIANT pv);

    static void Set(IPropertyStore ps, uint pid, string val) {
      var k = new PROPERTYKEY(FMT, pid);
      var v = new PROPVARIANT();
      if (val == null) { v.vt = 0; } else { v.vt = 31; v.p = Marshal.StringToCoTaskMemUni(val); }  // VT_LPWSTR
      ps.SetValue(ref k, ref v);
      PropVariantClear(ref v);
    }

    public static string Get(IntPtr hwnd, uint pid) {
      var iid = typeof(IPropertyStore).GUID; IPropertyStore ps;
      if (SHGetPropertyStoreForWindow(hwnd, ref iid, out ps) != 0) return null;
      var k = new PROPERTYKEY(FMT, pid); PROPVARIANT v;
      if (ps.GetValue(ref k, out v) != 0 || v.vt != 31) { Marshal.ReleaseComObject(ps); return null; }
      string s = Marshal.PtrToStringUni(v.p); PropVariantClear(ref v); Marshal.ReleaseComObject(ps); return s;
    }

    public static bool Apply(IntPtr hwnd, string id, string relaunch, string name, string icon) {
      var iid = typeof(IPropertyStore).GUID; IPropertyStore ps;
      if (SHGetPropertyStoreForWindow(hwnd, ref iid, out ps) != 0) return false;
      try {
        Set(ps, 2, relaunch);   // RelaunchCommand
        Set(ps, 3, icon);       // RelaunchIconResource
        Set(ps, 4, name);       // RelaunchDisplayNameResource
        Set(ps, 5, id);         // ID (set last)
        ps.Commit();
        return true;
      } finally { Marshal.ReleaseComObject(ps); }
    }
  }
}
