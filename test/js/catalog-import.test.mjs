import assert from 'node:assert/strict';
import fs from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const source = fs.readFileSync(new URL('../../static/catalog-import.js', import.meta.url), 'utf8');
class Element {
  constructor() { this.value = ''; this.checked = false; this.disabled = false; this.hidden = true; this.dataset = {}; this.handlers = {}; this.children = []; }
  addEventListener(name, handler) { this.handlers[name] = handler; }
  replaceChildren(...children) { this.children = children; }
  append(...children) { this.children.push(...children); }
  async emit(name) { return this.handlers[name]?.({preventDefault() {}}); }
}
function fixture(replies) {
  const elements = new Map();
  const get = (id) => { if (!elements.has(id)) elements.set(id, new Element()); return elements.get(id); };
  const requests = [];
  vm.runInNewContext(source, {document: {getElementById: get, createElement: () => new Element()}, fetch: async (endpoint, options) => {
    requests.push({endpoint, body: JSON.parse(options.body), headers: options.headers});
    const value = await replies.shift();
    return {ok: true, json: async () => value};
  }});
  get('source-url').value = 'https://stzb.163.com/herolist/100841.html';
  return {get, requests};
}
const preview = (exists = false) => ({ok:true, kind:'heroes', id:100841, name:'刘秀', exists,
  sourceUrl:'https://stzb.163.com/herolist/100841.html', imageUrl:'https://g0.gph.netease.com/card.jpg', sourceSha256:'a'.repeat(64),
  fields:{name:'刘秀', cost:'35', attack_base:'8900', hero_type:'3'}, details:{基础战法:'光武中兴'}, changes:{}, warnings:['资料展示，暂不模拟']});
const imported = {ok:true, action:'created', name:'刘秀', imageLocalUrl:'/static/catalog-images/heroes/100841.jpg'};

test('preview displays human units and import submits the exact reviewed source hash', async () => {
  const {get, requests} = fixture([preview(), imported]);
  await get('import-form').emit('submit');
  assert.equal(get('save-button').disabled, false);
  const values = get('fields').children.map((e) => e.textContent);
  assert.ok(values.includes('3.5'));
  assert.ok(values.includes('89'));
  assert.ok(values.includes('骑'));
  assert.ok(values.includes('光武中兴'));
  await get('save-button').emit('click');
  assert.equal(requests[1].body.sourceSha256, 'a'.repeat(64));
  assert.equal(requests[1].body.overwrite, false);
  assert.equal(get('portrait').src, imported.imageLocalUrl);
  assert.equal(get('save-button').disabled, true);
});
test('existing records require an explicit overwrite checkbox', async () => {
  const {get, requests} = fixture([preview(true), imported]);
  await get('import-form').emit('submit');
  assert.equal(get('save-button').disabled, true);
  await get('save-button').emit('click');
  assert.equal(requests.length, 1);
  get('overwrite').checked = true;
  await get('overwrite').emit('change');
  await get('save-button').emit('click');
  assert.equal(requests[1].body.overwrite, true);
});
test('an edited URL invalidates an in-flight preview and cannot be imported accidentally', async () => {
  let resolve;
  const pending = new Promise((done) => { resolve = done; });
  const {get, requests} = fixture([pending]);
  const job = get('import-form').emit('submit');
  get('source-url').value = 'https://stzb.163.com/jinenglist/200301.html';
  await get('source-url').emit('input');
  resolve(preview());
  await job;
  assert.equal(get('preview').hidden, true);
  assert.equal(get('save-button').disabled, true);
  await get('save-button').emit('click');
  assert.equal(requests.length, 1);
});
