const $ = id => document.getElementById(id);
const festa = new Date('2027-04-17T15:40:00-03:00');

function contagem() {
  const falta = Math.max(0, festa - new Date());
  const d = Math.floor(falta / 86400000);
  const h = Math.floor(falta / 3600000) % 24;
  const m = Math.floor(falta / 60000) % 60;
  $('contagem').textContent = `Faltam ${d} dias, ${h} h e ${m} min`;
}
contagem();
setInterval(contagem, 30000);

document.querySelectorAll('[data-presenca]').forEach(botao => {
  botao.addEventListener('click', async () => {
    const nome = $('nome').value.trim();
    if (!nome) return ($('status').textContent = 'Digite seu nome.');
    botao.disabled = true;
    try {
      const res = await fetch('/presencas', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ nome, presenca: botao.dataset.presenca === 'true' })
      });
      if (!res.ok) throw new Error();
      $('status').textContent = 'Resposta registrada. Obrigado!';
      $('nome').value = '';
    } catch {
      $('status').textContent = 'Não foi possível salvar. Tente novamente.';
    }
    botao.disabled = false;
  });
});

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
