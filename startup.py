"""Optional per-user Windows sign-in setting, independent of identity backup."""
import sys
import winreg

RUN=r'Software\Microsoft\Windows\CurrentVersion\Run'
NAME='MiJianForWin'

def command():
    return '"'+sys.executable+'" --startup'

def enabled():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,RUN,0,winreg.KEY_QUERY_VALUE) as k:
            value,kind=winreg.QueryValueEx(k,NAME)
            return kind==winreg.REG_SZ and value.casefold()==command().casefold()
    except FileNotFoundError:return False

def set_enabled(enable):
    if not getattr(sys,'frozen',False):
        raise ValueError('请在打包后的密笺里设置开机自启。')
    if enable:
        if len(command())>260 or sys.executable.startswith('\\\\'):
            raise ValueError('请将程序安装在路径较短的本地目录。')
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER,RUN,0,winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k,NAME,0,winreg.REG_SZ,command())
    elif enabled():
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,RUN,0,winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k,NAME)
    if enabled()!=enable:raise OSError('无法保存启动设置')
