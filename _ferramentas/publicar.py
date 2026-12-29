"""Publica no Instagram o próximo post "pronto" da planilha.

Variáveis de ambiente (segredos do GitHub):
  SHEET_CSV_URL  link CSV da planilha publicada na web
  IG_TOKEN       token de acesso do Instagram
  IG_USER_ID     (opcional) ID da conta; se ausente, é descoberto pelo token
  MODO           "teste" (só gera o card) ou "publicar"
"""
import csv, io, json, os, pathlib, shutil, subprocess, sys, time, urllib.parse, urllib.request
from datetime import datetime, timezone, timedelta

from gerar_cards import render, laminas, texto_corrido
from pagina_blog import criar_pagina

RAIZ = pathlib.Path(__file__).resolve().parent.parent
CARDS = RAIZ / "assets" / "cards"
REGISTRO = pathlib.Path(__file__).resolve().parent / "publicados.txt"
SITE = "https://emsintese.github.io"
API = "https://graph.facebook.com/v26.0"  # API do Instagram com login unificado
HOJE = datetime.now(timezone(timedelta(hours=-3))).date()

COLUNAS = {"ID": "id", "Status": "status", "Série": "serie", "Título": "titulo", "Texto": "texto",
           "Fonte": "fonte", "Legenda": "legenda", "Link do blog": "link", "Data de publicação": "data",
           "Subcategoria": "subcategoria"}


def baixar(url):
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read().decode("utf-8")


