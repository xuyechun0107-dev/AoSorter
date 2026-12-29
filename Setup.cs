using System;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Diagnostics;
using System.Threading;
using System.Windows.Forms;
using System.Security.Cryptography;
using System.Text;

[assembly:AssemblyTitle("AoSorter Setup")]
[assembly:AssemblyProduct("AoSorter")]
[assembly:AssemblyFileVersion("@VERSION@.0")]
[assembly:AssemblyVersion("@VERSION@.0")]

internal static class Setup {
    const string Release="@VERSION@";
    const string App="AoSorter.exe";
    const string Marker=".aosorter-install";
    static readonly string Parent=Path.Combine(Environment.GetEnvironmentVariable("LOCALAPPDATA"),"Programs");
    static readonly string Home=Path.Combine(Parent,"AoSorter");
    static bool quiet;
    static bool Exists(string path) {
        return File.Exists(path) || Directory.Exists(path);
    }
    static void Require(bool ok,string message) {
        if(!ok) throw new InvalidOperationException(message);
    }
    static void Plain(string path) {
        Require((File.GetAttributes(path)&FileAttributes.ReparsePoint)==0,"不支持链接目录。");
    }
    static Process Launch(string args) {
        return Process.Start(new ProcessStartInfo(Path.Combine(Home,App),args) {
            WorkingDirectory=Home, UseShellExecute=false
        });
    }
    static void Shortcut() {
        string folder=Path.Combine(Environment.GetEnvironmentVariable("APPDATA"),"Microsoft","Windows","Start Menu","Programs");
        Directory.CreateDirectory(folder);
        string link=Path.Combine(folder,"AoSorter.lnk");
        dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic l=shell.CreateShortcut(link);
        if(File.Exists(link) && !String.Equals((string)l.TargetPath,Path.Combine(Home,App),StringComparison.OrdinalIgnoreCase))return;
        l.TargetPath=Path.Combine(Home,App);
        l.WorkingDirectory=Home;
        l.Save();
    }
    static void Unpack(string stage) {
        using(Stream s=Assembly.GetExecutingAssembly().GetManifestResourceStream("app.zip")) {
            using(var sha=SHA256.Create()) {
                string sum=BitConverter.ToString(sha.ComputeHash(s)).Replace("-","").ToLowerInvariant();
                Require(sum=="@HASH@","安装包损坏，请重新下载。");
            }
            s.Position=0;
            using(var zip=new ZipArchive(s,ZipArchiveMode.Read)) {
                foreach(var item in zip.Entries) {
                    string dest=Path.GetFullPath(Path.Combine(stage,item.FullName));
                    Require(dest.StartsWith(stage+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase)
                            && !item.FullName.Contains(":"),"安装文件路径错误。");
                    Directory.CreateDirectory(Path.GetDirectoryName(dest));
                    item.ExtractToFile(dest,false);
                }
            }
        }
        Require(FileVersionInfo.GetVersionInfo(Path.Combine(stage,App)).ProductVersion==Release,"版本信息不匹配。");
        File.WriteAllText(Path.Combine(stage,Marker),Release);
    }
    static int Run(string[] args) {
        bool update=args.Length==2 && args[0]=="--update";
        quiet=args.Length==1 && args[0]=="--quiet";
        Require(update||quiet||args.Length==0,"安装参数无效。");
        bool existing=Directory.Exists(Home);
        if(existing) {
            Plain(Home);
            string marker=Path.Combine(Home,Marker);
            Require(File.Exists(marker)&&File.Exists(Path.Combine(Home,App)),"目标目录不是已知的 AoSorter 安装，请先检查目录。");
            Plain(marker);
            Version old=Version.Parse(File.ReadAllText(marker));
            int cmp=new Version(Release).CompareTo(old);
            Require(update ? cmp>0 : cmp>=0,"不能降级，请检查版本。");
        }
        Require(!update||existing,"未找到当前用户的安装。");
        if(!quiet&&!update && MessageBox.Show("为当前用户安装 AoSorter "+Release+"？\n安装位置："+Home+
                "\n保留设置与备份。请先正常退出正在运行的 AoSorter。","AoSorter",MessageBoxButtons.OKCancel)!=DialogResult.OK)return 2;
        Directory.CreateDirectory(Parent);
        Plain(Parent);
        string token=Guid.NewGuid().ToString("N");
        string stage=Path.Combine(Parent,".AoSorter-stage-"+token);
        string previous=Path.Combine(Parent,"AoSorter-previous-"+token);
        string failed=Path.Combine(Parent,"AoSorter-failed-"+token);
        bool saved=false,placed=false,exited=false;
        Process trial=null;
        try {
            if(update) {
                int pid=int.Parse(args[1]);
                Process old=null;
                try { old=Process.GetProcessById(pid); } catch(ArgumentException) {}
                if(old!=null)Require(old.WaitForExit(60000),"旧窗口尚未退出，请关闭后重试。");
                exited=true;
            }
            Require(!Exists(stage),"临时目录冲突。");
            Directory.CreateDirectory(stage);
            Unpack(stage);
            if(existing) {
                Directory.Move(Home,previous);
                saved=true;
            }
            Directory.Move(stage,Home);
            placed=true;
            if(!quiet) {
                string ready=Path.Combine(Home,".ready-"+token);
                trial=Launch("--update-ready="+token);
                for(int n=0;n<900&&!File.Exists(ready)&&!trial.HasExited;n++)Thread.Sleep(100);
                Require(File.Exists(ready)&&!trial.HasExited,"启动未确认。");
                try {File.Delete(ready);} catch(IOException) {}
            }
            try {Shortcut();} catch(Exception) {
                if(!quiet)MessageBox.Show("安装已成功。无法创建开始菜单快捷方式，请从安装目录启动。","AoSorter");
            }
            // Keep one recoverable old copy. Never recursively delete an existing installation.
            return 0;
        } catch(Exception e) {
            if(trial!=null&&!trial.HasExited) {
                throw new Exception("新窗口未及时确认，未强制退出。请正常关闭后检查安装目录。"+
                    (saved?"旧版本位于 "+previous:""));
            }
            if(placed)Directory.Move(Home,failed);
            if(saved)Directory.Move(previous,Home);
            if(exited&&File.Exists(Path.Combine(Home,App)))Launch("--update-ready="+token);
            throw new Exception("安装未完成。"+(existing?"已保留原版本。":"")+e.Message);
        } finally {
            if(Directory.Exists(stage)) {
                try {Directory.Delete(stage,true);} catch(IOException) {}
            }
        }
    }
    [STAThread] static int Main(string[] args) {
        try {
            using(FileStream guard=new FileStream(Path.Combine(Environment.GetEnvironmentVariable("LOCALAPPDATA"),
                    ".AoSorter-install.lock"),FileMode.OpenOrCreate,FileAccess.ReadWrite,FileShare.None,1,FileOptions.DeleteOnClose)){
                return Run(args);
            }
        } catch(Exception ex) {
            if(!quiet)MessageBox.Show("请检查安装目录与运行中的窗口。\n"+ex.Message,"AoSorter",MessageBoxButtons.OK,MessageBoxIcon.Error);
            return 1;
        }
    }
}
