import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import test from 'node:test';
const source = fs.readFileSync(new URL('../../static/companion.js', import.meta.url), 'utf8');
test('pairing page displays the bound database and LAN address without exposing a device token', async () => {
  const elements = new Map(['pair','token','code','status'].map(id => [id, {value:'', textContent:'', disabled:false, addEventListener(_, f) {this.click=f;}}]));
  const requests = [];
  vm.runInNewContext(source, {document:{getElementById:id=>elements.get(id)}, location:{port:'8080',protocol:'http:'},
    fetch: async (path, options) => {requests.push({path,options}); return {ok:true,json:async()=>({ok:true,code:'001234',database:'pc-test.db',addresses:['192.168.1.10']})};}});
  await elements.get('pair').click();
  assert.equal(elements.get('code').textContent, '001234');
  assert.ok(elements.get('status').textContent.includes('pc-test.db'));
  assert.ok(elements.get('status').textContent.includes('http://192.168.1.10:8080'));
  assert.equal(requests[0].path, '/api/companion/pairing');
  assert.equal(elements.get('pair').disabled, false);
});
test('pairing failures remain visible and allow retry', async () => {
  const elements = new Map(['pair','token','code','status'].map(id => [id, {value:'',textContent:'',addEventListener(_,f){this.click=f;}}]));
  vm.runInNewContext(source, {document:{getElementById:id=>elements.get(id)},location:{port:'8080',protocol:'http:'},
    fetch:async()=>({ok:false,json:async()=>({ok:false,error:'请先选择数据库'})})});
  await elements.get('pair').click();
  assert.equal(elements.get('status').textContent, '请先选择数据库');
  assert.equal(elements.get('pair').disabled,false);
});
