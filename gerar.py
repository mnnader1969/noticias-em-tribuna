#!/usr/bin/env python3
"""Notícias em Tribuna: agregador diário de notícias.

Uso:
  python gerar.py              busca as fontes, guarda as notícias do dia e gera o site
  python gerar.py --sem-busca  só gera o site com os dados já guardados

Cada notícia é guardada no dia em que foi publicada (horário de Brasília), em
dados/AAAA-MM-DD.json. Esses arquivos formam o histórico dia a dia e nunca são
apagados. O site é gerado em site/: index.html (hoje), dia/AAAA-MM-DD.html (um
por dia, com navegação para o dia anterior e o seguinte) e arquivo.html.
Só usa a biblioteca padrão do Python.
"""
import html
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
DADOS = RAIZ / "dados"
SITE = RAIZ / "site"
BRT = timezone(timedelta(hours=-3))  # Brasília, sem horário de verão desde 2019
DIAS_PARA_TRAS = 3  # notícias mais antigas que isso não entram (evita reescrever dias antigos)
TAM_RESUMO = 260

MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro"]
SEMANA = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
          "sexta-feira", "sábado", "domingo"]


def config():
    return json.loads((RAIZ / "fontes.json").read_text(encoding="utf-8"))


# ---------------------------------------------------------------- busca

