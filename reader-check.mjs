// Run with Node 20+ from the repository root with packaged Python dependencies.
import {readFileSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import assert from 'node:assert/strict';
import vm from 'node:vm';

const html=readFileSync('MiJian-Reader.html','utf8');
const script=html.split('<script>')[1].split('</script>')[0];
const fields={};
const document={
  hidden:false, addEventListener(){},
  getElementById(id){return fields[id]??={value:'',textContent:'',focus(){}};}
};
const ctx=vm.createContext({crypto:globalThis.crypto,TextEncoder,TextDecoder,atob,btoa,
  document,window:{addEventListener(){}},setTimeout,clearTimeout});
vm.runInContext(script,ctx);
const source=`from notes import lock
import json
s='密笺\\n备忘录 💌 <script> & test' + '记'*1600
p='仅用于自动化测试的口令_12345é'
print(json.dumps([lock(s,p,p),s,p]))`;
const [token,body,pass]=JSON.parse(execFileSync('python',['-c',source],{encoding:'utf8'}));
assert.equal(await ctx.decryptNote(token,pass.normalize('NFD')),body);
await assert.rejects(ctx.decryptNote(token,pass+'!'));
const changed=token.slice(0,92)+(token[92]=='a'?'b':'a')+token.slice(93);
await assert.rejects(ctx.decryptNote(changed,pass));
await assert.rejects(ctx.decryptNote(token.replace('MJN1.','MJA1.'),pass));
document.getElementById('token').value=token;
fields.phrase.value=pass;
await fields.open.onclick();
assert.equal(fields.message.textContent,body);
assert.equal(fields.phrase.value,'');
assert.equal(fields.token.value,'');
fields.close.onclick();
assert.equal(fields.message.textContent,'');
console.log('PASS Windows -> Web Crypto, Unicode, tamper, wrong passphrase, clear');
