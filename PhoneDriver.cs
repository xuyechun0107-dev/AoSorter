// Windows x64 only. Never accept an INF path, hardware ID or executable from the caller.
using System;
using System.IO;
using System.Text;
using System.Text.RegularExpressions;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Security.Principal;
using System.Collections.Generic;
using System.Threading;
[assembly:DefaultDllImportSearchPaths(DllImportSearchPath.System32)]
class PhoneDriver {
    [StructLayout(LayoutKind.Sequential)]
    struct Device { public int size; public Guid guid; public uint instance; public IntPtr reserved; }
    [StructLayout(LayoutKind.Sequential, CharSet=CharSet.Unicode)]
    struct Driver {
        public int size, type; public IntPtr reserved;
        [MarshalAs(UnmanagedType.ByValTStr,SizeConst=256)] public string description;
        [MarshalAs(UnmanagedType.ByValTStr,SizeConst=256)] public string manufacturer;
        [MarshalAs(UnmanagedType.ByValTStr,SizeConst=256)] public string provider;
        public long date; public ulong version;
    }
    [StructLayout(LayoutKind.Sequential, CharSet=CharSet.Unicode)]
    struct Signer {
        public int size;
        [MarshalAs(UnmanagedType.ByValTStr,SizeConst=260)] public string catalog;
        [MarshalAs(UnmanagedType.ByValTStr,SizeConst=260)] public string publisher;
        [MarshalAs(UnmanagedType.ByValTStr,SizeConst=260)] public string version;
    }
    const string dll="setupapi.dll";
    [DllImport(dll,CharSet=CharSet.Unicode)] static extern IntPtr SetupDiGetClassDevs(IntPtr guid,string bus,IntPtr hwnd,int flags);
    [DllImport(dll,SetLastError=true)] static extern bool SetupDiEnumDeviceInfo(IntPtr h,int i,ref Device d);
    [DllImport(dll,CharSet=CharSet.Unicode)] static extern bool SetupDiGetDeviceInstanceId(IntPtr h,ref Device d,StringBuilder id,int size,IntPtr needed);
    [DllImport(dll,CharSet=CharSet.Unicode)] static extern bool SetupDiGetDeviceRegistryProperty(IntPtr h,ref Device d,int prop,out int type,byte[] data,int size,out int used);
    [DllImport(dll)] static extern bool SetupDiBuildDriverInfoList(IntPtr h,ref Device d,int type);
    [DllImport(dll,CharSet=CharSet.Unicode,SetLastError=true)] static extern bool SetupDiEnumDriverInfo(IntPtr h,ref Device d,int type,int i,ref Driver driver);
    [DllImport(dll,CharSet=CharSet.Unicode)] static extern bool SetupDiGetDriverInfoDetail(IntPtr h,ref Device d,ref Driver driver,IntPtr data,int size,IntPtr needed);
    [DllImport(dll,CharSet=CharSet.Unicode)] static extern bool SetupVerifyInfFile(string path,IntPtr platform,ref Signer signer);
    [DllImport(dll)] static extern bool SetupDiDestroyDeviceInfoList(IntPtr h);
    [DllImport("newdev.dll")] static extern bool DiInstallDevice(IntPtr hwnd,IntPtr h,ref Device d,ref Driver driver,int flags,out bool reboot);

