import os
import re
import unicodedata
from functools import wraps
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import io
import qrcode
from flask import send_file

import psycopg2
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


db("ALTER TABLE casamento_presentes ADD COLUMN IF NOT EXISTS reservado BOOLEAN NOT NULL DEFAULT FALSE")
db("ALTER TABLE casamento_presentes ADD COLUMN IF NOT EXISTS por VARCHAR(100)")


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
    linhas = db("SELECT id, nome, preco, imagem, reservado, por FROM casamento_presentes ORDER BY reservado, id",
                fetch=True)
    eh_admin = session.get("admin")
    return jsonify([{"id": i, "nome": n, "preco": float(p) if p else None, "imagem": im,
                     "reservado": r, "por": por if eh_admin else None}
                    for i, n, p, im, r, por in linhas])


def numero(texto):
    """Aceita 150, 150.50 ou 1.299,90."""
    t = re.sub(r"[^\d.,]", "", str(texto or ""))
    if "," in t:
        t = t.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", t):
        t = t.replace(".", "")
    try:
        return float(t) or None
    except ValueError:
        return None


@app.post("/produtos")
@admin
def adicionar_produto():
    d = request.get_json(silent=True) or {}
    nome = str(d.get("nome", "")).strip()[:200]
    preco = numero(d.get("preco"))
    imagem = str(d.get("imagem", "")).strip() or None
    if not nome or not preco:
        return jsonify(erro="Preencha o nome e o preço."), 400
    # a coluna "link" existe em bancos já criados, por isso vai vazia
    db("INSERT INTO casamento_presentes (nome, preco, imagem, link) VALUES (%s, %s, %s, '')",
       (nome, preco, imagem))
    return jsonify(ok=True)



@app.post("/produtos/<int:pid>/reservar")
def reservar(pid):
    if not all(os.environ.get(k) for k in (
        "PIX_CHAVE", "PIX_NOME", "PIX_CIDADE"
    )):
        return jsonify(erro="O Pix ainda não foi configurado."), 503

    d = request.get_json(silent=True) or {}
    por = str(d.get("por", "")).strip()[:100]

    if not por:
        return jsonify(erro="Informe seu nome."), 400

    linha = db("""
        UPDATE casamento_presentes
        SET reservado = TRUE, por = %s
        WHERE id = %s AND NOT reservado AND preco > 0
        RETURNING preco
    """, (por, pid), fetch=True)

    if not linha:
        return jsonify(
            erro="Esse presente não está mais disponível."
        ), 409

    try:
        codigo = gerar_pix(linha[0][0])
    except (ValueError, InvalidOperation):
        db("""
            UPDATE casamento_presentes
            SET reservado = FALSE, por = NULL
            WHERE id = %s AND por = %s
        """, (pid, por))

        return jsonify(erro="Não foi possível gerar o PIX."), 500

    return jsonify(codigo=codigo)



@app.post("/produtos/<int:pid>/liberar")
@admin
def liberar(pid):
    db("UPDATE casamento_presentes SET reservado = FALSE, por = NULL WHERE id = %s", (pid,))
    return jsonify(ok=True)


@app.delete("/produtos/<int:pid>")
@admin
def excluir_produto(pid):
    db("DELETE FROM casamento_presentes WHERE id = %s", (pid,))
    return jsonify(ok=True)


@app.get("/backup")
@admin
def baixar_backup():
    p = db("SELECT id, nome, presenca FROM casamento_presencas ORDER BY id", fetch=True)
    g = db("SELECT id, nome, preco, imagem, reservado, por FROM casamento_presentes ORDER BY id", fetch=True)
    resposta = jsonify(
        presencas=[dict(zip(("id", "nome", "presenca"), x)) for x in p],
        presentes=[dict(zip(("id", "nome", "preco", "imagem", "reservado", "por"),
                            (x[0], x[1], float(x[2]) if x[2] else None, *x[3:]))) for x in g])
    resposta.headers["Content-Disposition"] = "attachment; filename=backup-casamento.json"
    return resposta


