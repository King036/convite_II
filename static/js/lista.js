const busca = document.getElementById('busca');
let convidados = [];

function mostrar() {
  const vao = convidados.filter(c => c.presenca).length;
  document.getElementById('totais').textContent =
    `Vão: ${vao} · Não vão: ${convidados.length - vao} · Total: ${convidados.length}`;
  const itens = convidados
    .filter(c => c.nome.toLowerCase().includes(busca.value.toLowerCase()))
    .map(c => {
      const li = document.createElement('li');
      const texto = document.createElement('span');
      const botao = document.createElement('button');
      texto.textContent = `${c.presenca ? '✅' : '❌'} ${c.nome}`;
      botao.textContent = 'Excluir';
      botao.className = 'btn';
      botao.onclick = async () => {
        if (!confirm(`Excluir ${c.nome}?`)) return;
        await fetch('/presencas/' + c.id, { method: 'DELETE' });
        carregar();
      };
      li.append(texto, botao);
      return li;
    });
  document.getElementById('lista').replaceChildren(...itens);
}

async function carregar() {
  const res = await fetch('/presencas');
  if (res.status === 401) return (location.href = '/login');
  convidados = await res.json();
  mostrar();
}

busca.addEventListener('input', mostrar);
carregar();
