"""MiJian 1 wire compatibility and Windows user-bound state."""
import base64, ctypes as C, hashlib, json, os, re, secrets, unicodedata
from pathlib import Path
from Crypto.Protocol import HPKE,DH
from Crypto.PublicKey import ECC

ROOT=Path(os.environ['LOCALAPPDATA'])/'MiJian'
def protect(data,unlock=False):
    class Blob(C.Structure):
        _fields_=[('size',C.c_ulong),('buf',C.c_void_p)]
    data=C.create_string_buffer(data)
    src=Blob(C.sizeof(data)-1,C.addressof(data)); dst=Blob()
    api=C.windll.crypt32.CryptUnprotectData if unlock else C.windll.crypt32.CryptProtectData
    if not api(C.byref(src),None,None,None,None,1,C.byref(dst)):
        raise OSError('无法使用本机 Windows 用户身份保护数据')
    try:return C.string_at(dst.buf,dst.size)
    finally:C.windll.kernel32.LocalFree(C.c_void_p(dst.buf))

def need(test,msg='内容无效或密钥不匹配'):
    if not test:raise ValueError(msg)
def encode(b):return base64.b64encode(b).decode('ascii')
def decode(s):
    b=base64.b64decode(s,validate=True)
    need(encode(b)==s)
    return b
def raw(k):return k.public_key().export_key(format='raw')
def digest(b):return hashlib.sha256(b).digest()
def card(k):
    b=raw(k)
    return 'MJC1.'+encode(b+digest(b)[:4])
def public(s):
    s=s.strip()
    if s.startswith('MJC1.') and len(s)==53:
        b=decode(s[5:])
        need(b[32:]==digest(b[:32])[:4],'名片校验不通过')
        b=b[:32]
    elif re.fullmatch('[0-9a-fA-F]{64}',s):b=bytes.fromhex(s)
    else:b=decode(s)
    need(len(b)==32,'需要完整名片或 32 字节 X25519 公钥')
    return DH.import_x25519_public_key(b)
def code(s):return digest(raw(public(s)))[:16].hex(' ',2).upper()
def cipher(peer,other,prefix,enc=None):
    return HPKE.new(receiver_key=peer,sender_key=other,enc=enc,
        info=prefix.encode(),aead_id=HPKE.AEAD.CHACHA20_POLY1305)
def seal(body,to,me):
    data=body.encode()
    need(body.strip() and len(data)<=1200,'请输入 1 至 1200 字节的消息')
    ctx=cipher(public(to),me,'MJA1.')
    return 'MJA1.'+encode(raw(me)+ctx.enc+ctx.seal(data))
def read(token,me):
    token=token.strip()
    prefix=token[:5]
    need(len(token)<=2048 and prefix in ('MJK1.','MJA1.'),'请先复制整条 MJA1. 或 MJK1. 密文')
    packet=decode(token[5:]); sender=None
    if prefix=='MJA1.':
        sender=DH.import_x25519_public_key(packet[:32]); packet=packet[32:]
    need(49<=len(packet)<=1248)
    data=cipher(me,sender,prefix,packet[:32]).unseal(packet[32:])
    return data.decode(),card(sender) if sender else None
def norm(s):
    s=unicodedata.normalize('NFC',s).strip()
    return re.sub(r'(?<=[\u3400-\u9fff]) +(?=[\u3400-\u9fff])','',s)
def contact_email(value):
    need(isinstance(value,str),'请填写有效邮箱')
    value=value.strip()
    if value:
        need(len(value)<=254 and re.fullmatch(r'[^@\s<>]+@[^@\s<>.]+(?:\.[^@\s<>.]+)+',value)
             and not any(unicodedata.category(ch).startswith('C') for ch in value),
             '请填写有效邮箱，例如 lin@example.com，或留空')
    return value
def match(s,book):
    s=norm(s)
    if not s or '…' in s or '...' in s:return None
    names=[name for name in book if norm(name)==s]
    return names[0] if len(names)==1 else None
