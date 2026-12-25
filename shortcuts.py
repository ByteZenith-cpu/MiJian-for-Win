"""User-defined shortcuts. Submit is local to the input bar."""
import ctypes as c
from ctypes import wintypes as w
import string

DEFAULTS={'B':'Ctrl+Alt+B','C':'Ctrl+Alt+C','M':'Ctrl+Alt+J','T':'Ctrl+Alt+T','S':'Ctrl+Enter'}
TITLES={'B':'写信','C':'读信','M':'开关全局加密栏','T':'框选微信姓名','S':'加密填入 / 复制'}
GLOBAL='BCMT'
MODS={'Ctrl+Alt':3,'Ctrl+Shift':6,'Alt+Shift':5,'Ctrl':2,'Alt':1,'Ctrl+Alt+Shift':7,'Shift':4,'无':0}
KEYS={key:ord(key) for key in string.ascii_uppercase+string.digits}
KEYS.update({'F'+str(i):111+i for i in range(1,12)})
KEYS['Enter']=13
OFF='关闭'
u=c.windll.user32

def split(value):
    mods,_,key=value.rpartition('+')
    return mods or '无',key

def combine(mods,key):
    if key==OFF:return OFF
    return key if mods=='无' else mods+'+'+key

def display(value):
    return value.replace('+',' + ')

def spec(value):
    mods,key=split(value)
    return MODS[mods],KEYS[key]

def validate(values):
    if not isinstance(values,dict) or set(values)!=set(DEFAULTS):
        raise ValueError('请检查快捷键设置')
    seen={}
    for action,title in TITLES.items():
        value=values[action]
        if value==OFF:continue
        if not isinstance(value,str):raise ValueError('请重新选择按键')
        mods,key=split(value)
        if mods not in MODS or key not in KEYS or value!=combine(mods,key):
            raise ValueError('请重新选择按键')
        if mods in ('无','Shift') and len(key)==1:
            raise ValueError(title+'需要搭配 Ctrl 或 Alt，以免影响日常打字')
        if key=='Enter' and action!='S':
            raise ValueError('Enter 只用于输入栏内加密，请为'+title+'选择其他键')
        if value in ('Ctrl+V','Ctrl+C','Ctrl+X','Ctrl+A','Ctrl+Z','Ctrl+Y','Alt+F4'):
            raise ValueError(display(value)+' 是常用系统或编辑按键，请换一组')
        if value in seen:
            raise ValueError(seen[value]+'和'+title+'重复使用了 '+display(value))
        seen[value]=title

def load(data):
    values=data.get('shortcuts',DEFAULTS)
    if isinstance(values,dict) and set(values)==set('BCTS'):
        # Preserve a custom assignment from before the global bar existed.
        values=dict(values,M=OFF if DEFAULTS['M'] in values.values() else DEFAULTS['M'])
    try:validate(values)
    except ValueError:return DEFAULTS.copy()
    return values.copy()

def event_value(event):
    # Tk on Windows provides the virtual key code and the modifier state.
    key=next((key for key,vk in KEYS.items() if vk==event.keycode),None)
    if key is None:return None
    flags=(2 if event.state & 4 else 0)|(4 if event.state & 1 else 0)|(1 if event.state & 0x20008 else 0)
    label=next(name for name,mask in MODS.items() if mask==flags)
    return combine(label,key)

class NativeWindow:
    """Dispatch WM_HOTKEY on Tk's UI thread, independent of the tray thread."""
    def __init__(self,events):
        u.CreateWindowExW.restype=w.HWND
        u.SetWindowLongPtrW.restype=c.c_void_p
        u.CallWindowProcW.restype=c.c_ssize_t
        u.CallWindowProcW.argtypes=[c.c_void_p,w.HWND,w.UINT,w.WPARAM,w.LPARAM]
        self.events=events
        self.handle=w.HWND(u.CreateWindowExW(0,'STATIC','MiJianKeys',0,0,0,0,0,None,None,None,None))
        if not self.handle:raise OSError('无法初始化快捷键')
        self.callback=c.WINFUNCTYPE(c.c_ssize_t,w.HWND,w.UINT,w.WPARAM,w.LPARAM)(self.dispatch)
        self.old=u.SetWindowLongPtrW(self.handle,-4,self.callback)
        if not self.old:
            u.DestroyWindow(self.handle)
            raise OSError('无法初始化快捷键')
    def dispatch(self,hwnd,msg,wp,lp):
        if msg==0x312:
            self.events.put(('shortcut',int(wp)))
            return 0
        return u.CallWindowProcW(self.old,hwnd,msg,wp,lp)
    def register(self,slot,value):
        mods,vk=spec(value)
        return bool(u.RegisterHotKey(self.handle,slot,0x4000|mods,vk))
    def release(self,slot):
        u.UnregisterHotKey(self.handle,slot)
    def close(self):
        if self.handle:
            u.SetWindowLongPtrW(self.handle,-4,c.c_void_p(self.old))
            u.DestroyWindow(self.handle)
            self.handle=None

class Bindings:
    """Stage new combinations before releasing any of the working shortcuts."""
    def __init__(self,backend,values):
        self.backend=backend
        self.live={}
        self.serial=100
        self.values=values.copy()
        for action in GLOBAL:
            value=values[action]
            if value==OFF:continue
            slot=self.acquire(value)
            if slot:self.live[value]=slot
    def acquire(self,value):
        self.serial=self.serial%0xBFFF+1
        while self.serial in self.live.values():self.serial=self.serial%0xBFFF+1
        if self.backend.register(self.serial,value):return self.serial
    def missing(self):
        return [a for a in GLOBAL if self.values[a]!=OFF and self.values[a] not in self.live]
    def action(self,slot):
        return next((a for a in GLOBAL if self.live.get(self.values[a])==slot),None)
    def apply(self,values,persist):
        validate(values)
        staged={}
        try:
            for action in GLOBAL:
                value=values[action]
                if value==OFF or value in self.live:continue
                slot=self.acquire(value)
                if not slot:raise ValueError(display(value)+' 已被占用或系统不支持，请换一组')
                staged[value]=slot
            # Check availability without permanently registering the local action.
            local=values['S']
            if local!=OFF and local not in self.live and local!=self.values['S']:
                slot=self.acquire(local)
                if not slot:raise ValueError(display(local)+' 已被占用，请换一组')
                self.backend.release(slot)
            persist()
        except Exception:
            for slot in staged.values():self.backend.release(slot)
            raise
        wanted={values[a] for a in GLOBAL}
        for old in list(self.live):
            if old not in wanted:self.backend.release(self.live.pop(old))
        self.live.update(staged)
        self.values=values.copy()
    def close(self):
        for slot in self.live.values():self.backend.release(slot)
        self.live.clear()
        self.backend.close()
