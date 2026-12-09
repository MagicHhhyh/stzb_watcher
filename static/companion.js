(() => {
  const button = document.getElementById('pair');
  button.addEventListener('click', async () => {
    button.disabled = true;
    const status = document.getElementById('status');
    document.getElementById('code').textContent = '';
    status.textContent = '正在生成配对码…';
    try {
      const headers = {'Content-Type':'application/json'};
      const token = document.getElementById('token').value;
      if (token) headers['X-STZB-Token'] = token;
      const response = await fetch('/api/companion/pairing', {method:'POST', headers, body:'{}'});
      const result = await response.json();
      if (!response.ok || !result.ok) throw new Error(result.error || '配对失败');
      document.getElementById('code').textContent = result.code;
      const port = location.port || (location.protocol === 'https:' ? '443' : '80');
      status.textContent = `共享数据库：${result.database}\n电脑地址：${result.addresses.map(ip => `${location.protocol}//${ip}:${port}`).join(' 或 ') || '请查看电脑的局域网 IP'}\n有效期：5 分钟`;
    } catch (error) { status.textContent = error.message; }
    finally { button.disabled = false; }
  });
})();