class State:
    def __init__(self,root=ROOT):
        root.mkdir(exist_ok=True,parents=True)
        self.path=root/'account.dpapi'
        if self.path.exists():
            self.data=json.loads(protect(self.path.read_bytes(),True))
        else:
            self.data=dict(key=encode(secrets.token_bytes(32)),book={},box=None,auto=False,updates=True)
            self.save()
        self.me=DH.import_x25519_private_key(decode(self.data['key']))
        self.book=self.data['book']
    def _write(self,data):
        tmp=self.path.with_suffix('.tmp')
        blob=protect(json.dumps(data,ensure_ascii=False).encode())
        try:
            with tmp.open('wb') as out:
                out.write(blob)
                out.flush()
                os.fsync(out.fileno())
            os.replace(tmp,self.path)
        finally:
            tmp.unlink(missing_ok=True)
    def save(self):
        self._write(self.data)
    def last_recipient(self):
        token=self.data.get('last_recipient')
        if token:
            return next((name for name,f in self.book.items() if f['card']==token),None)
    def remember(self,token):
        if self.data.get('last_recipient')==token:return
        account=dict(self.data,last_recipient=token)
        self._write(account)
        self.data=account
    def rotate(self,*,keep_old):
        """Commit the protected account before making a new identity active."""
        previous=self.data.get('previous',[])+[self.data['key']] if keep_old else []
        need(len(previous)<=8,'最多保留 8 把旧密钥，请先处理旧密钥')
        key=secrets.token_bytes(32)
        identity=DH.import_x25519_private_key(key)
        new_card=card(identity)
        need(new_card!=card(self.me),'生成失败，请重试')
        account=dict(self.data,key=encode(key),previous=previous)
        self._write(account)
        self.data,self.me=account,identity
        return new_card
    def forget_previous(self):
        account=dict(self.data,previous=[])
        self._write(account)
        self.data=account
    def replacement(self,name,s):
        need(name in self.book,'请重新选择联系人')
        token=card(public(s))
        need(token!=card(self.me),'请使用对方的名片')
        need(token!=self.book[name]['card'],'这张名片没有变化')
        need(all(f['card']!=token for f in self.book.values()),'这张名片已由其他联系人使用')
        return token
    def replace_card(self,name,s):
        token=self.replacement(name,s)
        book=dict(self.book)
        book[name]=dict(book[name],card=token,verified=False)
        account=dict(self.data,book=book)
        if self.last_recipient()==name:account.pop('last_recipient',None)
        self._write(account)
        self.data,self.book=account,book
    def edit_contact(self,old,name,email):
        name=norm(name)
        need(old in self.book and (old==name or name not in self.book),'请填写唯一的姓名或备注')
        need(name and len(name)<=48 and not any(unicodedata.category(c).startswith('C') for c in name),'请填写清晰、唯一的姓名或备注')
        book=dict(self.book)
        book[name]=dict(book.pop(old),email=contact_email(email))
        account=dict(self.data,book=book)
        self._write(account)
        self.data,self.book=account,book
    def add(self,name,s,email=''):
        name=norm(name)
        need(name and len(name)<=48 and not any(unicodedata.category(c).startswith('C') for c in name),'请填写清晰、唯一的微信备注')
        c=card(public(s))
        need(c!=card(self.me),'这是你自己的名片。试用请点「单机体验」')
        need(name not in self.book and all(f['card']!=c for f in self.book.values()),'已有同名联系人或相同公钥，请先检查通讯录')
        book=dict(self.book)
        book[name]=dict(card=c,verified=False,email=contact_email(email))
        account=dict(self.data,book=book)
        self._write(account)
        self.data,self.book=account,book
    def decrypt(self,s):
        try:body,sender=read(s,self.me)
        except ValueError:
            for old in reversed(self.data.get('previous',[])):
                try:
                    body,sender=read(s,DH.import_x25519_private_key(decode(old)))
                except ValueError:continue
                return '旧密钥 · 请让对方更新名片  /  '+self.author(sender),body
            raise
        return self.author(sender),body
    def author(self,sender):
        if not sender:return '键盘消息 · 无法核验发件人'
        if sender==card(self.me):return '本机试读'
        for name,f in self.book.items():
            if f['card']==sender:return name+(' · 已核对' if f['verified'] else ' · 安全码未核对')
        return '陌生名片 · 身份未核对'