@app.post("/backup")
@admin
def restaurar_backup():
    """Atualiza os registros de mesmo id e insere os que faltam. Não apaga nada."""
    d = request.get_json(silent=True)
    conn = psycopg2.connect(os.environ["DATABASE_URL"])
    try:
        with conn, conn.cursor() as cur:  # se algo falhar, nada é alterado
            for x in d["presencas"]:
                cur.execute("""INSERT INTO casamento_presencas (id, nome, presenca)
                    VALUES (%(id)s, %(nome)s, %(presenca)s)
                    ON CONFLICT (id) DO UPDATE SET nome = EXCLUDED.nome, presenca = EXCLUDED.presenca""", x)
            for x in d["presentes"]:
                cur.execute("""INSERT INTO casamento_presentes (id, nome, preco, imagem, link, reservado, por)
                    VALUES (%(id)s, %(nome)s, %(preco)s, %(imagem)s, '', %(reservado)s, %(por)s)
                    ON CONFLICT (id) DO UPDATE SET nome = EXCLUDED.nome, preco = EXCLUDED.preco,
                    imagem = EXCLUDED.imagem, reservado = EXCLUDED.reservado, por = EXCLUDED.por""", x)
            for t in ("casamento_presencas", "casamento_presentes"):
                cur.execute(f"SELECT setval(pg_get_serial_sequence('{t}', 'id'), "
                            f"COALESCE((SELECT MAX(id) FROM {t}), 0) + 1, false)")
    except (KeyError, TypeError, psycopg2.Error):
        return jsonify(erro="Arquivo de backup inválido. Nada foi alterado."), 400
    finally:
        conn.close()
    return jsonify(ok=True)


def campo(i, v):
    """Monta um campo TLV usando o tamanho em bytes."""
    v = str(v)
    tamanho = len(v.encode("utf-8"))

    if tamanho > 99:
        raise ValueError(f"Campo {i} excede 99 bytes")

    return f"{i}{tamanho:02d}{v}"


def limpa(texto, limite):
    """Remove acentos e caracteres incompatíveis com o BR Code."""
    texto = unicodedata.normalize("NFD", str(texto))
    texto = texto.encode("ascii", "ignore").decode("ascii")
    texto = re.sub(r"[^A-Za-z0-9 ]", "", texto)
    texto = " ".join(texto.upper().split())

    return texto[:limite]


def crc16(texto):
    """CRC-16/CCITT-FALSE."""
    crc = 0xFFFF

    for b in texto.encode("ascii"):
        crc ^= b << 8

        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF

    return f"{crc:04X}"


def gerar_pix(valor):
    chave, nome, cidade = (
        os.environ[k].strip()
        for k in ("PIX_CHAVE", "PIX_NOME", "PIX_CIDADE")
    )

    if not chave or not nome or not cidade:
        raise ValueError("Configure a chave, o nome e a cidade do PIX.")

    try:
        valor = Decimal(str(valor)).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )
    except (InvalidOperation, ValueError):
        raise ValueError("Valor PIX inválido.")

    if not valor.is_finite() or valor <= 0 or valor > Decimal("100000"):
        raise ValueError("Valor PIX fora do limite permitido.")

    nome = limpa(nome, 25)
    cidade = limpa(cidade, 15)

    if not nome or not cidade:
        raise ValueError("Nome ou cidade do recebedor inválidos.")

    # Dados da conta PIX
    conta_pix = (
        campo("00", "br.gov.bcb.pix")
        + campo("01", chave)
    )

    # Montagem do BR Code estático
    payload = (
        campo("00", "01")
        + campo("01", "11")
        + campo("26", conta_pix)
        + campo("52", "0000")
        + campo("53", "986")
        + campo("54", f"{valor:.2f}")
        + campo("58", "BR")
        + campo("59", nome)
        + campo("60", cidade)
        + campo("62", campo("05", "***"))
        + "6304"
    )

    return payload + crc16(payload)



@app.get("/pix")
def pix():
    if not all(os.environ.get(k) for k in (
        "PIX_CHAVE", "PIX_NOME", "PIX_CIDADE"
    )):
        return jsonify(erro="O Pix ainda não foi configurado."), 503

    valor = request.args.get("valor", "")

    try:
        codigo = gerar_pix(valor)
    except (ValueError, InvalidOperation):
        return jsonify(erro="Informe um valor PIX válido."), 400

    return jsonify(codigo=codigo)
@app.get("/pix/qrcode")
def pix_qrcode():
    valor = request.args.get("valor", "")

    try:
        codigo = gerar_pix(valor)
    except (ValueError, InvalidOperation):
        return jsonify(erro="Valor PIX inválido."), 400

    imagem = qrcode.make(codigo)

    arquivo = io.BytesIO()
    imagem.save(arquivo, format="PNG")
    arquivo.seek(0)

    return send_file(
        arquivo,
        mimetype="image/png",
        download_name="pix-casamento.png"
    )





if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
