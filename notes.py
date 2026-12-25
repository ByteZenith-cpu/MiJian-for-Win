"""MJN1 personal notes. Independent of Windows account keys and contact cards."""
import hashlib
import secrets
import unicodedata
from Crypto.Cipher import AES
from core import encode,decode,need

PREFIX='MJN1.'
LIMIT=32768
ROUNDS=600000
MAX_TEXT=65536

def password(value):
    value=unicodedata.normalize('NFC',value)
    need(15<=len(value.strip()) and len(value)<=256,'请设置 15 至 256 个字符的专用长口令，可用中文')
    need(not any(ch in value for ch in '\r\n\x00'),'请使用单行口令')
    return value.encode('utf8')

def _cipher(secret,salt,nonce):
    key=hashlib.pbkdf2_hmac('sha256',secret,salt,ROUNDS,dklen=32)
    aes=AES.new(key,AES.MODE_GCM,nonce=nonce,mac_len=16)
    aes.update(PREFIX.encode('ascii'))
    return aes

def lock(body,phrase,confirm):
    data=body.encode('utf8')
    need(body.strip() and len(data)<=LIMIT,'请输入正文，最多 32 KB')
    secret=password(phrase)
    need(secret==unicodedata.normalize('NFC',confirm).encode('utf8'),'两次输入的口令不一致')
    need(secret!=data,'请使用与正文不同的口令')
    salt,nonce=secrets.token_bytes(16),secrets.token_bytes(12)
    encrypted,tag=_cipher(secret,salt,nonce).encrypt_and_digest(data)
    return PREFIX+encode(salt+nonce+encrypted+tag)

def unlock(token,phrase):
    need(len(token)<=MAX_TEXT,'密文过长')
    token=''.join(token.split())
    need(token.startswith(PREFIX),'请复制完整的 MJN1. 备忘录')
    try:
        packet=decode(token[len(PREFIX):])
        need(45<=len(packet)<=LIMIT+44)
    except ValueError:
        raise ValueError('密文不完整，请重新复制') from None
    secret=password(phrase)
    try:
        aes=_cipher(secret,packet[:16],packet[16:28])
        return aes.decrypt_and_verify(packet[28:-16],packet[-16:]).decode('utf8')
    except ValueError:
        raise ValueError('口令不正确或密文已更改') from None
