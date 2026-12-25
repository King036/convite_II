async function listarProdutos() {
  const lista = await (await fetch('/produtos')).json();
  document.getElementById('meus-produtos').replaceChildren(...lista.map(p => {
    const li = document.createElement('li');
    const nome = document.createElement('span');
    nome.className = 'nome';
    nome.textContent = p.nome + (p.preco ? ` · R$ ${p.preco.toFixed(2).replace('.', ',')}` : '');
    const botao = document.createElement('button');
    botao.className = 'excluir';
    botao.textContent = '✕';
    botao.setAttribute('aria-label', 'Excluir ' + p.nome);
    botao.onclick = async () => {
      if (!confirm(`Excluir ${p.nome}?`)) return;
      await fetch('/produtos/' + p.id, { method: 'DELETE' });
      listarProdutos();
    };
    li.append(nome, botao);
    return li;
  }));
}

document.getElementById('novo').addEventListener('submit', async e => {
  e.preventDefault();
  const status = document.getElementById('status-produto');
  status.textContent = 'Buscando o produto...';
  const res = await fetch('/produtos', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      link: document.getElementById('link').value,
      nome: document.getElementById('nome-produto').value,
      preco: document.getElementById('preco-produto').value
    })
  });
  const data = await res.json();
  status.textContent = res.ok ? 'Presente adicionado.' : data.erro;
  if (res.ok) {
    e.target.reset();
    listarProdutos();
  }
});
listarProdutos();
