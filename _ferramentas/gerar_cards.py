"""Gera cards 1080x1350 (Instagram 4:5) a partir de posts.csv.
Uso: python gerar_cards.py posts.csv saida/
"""
import csv, sys, html, pathlib
from playwright.sync_api import sync_playwright

HANDLE = "@emsintesejur"
TEMAS = {
 "classico": ("--bg:#F4F1EA;--fg:#1C232B;--ac:#6E1E1E;--ouro:#A8843F;--line:#1C232B33;--muted:#3A434D", ""),
 "marinho": ("--bg:#14213D;--fg:#F4F1EA;--ac:#C9A96E;--ouro:#C9A96E;--line:#F4F1EA40;--muted:#D5D2CA", ""),
 "vinho": ("--bg:#5C1A1B;--fg:#F4F1EA;--ac:#E8D9B5;--ouro:#C9A96E;--line:#F4F1EA40;--muted:#E2D6D0", ""),
 "marinho_vermelho": ("--bg:#FFFFFF;--fg:#14213D;--ac:#8B1E1E;--ouro:#A8843F;--line:#14213D33;--muted:#3A4660",
   ".faixa{{position:absolute;left:0;top:0;bottom:0;width:28px;background:#14213D}}"),
 "editorial": ("--bg:#FFFFFF;--fg:#14213D;--ac:#14213D;--ouro:#A8843F;--line:#14213D33;--muted:#3A4660",
   ".faixa{{position:absolute;left:0;right:0;top:0;height:250px;background:#14213D}} .marca{{color:#F4F1EA}} .selo{{color:#F4F1EA!important;border-color:#F4F1EA!important}} .meio{{margin-top:90px}}"),
}

# Logotipo do blog (mesmos desenhos de _includes/logo.html e pena.html), nas cores do card.
LIVRO = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="8 38 104 74" overflow="visible" aria-hidden="true"><defs><linearGradient id="livro-f" gradientUnits="userSpaceOnUse" x1="10" y1="0" x2="97" y2="0"><stop offset="0" style="stop-color:var(--fg)" stop-opacity="1"/><stop offset="0.45" style="stop-color:var(--fg)" stop-opacity="0.85"/><stop offset="1" style="stop-color:var(--fg)" stop-opacity="0"/></linearGradient><linearGradient id="livro-l" gradientUnits="userSpaceOnUse" x1="20" y1="0" x2="52" y2="0"><stop offset="0" style="stop-color:var(--fg)" stop-opacity="0.9"/><stop offset="1" style="stop-color:var(--fg)" stop-opacity="0.55"/></linearGradient></defs><g fill="none" stroke-linecap="round" stroke-linejoin="round"><path d="M60 52 C48 43 30 41 12 44 V100 C30 97 48 99 60 108 C72 99 90 97 108 100 V44 C90 41 72 43 60 52 V108" stroke="url(#livro-f)" stroke-width="4"/><path d="M23 58 C32 57.5 41 59 49 62 M23 70 C32 69.5 41 71 49 74 M23 82 C32 81.5 41 83 49 86" stroke="url(#livro-l)" stroke-width="3"/></g></svg>'''
PENA = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="-20 -106 40 108" overflow="visible" aria-hidden="true"><defs><linearGradient id="pena-f" gradientUnits="userSpaceOnUse" x1="0" y1="-20" x2="0" y2="-104"><stop offset="0" style="stop-color:var(--ouro)" stop-opacity="1"/><stop offset="0.45" style="stop-color:var(--ouro)" stop-opacity="0.97"/><stop offset="1" style="stop-color:var(--ouro)" stop-opacity="0.2"/></linearGradient><mask id="pena-c" maskUnits="userSpaceOnUse" x="-30" y="-120" width="60" height="130"><rect x="-30" y="-120" width="60" height="130" fill="#fff"/><path d="M0 -24 C-1 -48 1 -70 6 -92 M-17 -50 L-3 -41 M17.5 -60 L4 -50" fill="none" stroke="#000" stroke-width="2.3"/></mask></defs><g fill="url(#pena-f)" mask="url(#pena-c)"><path d="M0 0 L-2.6 -11 L-1.5 -30 L1.5 -30 L2.6 -11 Z"/><path d="M0 -27 C-9 -31 -15 -42 -15 -56 C-15 -76 -6 -92 8 -104 C15 -88 17 -70 14 -54 C12 -42 7 -32 0 -27 Z"/></g></svg>'''