def api(metodo, caminho, **params):
    dados = urllib.parse.urlencode(params).encode()
    url = f"{API}/{caminho}"
    if metodo == "GET":
        req = urllib.request.Request(url + "?" + dados.decode())
    else:
        req = urllib.request.Request(url, data=dados, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        sys.exit(f"Erro da API do Instagram ({e.code}): {e.read().decode()}")


def ler_planilha():
    linhas = list(csv.DictReader(io.StringIO(baixar(os.environ["SHEET_CSV_URL"]))))
    return [{COLUNAS[k]: (v or "").strip() for k, v in l.items() if k in COLUNAS} for l in linhas]


MAX_POR_DIA = 5  # trava de segurança contra excesso de posts num só dia


def data_de(texto):
    try:
        return datetime.strptime(texto, "%d/%m/%Y").date() if texto else None
    except ValueError:
        return None


def escolher(prontos):
    """Regra da fila:
    1. Posts com data igual ou anterior a hoje saem todos no mesmo dia (até MAX_POR_DIA).
    2. Se não houver nenhum com data para hoje, sai o próximo post sem data.
    3. Posts com data futura esperam o dia deles."""
    agendados = [p for p in prontos if data_de(p.get("data")) and data_de(p["data"]) <= HOJE]
    if agendados:
        return agendados[:MAX_POR_DIA]
    sem_data = [p for p in prontos if not data_de(p.get("data"))]
    return sem_data[:1]


def eh_artigo(p):
    return (p.get("serie") or "").strip().lower() == "artigo"


def legenda(p):
    p = dict(p, texto=texto_corrido(p))
    if p.get("legenda"):
        return p["legenda"]
    if eh_artigo(p):
        return "\n\n".join([f"Artigo: {p['titulo']}", f"Em síntese: {p['texto']}", "Texto completo no blog (link na bio)."])
    partes = [p["titulo"], p["texto"], f"Fonte: {p['fonte']}"]
    if p.get("link"):
        partes.append("Texto completo no blog (link na bio).")
    return "\n\n".join(partes)


def git(*args):
    subprocess.run(["git", "-C", str(RAIZ), *args], check=True)


def disponivel(url, minutos):
    fim = time.time() + minutos * 60
    while time.time() < fim:
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                if r.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(20)
    return False


def url_publica(nome):
    """Prefere o endereço do blog; se o site demorar a atualizar, usa o endereço bruto do GitHub."""
    site = f"{SITE}/assets/cards/{nome}.jpg"
    if disponivel(site, 4):
        return site
    bruto = f"https://raw.githubusercontent.com/emsintese/emsintese.github.io/main/assets/cards/{nome}.jpg"
    if disponivel(bruto, 2):
        return bruto
    sys.exit("A imagem não ficou disponível a tempo.")


def id_da_conta(token):
    contas = api("GET", "me/assigned_instagram_accounts", fields="id,username", access_token=token).get("data", [])
    for c in contas:
        if c.get("username") == "emsintesejur":
            return c["id"]
    if contas:
        return contas[0]["id"]
    sys.exit("Nenhuma conta do Instagram vinculada a este token.")


def main():
    modo = os.environ.get("MODO", "teste")
    if not os.environ.get("SHEET_CSV_URL"):
        print("Segredo SHEET_CSV_URL ainda não configurado. Nada a fazer.")
        return
    if modo == "publicar" and not os.environ.get("IG_TOKEN"):
        print("Segredo IG_TOKEN ainda não configurado. Nada a fazer.")
        return
    feitos = set(REGISTRO.read_text().split()) if REGISTRO.exists() else set()
    prontos = [p for p in ler_planilha()
               if p.get("status") == "pronto" and p.get("id") and p["id"] not in feitos]
    alvos = escolher(prontos)
    if not alvos:
        print("Nada para publicar hoje.")
        return
    print("Hoje:", ", ".join(p["id"] for p in alvos))
    CARDS.mkdir(parents=True, exist_ok=True)

    if modo != "publicar":
        for p in alvos:
            gerar_imagens(p)
            print(f"\nPost {p['id']}: {p['titulo']}\nLegenda:\n{legenda(p)}")
        if os.environ.get("IG_TOKEN"):
            print("Token OK. ID da conta do Instagram:", os.environ.get("IG_USER_ID") or id_da_conta(os.environ["IG_TOKEN"]))
        print("Modo teste: cards gerados, nada foi publicado.")
        return

    token = os.environ["IG_TOKEN"]
    uid = os.environ.get("IG_USER_ID") or id_da_conta(token)
    for p in alvos:
        publicar_um(p, token, uid)


def gerar_imagens(p):
    """Gera o card (ou as lâminas do carrossel). Devolve os nomes, sem extensão.
    No carrossel, a 1ª lâmina também é salva como ID.jpg, que é a imagem usada no blog."""
    ls = laminas(p)
    if len(ls) == 1:
        render([(ls[0], CARDS / f"{p['id']}.jpg")])
        return [p["id"]]
    nomes = [f"{p['id']}-{i}" for i in range(1, len(ls) + 1)]
    render([(l, CARDS / f"{n}.jpg") for l, n in zip(ls, nomes)])
    shutil.copyfile(CARDS / f"{nomes[0]}.jpg", CARDS / f"{p['id']}.jpg")
    return nomes


def aguardar(cont, token):
    for _ in range(30):
        st = api("GET", cont, fields="status_code", access_token=token).get("status_code")
        if st == "FINISHED":
            return
        if st in ("ERROR", "EXPIRED"):
            sys.exit(f"O Instagram recusou a mídia (status {st}).")
        time.sleep(10)
    sys.exit("O Instagram não terminou de processar a mídia a tempo.")


def publicar_um(p, token, uid):
    print(f"\nPost {p['id']}: {p['titulo']}")
    nomes = gerar_imagens(p)
    git("add", str(CARDS))
    git("commit", "-m", f"Card {p['id']}")
    git("push")
    urls = [url_publica(n) for n in nomes]
    print("Imagens:", *urls, sep="\n  ")

    if len(urls) == 1:
        cont = api("POST", f"{uid}/media", image_url=urls[0], caption=legenda(p), access_token=token)["id"]
    else:  # carrossel: um contêiner por lâmina, depois o contêiner do carrossel
        filhos = []
        for u in urls:
            c = api("POST", f"{uid}/media", image_url=u, is_carousel_item="true", access_token=token)["id"]
            aguardar(c, token)
            filhos.append(c)
        cont = api("POST", f"{uid}/media", media_type="CAROUSEL", children=",".join(filhos),
                   caption=legenda(p), access_token=token)["id"]
    aguardar(cont, token)
    post = api("POST", f"{uid}/media_publish", creation_id=cont, access_token=token)
    print("Publicado no Instagram:", post.get("id"))

    with REGISTRO.open("a") as f:
        f.write(p["id"] + "\n")
    arquivos = [str(REGISTRO)]
    if not eh_artigo(p):  # o artigo já está no blog; a síntese ganha página própria
        pagina = criar_pagina(dict(p, texto=texto_corrido(p)), HOJE)
        print("Página no blog:", pagina.name)
        arquivos.append(str(pagina))
    git("add", *arquivos)
    git("commit", "-m", f"Registra publicação do post {p['id']} e cria a página no blog")
    git("push")


if __name__ == "__main__":
    main()