def baixar(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (NoticiasEmTribuna agregador)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def limpar(texto):
    texto = re.sub(r"<[^>]+>", " ", texto or "")
    texto = html.unescape(texto)
    return re.sub(r"\s+", " ", texto).strip()


def resumir(texto):
    texto = limpar(texto)
    if len(texto) <= TAM_RESUMO:
        return texto
    corte = texto[:TAM_RESUMO].rsplit(" ", 1)[0]
    return corte.rstrip(",;:.- ") + "…"


def data_brt(valor):
    try:
        d = parsedate_to_datetime(valor)
    except (TypeError, ValueError):
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(BRT)


def imagem(item):
    for el in item.iter():
        tag = el.tag.split("}")[-1].lower()
        if tag in ("thumbnail", "content") and el.get("url"):
            return el.get("url")
        if tag == "enclosure" and (el.get("type") or "").startswith("image"):
            return el.get("url")
        if tag == "imagem-destaque" and (el.text or "").strip():
            m = re.search(r'src="([^"]+)"', el.text)
            return m.group(1) if m else el.text.strip()
    m = re.search(r'<img[^>]+src="([^"]+)"', item.findtext("description") or "")
    return m.group(1) if m else ""


def classificar(titulo, resumo, cfg):
    texto = f" {titulo} {resumo} ".lower()
    for categoria, palavras in cfg["palavras_chave"].items():
        if any(p in texto for p in palavras):
            return categoria
    return "Brasil"


def ler_feed(conteudo, fonte, cfg):
    raiz = ET.fromstring(conteudo)
    for item in raiz.iter("item"):
        titulo = limpar(item.findtext("title"))
        link = (item.findtext("link") or "").strip()
        quando = data_brt(item.findtext("pubDate"))
        if not titulo or not link or not quando or titulo in cfg["ignorar_titulos"]:
            continue
        resumo = resumir(item.findtext("description"))
        categoria = fonte["categoria"]
        if categoria == "auto":
            categoria = classificar(titulo, resumo, cfg)
        yield {
            "titulo": titulo,
            "link": link,
            "resumo": resumo,
            "fonte": fonte["nome"],
            "categoria": categoria,
            "publicado": quando.isoformat(timespec="minutes"),
            "imagem": imagem(item),
        }


def chave(link):
    return re.sub(r"[?#].*$", "", link).rstrip("/")


def guardar(noticias):
    """Junta as notícias novas ao arquivo do dia de publicação de cada uma."""
    DADOS.mkdir(exist_ok=True)
    limite = (datetime.now(BRT) - timedelta(days=DIAS_PARA_TRAS)).date()
    por_dia = {}
    for n in noticias:
        dia = n["publicado"][:10]
        if datetime.fromisoformat(dia).date() >= limite:
            por_dia.setdefault(dia, []).append(n)
    novas = 0
    for dia, lista in por_dia.items():
        arq = DADOS / f"{dia}.json"
        existentes = json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else []
        vistos = {chave(n["link"]) for n in existentes}
        vistos |= {n["titulo"].lower() for n in existentes}
        for n in lista:
            if chave(n["link"]) in vistos or n["titulo"].lower() in vistos:
                continue
            vistos.add(chave(n["link"]))
            vistos.add(n["titulo"].lower())
            existentes.append(n)
            novas += 1
        existentes.sort(key=lambda n: n["publicado"], reverse=True)
        arq.write_text(json.dumps(existentes, ensure_ascii=False, indent=1), encoding="utf-8")
    return novas


def buscar(cfg):
    todas, erros = [], []
    for fonte in cfg["fontes"]:
        try:
            todas.extend(ler_feed(baixar(fonte["url"]), fonte, cfg))
        except Exception as e:  # uma fonte fora do ar não derruba as outras
            erros.append(f"{fonte['url']}: {e}")
    return todas, erros


# ---------------------------------------------------------------- site

def esc(t):
    return html.escape(t or "", quote=True)


def data_extenso(dia):
    d = datetime.fromisoformat(dia)
    return f"{SEMANA[d.weekday()]}, {d.day} de {MESES[d.month - 1]} de {d.year}"


def data_curta(dia):
    d = datetime.fromisoformat(dia)
    return f"{d.day:02d}/{d.month:02d}/{d.year}"


CSS = """
:root{--tinta:#141414;--suave:#5b5b5b;--linha:#e4e1da;--papel:#faf8f3;--cartao:#fff;--vermelho:#d71920;--amarelo:#f5c400}
@media (prefers-color-scheme:dark){:root{--tinta:#f1efe9;--suave:#a9a6a0;--linha:#34322e;--papel:#161513;--cartao:#1f1e1b}}
*{box-sizing:border-box}
body{margin:0;background:var(--papel);color:var(--tinta);font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
a{color:inherit}
.topo{background:#111;color:#fff;border-bottom:4px solid var(--vermelho)}
.topo .in{max-width:1100px;margin:auto;padding:14px 16px;display:flex;gap:12px;align-items:center;justify-content:space-between;flex-wrap:wrap}
.marca{font:900 22px/1 "Arial Black",Impact,sans-serif;letter-spacing:.5px;text-transform:uppercase;text-decoration:none}
.marca b{background:var(--vermelho);padding:2px 8px;margin-left:4px;transform:skew(-8deg);display:inline-block}
.topo nav a{color:#ddd;text-decoration:none;margin-left:14px;font-size:14px}
.topo nav a:hover{color:var(--amarelo)}
main{max-width:1100px;margin:auto;padding:20px 16px 48px}
.dia{display:flex;align-items:flex-end;justify-content:space-between;gap:12px;flex-wrap:wrap;border-bottom:2px solid var(--tinta);padding-bottom:10px}
.dia h1{margin:0;font:800 28px/1.15 Georgia,"Times New Roman",serif}
.dia p{margin:4px 0 0;color:var(--suave);font-size:14px}
.nav-dias{display:flex;gap:8px;font-size:14px}
.nav-dias a,.nav-dias span{padding:6px 10px;border:1px solid var(--linha);border-radius:6px;text-decoration:none;background:var(--cartao)}
.nav-dias span{opacity:.4}
.filtros{display:flex;gap:8px;flex-wrap:wrap;margin:16px 0 6px}
.filtros button{font:600 13px/1 system-ui,sans-serif;padding:8px 12px;border-radius:999px;border:1px solid var(--linha);background:var(--cartao);color:var(--tinta);cursor:pointer}
.filtros button[aria-pressed=true]{background:var(--vermelho);border-color:var(--vermelho);color:#fff}
.filtros small{opacity:.7;margin-left:4px}
section.cat{margin-top:26px}
section.cat h2{font:800 13px/1 system-ui,sans-serif;text-transform:uppercase;letter-spacing:1px;margin:0 0 12px;display:flex;align-items:center;gap:8px}
section.cat h2::before{content:"";width:14px;height:14px;background:var(--amarelo);display:inline-block;transform:skew(-12deg)}
.grade{display:grid;grid-template-columns:repeat(auto-fill,minmax(290px,1fr));gap:14px}
article{background:var(--cartao);border:1px solid var(--linha);border-radius:10px;overflow:hidden;display:flex;flex-direction:column}
article img{width:100%;aspect-ratio:16/9;object-fit:cover;background:var(--linha)}
article .c{padding:12px 14px 14px;display:flex;flex-direction:column;gap:6px;flex:1}
article .meta{font-size:12px;color:var(--suave)}
article .meta b{color:var(--vermelho);font-weight:700}
article h3{margin:0;font:700 17px/1.3 Georgia,"Times New Roman",serif}
article h3 a{text-decoration:none}
article h3 a:hover{text-decoration:underline}
article p{margin:0;font-size:14px;color:var(--suave)}
article .ler{margin-top:auto;padding-top:6px;font-size:13px;font-weight:700;color:var(--vermelho);text-decoration:none}
.vazio{padding:40px 0;color:var(--suave)}
.arquivo h2{font:800 20px/1.2 Georgia,serif;margin:28px 0 10px;text-transform:capitalize}
.arquivo ul{list-style:none;padding:0;margin:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:8px}
.arquivo li a{display:flex;justify-content:space-between;padding:10px 12px;background:var(--cartao);border:1px solid var(--linha);border-radius:8px;text-decoration:none}
.arquivo li small{color:var(--suave)}
footer{border-top:1px solid var(--linha);color:var(--suave);font-size:13px}
footer .in{max-width:1100px;margin:auto;padding:16px}
@media (max-width:560px){article img{aspect-ratio:2/1}.dia h1{font-size:22px}.topo nav a{margin-left:10px}}
"""

JS = """
const botoes=[...document.querySelectorAll('.filtros button')];
botoes.forEach(b=>b.addEventListener('click',()=>{
  botoes.forEach(x=>x.setAttribute('aria-pressed',x===b));
  const c=b.dataset.cat;
  document.querySelectorAll('section.cat').forEach(s=>{s.hidden=c!=='todas'&&s.dataset.cat!==c});
}));
"""


def pagina(titulo, corpo, prefixo, descricao):
    return f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(titulo)}</title>
