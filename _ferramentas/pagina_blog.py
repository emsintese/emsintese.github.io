"""Cria no blog a página de uma síntese publicada no Instagram."""
import json, pathlib, re, unicodedata

RAIZ = pathlib.Path(__file__).resolve().parent.parent
POSTS = RAIZ / "_posts"
SUBCATEGORIAS = RAIZ / "_data" / "subcategorias.json"

AREAS = {
    "síntese constitucional": "constitucional",
    "síntese administrativa": "administrativo",
    "síntese penal": "penal",
    "síntese processual penal": "processo-penal",
    "síntese militar": "militar",
    "outras sínteses": "outros",
}


def slug(texto):
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:70].strip("-")


def subcategoria(nome, area):
    """Nome da subcategoria como está na lista da área, ou "" se vazia ou desconhecida.
    Nunca impede a publicação: na dúvida, a página sai sem subcategoria."""
    nome = (nome or "").strip()
    if not nome:
        return ""
    try:
        grupos = json.loads(SUBCATEGORIAS.read_text(encoding="utf-8")).get(area, [])
        for item in (i for g in grupos for i in g["itens"]):
            if slug(item) == slug(nome):
                return item
        print(f'::warning::Subcategoria "{nome}" não existe na área "{area}". Página criada sem subcategoria.')
    except Exception as e:
        print(f"::warning::Lista de subcategorias ilegível ({e}). Página criada sem subcategoria.")
    return ""


def criar_pagina(p, data, hora="11:17:00"):
    """p: dict com id, serie, titulo, texto, fonte. data: datetime.date. Devolve o caminho criado."""
    area = AREAS.get(p["serie"].strip().lower(), "outros")
    sub = subcategoria(p.get("subcategoria"), area)
    base = slug(p["titulo"]) or f"sintese-{p['id']}"
    existentes = {f.name[11:-3] for f in POSTS.glob("*.md")}
    nome, n = base, 2
    while nome in existentes:
        nome, n = f"{base}-{n}", n + 1
    destino = POSTS / f"{data.isoformat()}-{nome}.md"
    cab = [
        "---",
        f"title: {json.dumps(p['titulo'], ensure_ascii=False)}",
        f"date: {data.isoformat()} {hora} -0300",
        f"categories: [{area}]",
        *([f"subcategoria: {json.dumps(sub, ensure_ascii=False)}"] if sub else []),
        "tipo: sintese",
        f"id_post: {json.dumps(p['id'])}",
        f"resumo: {json.dumps(p['texto'], ensure_ascii=False)}",
        "fontes:",
        f"  - {json.dumps(p['fonte'], ensure_ascii=False)}",
        # prévia mostrada ao compartilhar o link (WhatsApp, Facebook etc.)
        f"description: {json.dumps(p['texto'], ensure_ascii=False)}",
        f"image: /assets/cards/{p['id']}.jpg",
        "---",
        "",
    ]
    POSTS.mkdir(exist_ok=True)
    destino.write_text("\n".join(cab), encoding="utf-8")
    return destino
