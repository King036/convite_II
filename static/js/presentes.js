const $ = id => document.getElementById(id);
if (new URLSearchParams(location.search).has('confirmado')) $('titulo').textContent = 'Obrigado por confirmar!';

function exibir(pedido) {
  $('item').textContent = pedido.item;
  $('valor').value = pedido.valor;
  $('codigo').value = pedido.codigo;
  $('pix').hidden = false;
  $('qr').innerHTML = '';
  if (window.QRCode) new QRCode($('qr'), { text: pedido.codigo, width: 200, height: 200 });
  $('status-pix').textContent = 'Presente reservado. Faça o Pix e confira o nome do recebedor.';
  $('pagar').scrollIntoView();
}

async function carregar() {
  const lista = await (await fetch('/produtos')).json();
  $('produtos').replaceChildren(...lista.map(p => {
    const card = document.createElement('article');
    card.className = 'cartao';
    if (p.imagem) {
      const img = document.createElement('img');
      img.src = p.imagem;
      img.alt = '';
      card.append(img);
    }
    const nome = document.createElement('h3');
    nome.textContent = p.nome;
    const preco = document.createElement('p');
    preco.textContent = p.preco ? p.preco.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' }) : 'Valor livre';
    const link = document.createElement('a');
    link.className = 'btn';
    link.textContent = 'Ver produto';
    link.href = p.link;
    link.target = '_blank';
    link.rel = 'noopener';
    const botao = document.createElement('button');
    botao.className = 'btn verde';
    botao.textContent = p.reservado ? 'Indisponível' : 'Presentear';
    botao.disabled = p.reservado || !p.preco;
    botao.onclick = async () => {
      const por = (sessionStorage.getItem('nome') || prompt('Qual é o seu nome?') || '').trim();
      if (!por || !confirm(`Reservar "${p.nome}" e gerar o Pix?`)) return;
      botao.disabled = true;
      const res = await fetch(`/produtos/${p.id}/reservar`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ por })
      });
      const data = await res.json();
      if (!res.ok) {
        alert(data.erro);
        return carregar();
      }
      const pedido = { item: p.nome, valor: p.preco, codigo: data.codigo };
      localStorage.setItem('meu-pix', JSON.stringify(pedido));
      exibir(pedido);
      carregar();
    };
    card.append(nome, preco, link, botao);
    return card;
  }));
}
carregar();

$('valor').addEventListener('input', () => ($('pix').hidden = true));

$('gerar').addEventListener('click', async () => {
  $('pix').hidden = true;
  try {
    const res = await fetch('/pix?valor=' + encodeURIComponent($('valor').value));
    const data = await res.json();
    if (!res.ok) return ($('status-pix').textContent = data.erro);
    $('codigo').value = data.codigo;
    $('pix').hidden = false;
    $('status-pix').textContent = 'Confira o nome do recebedor no app do banco.';
    $('qr').innerHTML = '';
    if (window.QRCode) new QRCode($('qr'), { text: data.codigo, width: 200, height: 200 });
  } catch {
    $('status-pix').textContent = 'Erro ao gerar o Pix.';
  }
});

$('copiar').addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText($('codigo').value);
    $('status-pix').textContent = 'Código copiado.';
  } catch {
    $('codigo').select();
  }
});

const salvo = localStorage.getItem('meu-pix');
if (salvo) exibir(JSON.parse(salvo));
