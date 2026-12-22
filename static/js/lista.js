const $ = id => document.getElementById(id);
let convidados = [];
let filtro = 'todos';

function criar(tag, classe, texto) {
  const el = document.createElement(tag);
  el.className = classe;
  el.textContent = texto;
  return el;
}

function mostrar() {
  const vao = convidados.filter(c => c.presenca).length;
  $('vao').textContent = vao;
  $('nao').textContent = convidados.length - vao;
  $('total').textContent = convidados.length;

  const visiveis = convidados.filter(c =>
    c.nome.toLowerCase().includes($('busca').value.toLowerCase()) &&
    (filtro === 'todos' || c.presenca === (filtro === 'vao')));

  $('lista').replaceChildren(...visiveis.map(c => {
    const li = criar('li', c.presenca ? 'sim' : 'nao', '');
    const nome = criar('span', 'nome', c.nome);
    nome.append(criar('small', '', c.presenca ? 'Confirmado' : 'Não vai'));
    const botao = criar('button', 'excluir', '✕');
    botao.setAttribute('aria-label', 'Excluir ' + c.nome);
    botao.onclick = async () => {
      if (!confirm(`Excluir ${c.nome}?`)) return;
      await fetch('/presencas/' + c.id, { method: 'DELETE' });
      carregar();
    };
    li.append(criar('span', 'avatar', c.nome.charAt(0).toUpperCase()), nome, botao);
    return li;
  }));
  $('vazio').hidden = visiveis.length > 0;
}

async function carregar() {
  const res = await fetch('/presencas');
  if (res.status === 401) return (location.href = '/login');
  convidados = await res.json();
  mostrar();
}

document.querySelectorAll('[data-f]').forEach(botao => {
  botao.onclick = () => {
    filtro = botao.dataset.f;
    document.querySelectorAll('[data-f]').forEach(b => b.setAttribute('aria-pressed', b === botao));
    mostrar();
  };
});
$('busca').addEventListener('input', mostrar);
carregar();
