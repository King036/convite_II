const $ = id => document.getElementById(id);
if (new URLSearchParams(location.search).has('confirmado')) $('titulo').textContent = 'Obrigado por confirmar!';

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
    botao.textContent = 'Presentear';
    botao.onclick = () => {
      $('item').textContent = p.nome;
      $('valor').value = p.preco || '';
      $('pix').hidden = true;
      $('pagar').scrollIntoView();
      if (p.preco) $('gerar').click();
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
