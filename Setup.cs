using System;
using System.IO;
using System.Drawing;
using System.Diagnostics;
using System.Reflection;
using System.Windows.Forms;
using Microsoft.Win32;
using System.Threading;
using System.Security.Cryptography;
[assembly: AssemblyTitle("密笺 for Win")]
[assembly: AssemblyProduct("密笺 for Win")]
class Setup {
    const string Title="密笺 for Win";
    const string SubKey=@"Software\Microsoft\Windows\CurrentVersion\Uninstall\MiJianWin";
    static string Folder(Environment.SpecialFolder f) {return Environment.GetFolderPath(f);}
    static string home=Path.Combine(Folder(Environment.SpecialFolder.LocalApplicationData),@"Programs\MiJian");
    static string app=Path.Combine(home,"MiJian.exe");
    static string remove=Path.Combine(home,"Uninstall.exe");
    static string desktop=Path.Combine(Folder(Environment.SpecialFolder.DesktopDirectory),Title+".lnk");
    static string menu=Path.Combine(Folder(Environment.SpecialFolder.Programs),Title+".lnk");
    static Stream resource(string n){return Assembly.GetExecutingAssembly().GetManifestResourceStream(n);}
    static void write(string name,string path){
        string part=path+"."+Guid.NewGuid().ToString("N")+".new";
        using(var input=resource(name))using(var output=new FileStream(part,FileMode.CreateNew)) input.CopyTo(output);
        if(File.Exists(path))File.Replace(part,path,null);else File.Move(part,path);
    }
    static void link(string path){
        dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic shortcut=shell.CreateShortcut(path);
        shortcut.TargetPath=app;shortcut.WorkingDirectory=home;shortcut.IconLocation=app+",0";shortcut.Save();
    }
    static bool running(){
        Mutex mutex;
        if(!Mutex.TryOpenExisting(@"Local\MiJianDesktop",out mutex))return false;
        mutex.Dispose();MessageBox.Show("请先在密笺主界面点击「退出密笺」，再重试。",Title);return true;
    }
    [STAThread]static int Main(string[] args){
        try{
#if UNINSTALL
            if(running())return 1;
            if(MessageBox.Show("卸载密笺 for Win？本机身份和通讯录会保留。",Title,MessageBoxButtons.OKCancel)!=DialogResult.OK)return 0;
            using(var run=Registry.CurrentUser.OpenSubKey(@"Software\Microsoft\Windows\CurrentVersion\Run",true)){
                if(run!=null && String.Equals(run.GetValue("MiJianForWin") as string,"\""+app+"\" --startup",StringComparison.OrdinalIgnoreCase))
                    run.DeleteValue("MiJianForWin",false);
            }
            foreach(string file in new string[]{desktop,menu,app,Path.Combine(home,"NOTICE.txt")})if(File.Exists(file))File.Delete(file);
            Registry.CurrentUser.DeleteSubKeyTree(SubKey,false);
            MessageBox.Show("已移除程序和快捷方式。本机身份与通讯录仍在。",Title);
#else
            if(args.Length==1 && args[0]=="--check"){
                using(var sha=SHA256.Create())using(var s=resource("program"))
                using(var r=new StreamReader(resource("digest"))){
                    if(BitConverter.ToString(sha.ComputeHash(s)).Replace("-","")!=r.ReadToEnd().Trim())return 3;
                }
                return resource("remove")!=null && resource("logo")!=null && resource("notice")!=null ? 0:4;
            }
            Application.EnableVisualStyles();
            Form f=new Form{Text="安装 "+Title,StartPosition=FormStartPosition.CenterScreen,
                FormBorderStyle=FormBorderStyle.FixedDialog,MaximizeBox=false,ClientSize=new Size(510,344),
                BackColor=Color.White,Font=new Font("Microsoft YaHei UI",10),Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath)};
            f.Controls.Add(new PictureBox{Image=Image.FromStream(resource("logo")),SizeMode=PictureBoxSizeMode.Zoom,Bounds=new Rectangle(32,32,74,74)});
            f.Controls.Add(new Label{Text=Title,Bounds=new Rectangle(125,33,350,40),Font=new Font(f.Font.FontFamily,19,FontStyle.Bold),ForeColor=Color.MidnightBlue});
            f.Controls.Add(new Label{Text="Windows 64 位    /    "+Build.Version+" 测试版",Bounds=new Rectangle(129,79,340,24),ForeColor=Color.SlateGray});
            f.Controls.Add(new Label{Text="仅为当前用户安装，添加开始菜单入口。",Bounds=new Rectangle(32,135,450,23)});
            f.Controls.Add(new Label{Text=home,AutoEllipsis=true,Bounds=new Rectangle(32,164,448,28),ForeColor=Color.SlateGray});
            var box=new CheckBox{Text="在桌面创建快捷方式",Checked=true,Bounds=new Rectangle(32,207,310,30)};f.Controls.Add(box);
            var install=new Button{Text="安装并打开",Bounds=new Rectangle(310,268,164,46),FlatStyle=FlatStyle.Flat,BackColor=Color.FromArgb(37,39,186),ForeColor=Color.White};
            f.Controls.Add(install);f.AcceptButton=install;
            install.Click+=delegate{
                if(running())return;
                try{
                    install.Enabled=false;
                    Directory.CreateDirectory(home);
                    write("program",app);write("remove",remove);write("notice",Path.Combine(home,"NOTICE.txt"));
                    link(menu);if(box.Checked)link(desktop);
                    using(var key=Registry.CurrentUser.CreateSubKey(SubKey)){
                        key.SetValue("DisplayName",Title);key.SetValue("DisplayVersion",Build.Version);
                        key.SetValue("UninstallString","\""+remove+"\"");key.SetValue("DisplayIcon",app);
                    }
                    Process.Start(app);f.Close();
                }catch(Exception ex){MessageBox.Show(ex.Message,Title);install.Enabled=true;}
            };
            Application.Run(f);
#endif
            return 0;
        }catch(Exception ex){if(args.Length==0)MessageBox.Show(ex.Message,Title);return 2;}
    }
}
