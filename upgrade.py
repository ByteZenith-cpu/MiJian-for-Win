"""Signed HTTPS update channel. No account required."""
import hashlib,os,sys,json,base64,tempfile,shutil,subprocess as sp,time,re
from pathlib import Path
from Crypto.Signature import eddsa
from Crypto.PublicKey import ECC
from core import need, ROOT, protect
import network
from version import VERSION
from trust import VERIFY_KEY
REPO='ByteZenith-cpu/MiJian-for-Win'
BASE='https://raw.githubusercontent.com/'+REPO+'/windows-beta/'
def require_online():
    need(not network.blocked,network.OFFLINE)
    path=ROOT/'account.dpapi'
    if path.exists():
        account=json.loads(protect(path.read_bytes(),True))
        need(not account.get('offline',False),network.OFFLINE)
def download(name,limit):
    require_online()
    import urllib.request as request
    import urllib.error as error
    for prefix in [BASE,'https://github.com/'+REPO+'/raw/refs/heads/windows-beta/']:
        try:
            req=request.Request(prefix+name,headers={'User-Agent':'MiJian-Windows/'+VERSION,'Cache-Control':'no-cache'})
            with request.urlopen(req,timeout=35) as response:
                need(response.geturl().startswith('https://'),'不安全的更新地址')
                data=response.read(limit+1)
                need(0<len(data)<=limit,'更新文件大小异常')
                return data
        except (error.URLError,OSError):pass
    raise ValueError('无法连接 GitHub，请检查网络后重试')
def version(v):
    need(re.fullmatch(r'\d{1,5}\.\d{1,5}\.\d{1,5}',v),'版本错误')
    return tuple(map(int,v.split('.')))
def verify(manifest,sig,payload=None):
    try:
        eddsa.new(ECC.import_key(VERIFY_KEY),'rfc8032').verify(manifest,base64.b64decode(sig))
        obj=json.loads(manifest)
        need(obj['app']=='mijian-windows-x64')
        version(obj['version'])
        if payload is not None:
            need(len(payload)==obj['size'] and hashlib.sha256(payload).hexdigest()==obj['sha256'])
        return obj
    except Exception as e:raise ValueError('更新签名或完整性校验失败，已拒绝安装') from e
def check(base=VERSION,force=False):
    require_online()
    manifest=download('version.json',8192)
    sig=download('version.sig',256)
    obj=verify(manifest,sig)
    if version(obj['version'])<=version(base):return None
    need(0<obj['size']<=104857600,'更新包大小异常')
    payload=download('MiJian.exe',obj['size'])
    verify(manifest,sig,payload)
    return obj,manifest,sig,payload
def install(item):
    require_online()
    need(getattr(sys,'frozen',False),'源码运行时不能自动替换，请使用打包版')
    obj,m,s,p=item;verify(m,s,p)
    target=Path(sys.executable)
    need(os.access(target.parent,os.W_OK),'请将程序移到可写目录')
    tmp=Path(tempfile.mkdtemp(prefix='upgrade-',dir=ROOT))
    update=tmp/'MiJian.exe';update.write_bytes(p)
    (tmp/'version.json').write_bytes(m);(tmp/'version.sig').write_bytes(s)
    verify(m,s,update.read_bytes())
    sp.Popen([str(update),'--replace',str(target)],env=dict(os.environ,PYINSTALLER_RESET_ENVIRONMENT='1'))
def replace(dest):
    require_online()
    binary=Path(sys.executable);folder=binary.parent
    need(folder.parent.resolve()==ROOT.resolve() and folder.name.startswith('upgrade-'))
    payload=binary.read_bytes()
    data=verify((folder/'version.json').read_bytes(),(folder/'version.sig').read_bytes(),payload)
    need(data['version']==VERSION)
    target=Path(dest).resolve()
    need(target.name=='MiJian.exe' and target.is_file() and target!=binary)
    stage=target.with_suffix('.'+os.urandom(6).hex()+'.new')
    with stage.open('xb') as file:file.write(payload)
    for _ in range(120):
        try:os.replace(stage,target);break
        except PermissionError:time.sleep(.25)
    else:raise OSError('程序未退出，请手动下载新版')
    sp.Popen([str(target)],env=dict(os.environ,PYINSTALLER_RESET_ENVIRONMENT='1'))