<meta name="description" content="{esc(descricao)}">
<style>{CSS}</style>
</head>
<body>
<header class="topo"><div class="in">
<a class="marca" href="{prefixo}index.html" style="color:#fff">Notícias em<b>Tribuna</b></a>
<nav><a href="{prefixo}index.html">Hoje</a><a href="{prefixo}arquivo.html">Dias anteriores</a><a href="https://www.noticiasemtribuna.com.br/" target="_top">Site</a></nav>
</div></header>
<main>{corpo}</main>
<footer><div class="in">Resumos e títulos reproduzidos das fontes indicadas em cada notícia, com link para o texto original.
Conteúdo da Agência Brasil sob licença Creative Commons Atribuição 4.0. Atualizado automaticamente várias vezes ao dia.</div></footer>
<script>{JS}</script>
</body>
</html>
"""


def cartao(n):
    hora = n["publicado"][11:16]
    img = (f'<img src="{esc(n["imagem"])}" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()">'
           if n.get("imagem") else "")
    return f"""<article>{img}<div class="c">
<div class="meta"><b>{esc(n['fonte'])}</b> · {hora}</div>
<h3><a href="{esc(n['link'])}" target="_blank" rel="noopener">{esc(n['titulo'])}</a></h3>
<p>{esc(n['resumo'])}</p>
<a class="ler" href="{esc(n['link'])}" target="_blank" rel="noopener">Ler na fonte →</a>
</div></article>"""


def pagina_dia(dia, noticias, anterior, seguinte, cfg, prefixo, e_hoje):
    por_cat = {c: [] for c in cfg["categorias"]}
    for n in noticias:
        por_cat.setdefault(n["categoria"], []).append(n)
    filtros = ['<button data-cat="todas" aria-pressed="true">Todas<small>' + str(len(noticias)) + '</small></button>']
    secoes = []
    for cat, lista in por_cat.items():
        if not lista:
            continue
        filtros.append(f'<button data-cat="{esc(cat)}" aria-pressed="false">{esc(cat)}<small>{len(lista)}</small></button>')
        secoes.append(f'<section class="cat" data-cat="{esc(cat)}"><h2>{esc(cat)}</h2><div class="grade">'
                      + "".join(cartao(n) for n in lista) + "</div></section>")
    ant = (f'<a href="{prefixo}dia/{anterior}.html">← {data_curta(anterior)}</a>' if anterior else '<span>← anterior</span>')
    seg = (f'<a href="{prefixo}dia/{seguinte}.html">{data_curta(seguinte)} →</a>' if seguinte else '<span>seguinte →</span>')
    rotulo = "Notícias de hoje" if e_hoje else "Notícias do dia"
    corpo = f"""<div class="dia"><div><h1>{rotulo}</h1><p>{data_extenso(dia).capitalize()} · {len(noticias)} notícias</p></div>
