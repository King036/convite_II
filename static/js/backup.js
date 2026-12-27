document.getElementById('arquivo').addEventListener('change', async e => {
  const arquivo = e.target.files[0];
  if (!arquivo || !confirm('Atualizar o banco com este arquivo?')) return (e.target.value = '');
  const status = document.getElementById('status-backup');
  try {
    const res = await fetch('/backup', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: await arquivo.text()
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.erro);
    location.reload();
  } catch (erro) {
    status.textContent = erro.message || 'Não foi possível atualizar.';
    e.target.value = '';
  }
});
