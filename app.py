import os
import unicodedata
from functools import wraps

import psycopg2
import produto
from flask import Flask, abort, jsonify, redirect, render_template, request, session

app = Flask(__name__)
app.secret_key = os.environ["SECRET_KEY"]
app.config.update(SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_HTTPONLY=True)


def db(sql, params=(), fetch=False):
    conn = psycopg2.connect(os.environ["DATABASE_URL"])
    try:
        with conn, conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall() if fetch else None
    finally:
        conn.close()


db("""CREATE TABLE IF NOT EXISTS casamento_presencas (
    id SERIAL PRIMARY KEY, nome VARCHAR(100) NOT NULL, presenca BOOLEAN NOT NULL)""")


db("""CREATE TABLE IF NOT EXISTS casamento_presentes (
    id SERIAL PRIMARY KEY, nome VARCHAR(200) NOT NULL, preco NUMERIC(10,2),
    imagem TEXT, link TEXT NOT NULL)""")


def admin(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get("admin"):
            abort(401)
        return f(*args, **kwargs)
    return wrapper


@app.get("/")
def convite():
    return render_template("convite.html")


@app.get("/login")
def login():
    return render_template("login.html")


@app.post("/login")
def entrar():
    d = request.get_json(silent=True) or {}
    if d.get("user") == os.environ["ADMIN_USER"] and d.get("pass") == os.environ["ADMIN_PASS"]:
        session["admin"] = True
        return jsonify(ok=True)
    return jsonify(ok=False), 401


@app.get("/sair")
def sair():
    session.clear()
    return redirect("/login")


@app.get("/convidados")
def convidados():
    if not session.get("admin"):
        return redirect("/login")
    return render_template("lista.html")


@app.post("/presencas")
def salvar():
    d = request.get_json(silent=True) or {}
    nome = str(d.get("nome", "")).strip()[:100]
    if not nome or not isinstance(d.get("presenca"), bool):
        return jsonify(ok=False), 400
    db("INSERT INTO casamento_presencas (nome, presenca) VALUES (%s, %s)", (nome, d["presenca"]))
    return jsonify(ok=True)


@app.get("/presencas")
@admin
def listar():
    linhas = db("SELECT id, nome, presenca FROM casamento_presencas ORDER BY nome", fetch=True)
    return jsonify([{"id": i, "nome": n, "presenca": p} for i, n, p in linhas])


@app.delete("/presencas/<int:pid>")
@admin
def excluir(pid):
    db("DELETE FROM casamento_presencas WHERE id = %s", (pid,))
    return jsonify(ok=True)


@app.get("/presentes")
def presentes():
    return render_template("presentes.html")


@app.get("/produtos")
def produtos():
    linhas = db("SELECT id, nome, preco, imagem, link FROM casamento_presentes ORDER BY id", fetch=True)
    return jsonify([{"id": i, "nome": n, "preco": float(p) if p else None, "imagem": im, "link": l}
                    for i, n, p, im, l in linhas])


@app.post("/produtos")
@admin
def adicionar_produto():
    d = request.get_json(silent=True) or {}
    link = str(d.get("link", "")).strip()
    if not link.startswith(("http://", "https://")):
        return jsonify(erro="Cole um link completo, começando com https://"), 400
    try:
        lido = produto.ler(link)
    except Exception:
        lido = {}
    nome = str(d.get("nome") or lido.get("nome") or "").strip()[:200]
    preco = produto.numero(d.get("preco")) or lido.get("preco")
    if not nome:
        return jsonify(erro="A loja não liberou os dados. Preencha nome e preço."), 422
    db("INSERT INTO casamento_presentes (nome, preco, imagem, link) VALUES (%s, %s, %s, %s)",
       (nome, preco, lido.get("imagem"), link))
    return jsonify(ok=True)


@app.delete("/produtos/<int:pid>")
@admin
def excluir_produto(pid):
    db("DELETE FROM casamento_presentes WHERE id = %s", (pid,))
    return jsonify(ok=True)


def campo(i, v):
    return f"{i}{len(v):02d}{v}"


def limpa(texto, n):
    t = unicodedata.normalize("NFD", texto).encode("ascii", "ignore").decode()
    return t.upper()[:n]


def crc16(s):
    c = 0xFFFF
    for b in s.encode():
        c ^= b << 8
        for _ in range(8):
            c = ((c << 1) ^ 0x1021 if c & 0x8000 else c << 1) & 0xFFFF
    return f"{c:04X}"


@app.get("/pix")
def pix():
    chave, nome, cidade = (os.environ.get(k, "") for k in ("PIX_CHAVE", "PIX_NOME", "PIX_CIDADE"))
    valor = request.args.get("valor", type=float)
    if not (chave and nome and cidade):
        return jsonify(erro="O Pix ainda não foi configurado."), 503
    if not valor or not 0 < valor <= 100000:
        return jsonify(erro="Informe um valor válido."), 400
    p = (campo("00", "01") + campo("26", campo("00", "br.gov.bcb.pix") + campo("01", chave))
         + campo("52", "0000") + campo("53", "986") + campo("54", f"{valor:.2f}")
         + campo("58", "BR") + campo("59", limpa(nome, 25)) + campo("60", limpa(cidade, 15))
         + campo("62", campo("05", "***")) + "6304")
    return jsonify(codigo=p + crc16(p))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
