"""Signed private Git channel. Never checks out or runs remote scripts."""
import hashlib,os,sys,json,base64,tempfile,shutil,subprocess as sp,time,re
from pathlib import Path
from Crypto.Signature import eddsa
from Crypto.PublicKey import ECC
from core import need, ROOT
from version import VERSION
from trust import VERIFY_KEY
REMOTE='https://github.com/zhaomengliu666-debug/MiJian-for-Win.git'
REF='refs/heads/windows-beta'
def git_path():
    options=[shutil.which('git.exe',path=os.environ.get('PATH','')),str(Path(os.environ['ProgramFiles'])/'Git/cmd/git.exe')]
    for p in options:
        if p and Path(p).is_file():return p
    shell=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    folder=sp.run([str(shell),'-NoProfile','-NonInteractive','-Command',
        '(Get-AppxPackage OpenAI.CodexPrimaryRuntime* | Sort-Object Version -Descending | Select-Object -First 1).InstallLocation'],
        capture_output=True,timeout=12,creationflags=sp.CREATE_NO_WINDOW).stdout.decode(errors='replace').strip()
    if folder:
        p=Path(folder)/'dependencies/native/git/cmd/git.exe'
        if p.is_file():return str(p)
    raise ValueError('未找到 Git，请先安装 Git for Windows 后重试')
def git(path,cwd,*args,timeout=80):
    env=dict(os.environ,GIT_TERMINAL_PROMPT='0',GCM_INTERACTIVE='never',GIT_CONFIG_NOSYSTEM='0')
    p=sp.run([path,'-c','credential.interactive=false','-c','credential.username=zhaomengliu666-debug',
             '-c','core.hooksPath=NUL',*args],cwd=cwd,env=env,timeout=timeout,capture_output=True,
             creationflags=sp.CREATE_NO_WINDOW)
    if p.returncode:raise ValueError('无法连接私有仓库。检查网络和 Git 登录后重试')
    return p.stdout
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
    root=ROOT/'channel'
    root.mkdir(parents=True,exist_ok=True)
    g=git_path()
    if not (root/'HEAD').exists():git(g,root,'init','--bare','-q')
    remote=git(g,root,'ls-remote',REMOTE,REF,timeout=35).split()
    need(remote,'更新通道尚未发布')
    head=remote[0].decode('ascii')
    need(re.fullmatch('[0-9a-f]{40}',head),'远端版本无效')
    if not force and (root/'checked').exists() and (root/'checked').read_text()==head+' '+base:return None
    git(g,root,'fetch','--depth=1','--no-tags',REMOTE,REF,timeout=150)
    def file(name):return git(g,root,'cat-file','blob',head+':'+name)
    manifest=file('version.json');sig=file('version.sig')
    obj=verify(manifest,sig)
    if version(obj['version'])<=version(base):
        (root/'checked').write_text(head+' '+base)
        return None
    payload=file('MiJian.exe');verify(manifest,sig,payload)
    return obj,manifest,sig,payload
def install(item):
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