    static string Service(IntPtr h,Device d) {
        byte[] buf=new byte[1024];int type,used;
        if(!SetupDiGetDeviceRegistryProperty(h,ref d,4,out type,buf,buf.Length,out used)||type!=1)return "";
        return Encoding.Unicode.GetString(buf,0,used).TrimEnd('\0').ToLowerInvariant();
    }
    // Only regular iPhone composite parents in Apple's INF. No interfaces, DFU or recovery.
    internal static bool Phone(string id) {
        return Regex.IsMatch(id,@"^USB\\VID_05AC&PID_12(9[0-479AC-F]|A[0-68-9A-C])\\[^\\]+\z",RegexOptions.IgnoreCase|RegexOptions.CultureInvariant);
    }
    internal static bool Conflict(string service) {
        return service=="libusb0"||service=="libusbk"||service=="winusb";
    }
    static bool Signed(string inf) {
        Signer s=new Signer{size=Marshal.SizeOf(typeof(Signer))};
        return SetupVerifyInfFile(inf,IntPtr.Zero,ref s)
            && s.publisher=="Microsoft Windows Hardware Compatibility Publisher"
            && String.Equals(Path.GetFileName(s.catalog),"AppleUSB.cat",StringComparison.OrdinalIgnoreCase);
    }
    static string Digest(byte[] bytes) {
        using(var sha=SHA256.Create())return BitConverter.ToString(sha.ComputeHash(bytes)).Replace("-","");
    }
    static string Version(ulong v) {
        return String.Join(".",v>>48,(v>>32)&65535,(v>>16)&65535,v&65535);
    }
    static int Result(string token,string message) {
        if(token!=null)return 12;
        Console.WriteLine(message);
        return 0;
    }
    static int Inspect(IntPtr h,string token) {
        var phones=new Dictionary<string,Device>();
        for(int i=0;;i++){
            Device d=new Device{size=Marshal.SizeOf(typeof(Device))};
            if(!SetupDiEnumDeviceInfo(h,i,ref d)){
                if(Marshal.GetLastWin32Error()!=259)return 13;
                break;
            }
            var id=new StringBuilder(512);
            if(!SetupDiGetDeviceInstanceId(h,ref d,id,id.Capacity,IntPtr.Zero))return 13;
            if(Phone(id.ToString()))phones.Add(id.ToString(),d);
        }
        if(phones.Count!=1)return Result(token,phones.Count==0?"none":"multiple");
        var phone=new List<string>(phones.Keys)[0];
        var dev=phones[phone];
        string svc=Service(h,dev);
        if(!Conflict(svc)&&token!=null)return 12;
        if(!SetupDiBuildDriverInfoList(h,ref dev,2))return 13;
        Driver best=new Driver();string bestInf=null;
        IntPtr buf=Marshal.AllocHGlobal(65536);
        try{
            for(int i=0;;i++){
                Driver drv=new Driver{size=Marshal.SizeOf(typeof(Driver))};
                if(!SetupDiEnumDriverInfo(h,ref dev,2,i,ref drv)){
                    if(Marshal.GetLastWin32Error()!=259)return 13;
                    break;
                }
                if(drv.provider!="Apple, Inc."||drv.version<=best.version)continue;
                // SP_DRVINFO_DETAIL_DATA_W on AMD64: aligned size, section, INF, hardware ID.
                Marshal.WriteInt32(buf,1584);
                if(!SetupDiGetDriverInfoDetail(h,ref dev,ref drv,buf,65536,IntPtr.Zero))continue;
                string section=Marshal.PtrToStringUni(IntPtr.Add(buf,32));
                string inf=Marshal.PtrToStringUni(IntPtr.Add(buf,544));
                string hardware=Marshal.PtrToStringUni(IntPtr.Add(buf,1576));
                if(!String.Equals(section,"AppleUSB_CCGPDriverInstall",StringComparison.OrdinalIgnoreCase)
                   ||!String.Equals(hardware,phone.Substring(0,phone.LastIndexOf('\\')),StringComparison.OrdinalIgnoreCase)
                   ||!Signed(inf))continue;
                best=drv;bestInf=inf;
            }
        }finally{Marshal.FreeHGlobal(buf);}
        if(bestInf==null)return Result(token,"missing");
        if(!Conflict(svc))return Result(token,svc=="usbccgp"?"normal":"unknown");
        string hash=Digest(Encoding.UTF8.GetBytes(phone+"|"+svc+"|"+best.version+"|"+Digest(File.ReadAllBytes(bestInf))));
        if(token==null)return Result(null,"conflict "+svc+" "+Version(best.version)+" "+hash);
        if(hash!=token||Service(h,dev)!=svc||!Signed(bestInf))return 12;
        bool reboot;
        if(!DiInstallDevice(IntPtr.Zero,h,ref dev,ref best,0,out reboot))return 13;
        return reboot?11:10;
    }
    static int Main(string[] args){
        try{
            string token=null;
            if(args.Length!=0){
                if(args.Length!=2||args[0]!="--repair"||!Regex.IsMatch(args[1],@"^[A-F0-9]{64}\z")
                   ||!new WindowsPrincipal(WindowsIdentity.GetCurrent()).IsInRole(WindowsBuiltInRole.Administrator))return 13;
                token=args[1];
            }
            using(var gate=new Mutex(false,@"Local\AoSorterPhoneDriver")){
                if(!gate.WaitOne(0))return 12;
                IntPtr h=SetupDiGetClassDevs(IntPtr.Zero,"USB",IntPtr.Zero,6);
                try{return h==new IntPtr(-1)?13:Inspect(h,token);}
                finally{if(h!=new IntPtr(-1))SetupDiDestroyDeviceInfoList(h);gate.ReleaseMutex();}
            }
        }catch{return 13;}
    }
}
