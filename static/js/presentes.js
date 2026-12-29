
const $ = id => document.getElementById(id);

if (new URLSearchParams(location.search).has('confirmado')) {
  $('titulo').textContent = 'Obrigado por confirmar!';
}

// Gera o QR Code e disponibiliza o download em PNG
function gerarImagemQR(codigo) {
  const qr = $('qr');
  qr.innerHTML = '';

  if (!window.QRCode) {
    $('status-pix').textContent = 'Não foi possível carregar o gerador de QR Code.';
    return;
  }

  new QRCode(qr, {
    text: codigo,
    width: 300,
    height: 300,
    colorDark: '#000000',
    colorLight: '#ffffff',
    correctLevel: QRCode.CorrectLevel.M
  });

  setTimeout(() => {
    const canvas = qr.querySelector('canvas');
    const imagem = qr.querySelector('img');

    const png = canvas
      ? canvas.toDataURL('image/png')
      : imagem?.src;

    if (!png) return;

    $('baixar-qr').href = png;
    $('baixar-qr').hidden = false;
  }, 100);
}

function exibir(pedido) {
  $('item').textContent = pedido.item;
  $('valor').value = pedido.valor;
  $('codigo').value = pedido.codigo;
  $('pix').hidden = false;

  gerarImagemQR(pedido.codigo);

  $('status-pix').textContent =
    'Presente reservado. Confira o nome do recebedor no aplicativo do banco.';

  $('pagar').scrollIntoView({ behavior: 'smooth' });
}

async function carregar() {
  try {
    const resposta = await fetch('/produtos');
    const lista = await resposta.json();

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
      preco.textContent = p.preco
        ? p.preco.toLocaleString('pt-BR', {
            style: 'currency',
            currency: 'BRL'
          })
        : 'Valor livre';

      const botao = document.createElement('button');
      botao.className = 'btn verde';
      botao.textContent = p.reservado ? 'Indisponível' : 'Presentear';
      botao.disabled = p.reservado || !p.preco;

      botao.onclick = async () => {
        const por = (
          sessionStorage.getItem('nome') ||
          prompt('Qual é o seu nome?') ||
          ''
        ).trim();

        if (!por || !confirm(`Reservar "${p.nome}" e gerar o Pix?`)) return;

        botao.disabled = true;

        try {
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

          const pedido = {
            item: p.nome,
            valor: p.preco,
            codigo: data.codigo
          };

          localStorage.setItem('meu-pix', JSON.stringify(pedido));
          exibir(pedido);
          carregar();

        } catch {
          alert('Erro ao reservar o presente.');
          botao.disabled = false;
        }
      };

      card.append(nome, preco, botao);
      return card;
    }));

  } catch {
    $('produtos').textContent = 'Erro ao carregar os presentes.';
  }
}

carregar();

$('valor').addEventListener('input', () => {
  $('pix').hidden = true;
});

$('gerar').addEventListener('click', async () => {
  $('pix').hidden = true;

  try {
    const res = await fetch(
      '/pix?valor=' + encodeURIComponent($('valor').value)
    );

    const data = await res.json();

    if (!res.ok) {
      $('status-pix').textContent = data.erro;
      return;
    }

    $('codigo').value = data.codigo;
    $('pix').hidden = false;

    gerarImagemQR(data.codigo);

    $('status-pix').textContent =
      'Confira o nome e o valor antes de confirmar o pagamento.';

  } catch {
    $('status-pix').textContent = 'Erro ao gerar o Pix.';
  }
});

$('copiar').addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText($('codigo').value);
    $('status-pix').textContent = 'Código PIX copiado com sucesso!';
  } catch {
    $('codigo').select();
    document.execCommand('copy');
    $('status-pix').textContent = 'Código selecionado para copiar.';
  }
});

const salvo = localStorage.getItem('meu-pix');

if (salvo) {
  try {
    exibir(JSON.parse(salvo));
  } catch {
    localStorage.removeItem('meu-pix');
  }
}