TEMPLATE = """<!DOCTYPE html><html><head><meta charset="utf-8"><link href="https://fonts.googleapis.com/css2?family=Crimson+Text:wght@400;600;700&family=Inter:wght@400;600&display=block" rel="stylesheet"><style>
:root{{{vars}}}
{extra}
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:1080px;height:1350px;background:var(--bg);color:var(--fg);
  font-family:'Inter',sans-serif;}}
.card{{position:absolute;inset:0;padding:96px 96px 88px;display:flex;flex-direction:column}}
.top{{display:flex;justify-content:space-between;align-items:center}}
.marca{{display:flex;align-items:center;font-family:'Crimson Text',serif;font-size:46px;line-height:1;white-space:nowrap}} .marca svg{{display:block;width:100%}} .livro{{width:104px;margin-right:-5px}} .pena{{position:absolute;left:50%;bottom:.4em;width:.5em;margin-left:-.2em;transform:rotate(13deg);transform-origin:50% 100%}} .marca .em{{font-weight:400;color:var(--ouro);margin-right:.2em}} .marca .s{{font-weight:600}} .marca .p{{position:relative;color:var(--ac);font-weight:600}}
.nome{{position:relative;padding-bottom:12px}} .nome::after{{content:"";position:absolute;left:8%;right:0;bottom:0;height:3px;border-radius:3px;background:linear-gradient(90deg,transparent,var(--ouro));opacity:.8}}
.selo{{font-size:20px;letter-spacing:.22em;text-transform:uppercase;color:var(--ac);
  border:2px solid var(--ac);padding:10px 18px;font-weight:600}}
.meio{{flex:1;display:flex;flex-direction:column;justify-content:center;overflow:hidden;padding:40px 0}}
.regua{{height:3px;background:var(--ac);width:120px;margin-bottom:40px}}
.titulo{{font-family:'Crimson Text',serif;font-weight:700;font-size:70px;line-height:1.08}}
.corpo{{margin-top:44px}}
.texto{{font-family:'Crimson Text',serif;font-size:46px;line-height:1.38}}
.rodape{{border-top:1.5px solid var(--line);padding-top:28px;display:flex;
  justify-content:space-between;align-items:flex-end;gap:40px}}
.fonte{{font-size:22px;line-height:1.45;color:var(--muted);max-width:700px}}
.fonte b{{display:block;font-size:16px;letter-spacing:.2em;color:var(--ac);margin-bottom:6px}}
.handle{{font-size:22px;font-weight:600;white-space:nowrap}} .handle .n{{color:var(--ac);margin-right:18px}} .sem-titulo .titulo,.sem-titulo .regua{{display:none}}
</style></head><body><div class="faixa"></div><div class="card">
<div class="top"><div class="marca"><div class="livro">{livro}</div><div class="nome"><span class="em">em</span><span class="s">sín·te·se</span><span class="p">.<span class="pena">{pena}</span></span></div></div><div class="selo">{serie}</div></div>
<div class="meio {classe}" id="m"><div class="regua"></div>
<div class="titulo">{titulo}</div>
<div class="corpo"><p class="texto" id="t">{texto}</p></div></div>
<div class="rodape"><div class="fonte"><b>{rotulo}</b>{fonte}</div><div class="handle">{contador}{handle}</div></div>
</div>
<script>
window.fit=function(){{const m=document.getElementById('m'),t=document.getElementById('t');let s=56;t.style.fontSize=s+'px';
while(m.scrollHeight>m.clientHeight&&s>26){{s-=1;t.style.fontSize=s+'px'}}}};fit();
</script></body></html>"""

def render(cards, tema="marinho_vermelho"):
    """cards: lista de (dict com serie/titulo/texto/fonte, caminho_saida)."""
    vars_, extra = TEMAS[tema]
    extra = extra.replace("{{", "{").replace("}}", "}")
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1080, "height": 1350})
        for r, destino in cards:
            r = dict(r)
            artigo = (r.get("serie") or "").strip().lower() == "artigo"
            if artigo:
                r["serie"] = "Artigo"
                if not r.get("rotulo"):
                    r["fonte"] = "Texto completo em emsintese.github.io"
            rotulo = r.get("rotulo") or ("LEIA NO BLOG" if artigo else "FONTE")
            contador = f'<span class="n">{html.escape(r["contador"])}</span>' if r.get("contador") else ""
            pg.set_content(TEMPLATE.format(livro=LIVRO, pena=PENA, handle=HANDLE, vars=vars_, extra=extra, rotulo=rotulo, contador=contador,
                classe="sem-titulo" if r.get("continuacao") else "",
                **{k: html.escape((r.get(k) or "").strip()) for k in ("serie", "titulo", "texto", "fonte")}),
                wait_until="networkidle")
            pg.evaluate("document.fonts.ready.then(() => fit())")
            pg.wait_for_timeout(200)
            pg.screenshot(path=str(destino), type="jpeg" if str(destino).endswith(".jpg") else "png", **({"quality": 95} if str(destino).endswith(".jpg") else {}))
            print("card:", destino)
        b.close()

SEPARADOR = "||"  # na coluna Texto, separa as lâminas de um carrossel
MAX_LAMINAS = 10


def laminas(p):
    """Divide um post em lâminas. Sem "||" no texto, devolve um card só (comportamento normal).
    Com "||": a 1ª lâmina leva título e o primeiro trecho; as seguintes, só o texto;
    a fonte (ou "Leia no blog", no artigo) fica na última; as anteriores pedem para arrastar."""
    partes = [t.strip() for t in (p.get("texto") or "").split(SEPARADOR) if t.strip()]
    if len(partes) <= 1:
        return [dict(p, texto=partes[0] if partes else "")]
    if len(partes) > MAX_LAMINAS:
        raise ValueError(f"Post {p.get('id')}: {len(partes)} lâminas; o limite é {MAX_LAMINAS}.")
    total, saida = len(partes), []
    for i, trecho in enumerate(partes, 1):
        l = dict(p, texto=trecho, contador=f"{i}/{total}", continuacao=i > 1)
        if i < total:
            l["rotulo"], l["fonte"] = "CONTINUA", "Arraste para o lado →"
        saida.append(l)
    return saida


def texto_corrido(p):
    """Texto sem os separadores, para legenda e blog."""
    return " ".join(t.strip() for t in (p.get("texto") or "").split(SEPARADOR) if t.strip())


def main(csv_path, out_dir, tema="marinho_vermelho"):
    out = pathlib.Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    with open(csv_path, encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["status"].strip() == "pronto"]
    itens = []
    for r in rows:
        ls = laminas(r)
        itens += [(l, out / (f"card-{r['id']}.png" if len(ls) == 1 else f"card-{r['id']}-{i}.png")) for i, l in enumerate(ls, 1)]
    render(itens, tema)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "marinho_vermelho")
