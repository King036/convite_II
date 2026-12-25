"""Lê nome, foto e preço a partir do link de um produto."""
import ipaddress
import re
import socket
import urllib.request
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse


def validar(url):
    u = urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise ValueError("link inválido")
    for info in socket.getaddrinfo(u.hostname, None):
        if not ipaddress.ip_address(info[4][0]).is_global:
            raise ValueError("endereço não permitido")


class Redirecionar(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validar(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class Metas(HTMLParser):
    def __init__(self):
        super().__init__()
        self.m = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        chave = a.get("property") or a.get("name") or a.get("itemprop")
        if tag == "meta" and chave and a.get("content"):
            self.m.setdefault(chave, a["content"])


def numero(texto):
    t = re.sub(r"[^\d.,]", "", str(texto or ""))
    if "," in t:
        t = t.replace(".", "").replace(",", ".")
    try:
        return float(t) or None
    except ValueError:
        return None


def nome_do_link(url):
    partes = [s for s in urlparse(url).path.split("/") if s.count("-") >= 2]
    if not partes:
        return None
    nome = max(partes, key=len).rsplit(".", 1)[0]
    nome = re.sub(r"(?i)\bMLB-?\d+-?|[-_]*_JM.*$", "", nome)
    return " ".join(nome.replace("-", " ").split()).capitalize() or None


def ler(url):
    validar(url)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "pt-BR"})
    with urllib.request.build_opener(Redirecionar).open(req, timeout=10) as r:
        html = r.read(2_000_000).decode("utf-8", "ignore")
    p = Metas()
    p.feed(html)
    m = p.m
    achado = re.search(r'"price"\s*:\s*"?([\d.,]+)', html)
    preco = m.get("product:price:amount") or m.get("og:price:amount") or m.get("price") or (achado and achado[1])
    imagem = m.get("og:image")
    return {"nome": m.get("og:title"), "preco": numero(preco),
            "imagem": urljoin(url, imagem) if imagem else None}