<div class="nav-dias">{ant}<a href="{prefixo}arquivo.html">Todos os dias</a>{seg}</div></div>
<div class="filtros">{''.join(filtros)}</div>
{''.join(secoes) or '<p class="vazio">Nenhuma notícia registrada neste dia.</p>'}"""
    return pagina(f"{rotulo} – {data_curta(dia)} | Notícias em Tribuna", corpo, prefixo,
                  f"Resumo das principais notícias de {data_extenso(dia)}, por categoria.")


def pagina_arquivo(dias):
    meses = {}
    for dia, total in dias:
        meses.setdefault(dia[:7], []).append((dia, total))
    blocos = []
    for mes, lista in meses.items():
        a, m = mes.split("-")
        itens = "".join(f'<li><a href="dia/{d}.html"><span>{data_curta(d)} · {SEMANA[datetime.fromisoformat(d).weekday()].split("-")[0]}</span><small>{t} notícias</small></a></li>'
                        for d, t in lista)
        blocos.append(f"<h2>{MESES[int(m) - 1]} de {a}</h2><ul>{itens}</ul>")
    corpo = ('<div class="dia"><div><h1>Dias anteriores</h1><p>Histórico completo, dia a dia, do mais recente ao mais antigo.</p></div></div>'
             f'<div class="arquivo">{"".join(blocos)}</div>')
    return pagina("Dias anteriores | Notícias em Tribuna", corpo, "", "Histórico diário de notícias do Notícias em Tribuna.")


def gerar_site(cfg):
    (SITE / "dia").mkdir(parents=True, exist_ok=True)
    arquivos = sorted(DADOS.glob("*.json"))
    dias = [a.stem for a in arquivos]
    hoje = datetime.now(BRT).date().isoformat()
    for i, arq in enumerate(arquivos):
        noticias = json.loads(arq.read_text(encoding="utf-8"))
        anterior = dias[i - 1] if i > 0 else None
        seguinte = dias[i + 1] if i + 1 < len(dias) else None
        (SITE / "dia" / f"{arq.stem}.html").write_text(
            pagina_dia(arq.stem, noticias, anterior, seguinte, cfg, "../", arq.stem == hoje), encoding="utf-8")
        if i == len(arquivos) - 1:
            (SITE / "index.html").write_text(
                pagina_dia(arq.stem, noticias, anterior, None, cfg, "", arq.stem == hoje), encoding="utf-8")
    contagem = [(a.stem, len(json.loads(a.read_text(encoding="utf-8")))) for a in reversed(arquivos)]
    (SITE / "arquivo.html").write_text(pagina_arquivo(contagem), encoding="utf-8")
    return len(dias)


def main():
    cfg = config()
    if "--sem-busca" not in sys.argv:
        noticias, erros = buscar(cfg)
        novas = guardar(noticias)
        print(f"{len(noticias)} notícias lidas, {novas} novas guardadas")
        for e in erros:
            print("AVISO fonte com erro:", e)
    total = gerar_site(cfg)
    print(f"site gerado com {total} dias de histórico")


if __name__ == "__main__":
    main()
