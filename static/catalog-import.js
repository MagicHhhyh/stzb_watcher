(() => {
  const $ = (id) => document.getElementById(id);
  let preview = null;
  let revision = 0;
  let busy = false;
  const labels = {name:'名称', country_name:'阵营', hero_type:'兵种', quality_name:'星级',
    cost:'统率值', hit_range:'有效距离', attack_base:'初始攻击', defence_base:'初始防御', intel_base:'初始谋略',
    speed_base:'初始速度', destroy_base:'初始攻城', description:'介绍 / 描述', brief_description:'简述',
    skill_type:'战法类型', skill_quality_level:'战法品质', target_description:'目标', probability_max:'展示发动率'};
  function display(key, value) {
    if (value === '') return '未配置';
    if (key.endsWith('_base')) return String(Number(value) / 100);
    if (key === 'cost') return String(Number(value) / 10);
    if (key === 'hero_type') return ({1:'弓',2:'步',3:'骑'})[value] || value;
    if (key === 'skill_type') return ({1:'被动',2:'指挥',3:'主动',4:'追击'})[value] || value;
    if (key === 'probability_max') return `${value}%`;
    return value;
  }
  function status(message, error = false) { $('status').textContent = message; $('status').dataset.error = String(error); }
  function updateButtons() {
    $('preview-button').disabled = busy;
    $('save-button').disabled = busy || !preview || (preview.exists && !$('overwrite').checked);
  }
  async function request(endpoint, body) {
    const headers = {'Content-Type':'application/json'};
    if ($('token').value) headers['X-STZB-Token'] = $('token').value;
    const response = await fetch(endpoint, {method:'POST', headers, body:JSON.stringify(body)});
    const value = await response.json();
    if (!response.ok || !value.ok) throw new Error(value.error || `HTTP ${response.status}`);
    return value;
  }
  function render(value) {
    $('preview').hidden = false;
    $('record-name').textContent = `${value.kind === 'heroes' ? '武将' : '战法'}：${value.name}（${value.id}）`;
    $('portrait').src = value.imageUrl;
    $('original').href = value.sourceUrl;
    $('fields').replaceChildren();
    for (const [key, field] of Object.entries(value.fields)) {
      if (['country','quality','icon_hero_id'].includes(key)) continue;
      if (key === 'brief_description' && field === value.fields.description) continue;
      const term = document.createElement('dt'), detail = document.createElement('dd');
      term.textContent = labels[key] || key;
      const change = value.changes[key];
      detail.textContent = change && value.exists ? `${display(key, change.before)} → ${display(key, field)}` : display(key, field);
      $('fields').append(term, detail);
    }
    for (const [label, valueText] of Object.entries(value.details)) {
      const term = document.createElement('dt'), detail = document.createElement('dd');
      term.textContent = label; detail.textContent = Array.isArray(valueText) ? valueText.join('、') : valueText;
      $('fields').append(term, detail);
    }
    $('warnings').replaceChildren();
    for (const warning of value.warnings) { const item = document.createElement('li'); item.textContent = warning; $('warnings').append(item); }
    $('overwrite-label').hidden = !value.exists;
    $('overwrite').checked = false;
    $('save-button').textContent = value.exists ? '确认更新配置' : '加入配置';
  }
  $('source-url').addEventListener('input', () => { revision += 1; preview = null; $('preview').hidden = true; updateButtons(); });
  $('overwrite').addEventListener('change', updateButtons);
  $('import-form').addEventListener('submit', async (event) => {
    event.preventDefault();
    if (busy) return;
    const owner = ++revision;
    busy = true; preview = null; updateButtons(); status('正在读取官网资料…');
    try {
      const value = await request('/api/catalog/import/preview', {url:$('source-url').value.trim()});
      if (owner !== revision) return;
      preview = value; render(value); status(value.exists ? '该 ID 已存在，请核对下面的变更。' : '解析完成，请核对资料后加入配置。');
    } catch (error) { if (owner === revision) status(error.message, true); }
    finally { busy = false; updateButtons(); }
  });
  $('save-button').addEventListener('click', async () => {
    if (busy || !preview || (preview.exists && !$('overwrite').checked)) return;
    const owner = revision;
    const value = preview;
    busy = true; updateButtons(); status('正在保存配置和图片…');
    try {
      const result = await request('/api/catalog/import', {url:value.sourceUrl, sourceSha256:value.sourceSha256, overwrite:$('overwrite').checked});
      if (owner !== revision) return;
      $('portrait').src = result.imageLocalUrl;
      status(`${result.name}已${result.action === 'created' ? '加入' : '更新'}，名称识别和资料库已刷新。`);
      preview = null;
    } catch (error) { if (owner === revision) status(error.message, true); }
    finally { busy = false; updateButtons(); }
  });
})();
