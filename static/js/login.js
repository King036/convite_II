document.getElementById('form').addEventListener('submit', async e => {
  e.preventDefault();
  const res = await fetch('/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      user: document.getElementById('user').value.trim(),
      pass: document.getElementById('pass').value
    })
  });
  if (res.ok) location.href = '/convidados';
  else document.getElementById('status').textContent = 'Usuário ou senha incorretos.';
});
