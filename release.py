"""Publisher utility. Signing material is outside the repository."""
import sys,os,json,hashlib,base64
from pathlib import Path
from Crypto.PublicKey import ECC
from Crypto.Signature import eddsa
from core import protect,need
from version import VERSION
root=Path(__file__).resolve().parent
key=Path(os.environ['MJ_SIGNING_KEY']).resolve()
need(not key.is_relative_to(root.parent),'签名文件必须在仓库之外')
pub=root/'trust.py'
if sys.argv[1]=='init':
    need(not key.exists() and not pub.exists(),'禁止覆盖既有发布身份')
    signing=ECC.generate(curve='Ed25519')
    key.parent.mkdir(exist_ok=True,parents=True)
    key.write_bytes(protect(signing.export_key(format='DER')))
    pub.write_text('VERIFY_KEY='+repr(signing.public_key().export_key(format='PEM'))+'\n',encoding='utf8')
else:
    from upgrade import verify
    signing=ECC.import_key(protect(key.read_bytes(),True))
    folder=Path(sys.argv[1])
    payload=(folder/'MiJian.exe').read_bytes()
    reader=(root/'MiJian-Reader.html').read_bytes().replace(b'\r\n',b'\n')
    manifest=json.dumps(dict(app='mijian-windows-x64',version=VERSION,size=len(payload),
          reader_sha256=hashlib.sha256(reader).hexdigest(),
          sha256=hashlib.sha256(payload).hexdigest(),setup_sha256=hashlib.sha256((folder/'MiJian-Setup.exe').read_bytes()).hexdigest(),notes=sys.argv[2]),ensure_ascii=False,indent=2).encode('utf8')
    sig=base64.b64encode(eddsa.new(signing,'rfc8032').sign(manifest))
    verify(manifest,sig,payload)
    (folder/'version.json').write_bytes(manifest)
    (folder/'version.sig').write_bytes(sig)
    print(manifest.decode('utf8'))
