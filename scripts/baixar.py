#!/usr/bin/env python3
"""Baixa um vídeo de um link do Google Drive (ou de um link direto .mp4/.mov) para uma pasta.

Uso: baixar.py <link> <pasta-destino>    → imprime o caminho do arquivo baixado na última linha

Aceita:
  https://drive.google.com/file/d/<ID>/view?usp=sharing
  https://drive.google.com/open?id=<ID>   ·   https://drive.google.com/uc?id=<ID>
  https://drive.usercontent.google.com/download?id=<ID>
  qualquer link direto para .mp4 / .mov / .m4v / .webm
O arquivo do Drive precisa estar compartilhado como "Qualquer pessoa com o link".
Pastas do Drive não são aceitas: mande o link do arquivo.
"""
import html, os, re, sys, urllib.error, urllib.parse, urllib.request
from http.cookiejar import CookieJar

UA = "Mozilla/5.0 (X11; Linux x86_64) variantes/1.0"
EXTS = (".mp4", ".mov", ".m4v", ".webm", ".mkv")


def id_drive(link):
    for pad in (r"/file/d/([\w-]{20,})", r"[?&]id=([\w-]{20,})", r"/d/([\w-]{20,})"):
        m = re.search(pad, link)
        if m:
            return m.group(1)
    return None


def abrir(opener, url):
    try:
        return opener.open(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 404):
            sys.exit(f"O link respondeu {e.code}: o arquivo não existe ou não está compartilhado. No Drive, use "
                     "Compartilhar → Acesso geral → \"Qualquer pessoa com o link\" e mande o link de novo.")
        sys.exit(f"Falha no download (HTTP {e.code}). Tente de novo em instantes.")
    except urllib.error.URLError as e:
        sys.exit(f"Sem conexão com o link: {e.reason}")


def nome_do_header(resp, padrao):
    cd = resp.headers.get("Content-Disposition") or ""
    m = re.search(r"filename\*=UTF-8''([^;]+)", cd) or re.search(r'filename="?([^";]+)"?', cd)
    nome = urllib.parse.unquote(m.group(1)) if m else padrao
    nome = re.sub(r"[^\w.\- ]", "_", os.path.basename(nome)).strip() or padrao
    return nome


def salvar(resp, destino):
    total = int(resp.headers.get("Content-Length") or 0); lido = 0; passo = 0
    with open(destino + ".parcial", "wb") as f:
        while True:
            b = resp.read(1 << 20)
            if not b:
                break
            f.write(b); lido += len(b)
            if lido >= passo:
                print(f"  {lido/1e6:.0f} MB" + (f" de {total/1e6:.0f} MB" if total else ""), flush=True)
                passo += 25_000_000
    os.replace(destino + ".parcial", destino)
    return lido


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    link, pasta = sys.argv[1].strip(), sys.argv[2]
    os.makedirs(pasta, exist_ok=True)
    if "drive.google.com/drive/folders" in link:
        sys.exit("Isso é uma PASTA do Drive. Abra o vídeo dentro dela e mande o link do arquivo.")
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
    fid = id_drive(link) if ("google.com" in link) else None

    if fid:
        url = f"https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t"
        resp = abrir(opener, url)
        tipo = resp.headers.get("Content-Type", "")
        if "text/html" in tipo:
            pagina = resp.read().decode("utf-8", "ignore")
            form = re.search(r'<form[^>]+action="([^"]+)"(.*?)</form>', pagina, re.S)
            if form:  # aviso de "arquivo grande, sem verificação de vírus"
                campos = dict(re.findall(r'name="([^"]+)"\s+value="([^"]*)"', form.group(2)))
                url = html.unescape(form.group(1)) + "?" + urllib.parse.urlencode(campos)
                resp = abrir(opener, url)
                tipo = resp.headers.get("Content-Type", "")
            if "text/html" in tipo:
                sys.exit("O Drive não liberou o download. Confira se o arquivo está compartilhado como "
                         "\"Qualquer pessoa com o link\" (Compartilhar → Acesso geral) e mande o link de novo.")
        nome = nome_do_header(resp, f"drive-{fid}.mp4")
    else:
        if not link.lower().startswith(("http://", "https://")):
            sys.exit("Não parece um link. Para arquivo no computador, passe o caminho direto para preparar.py.")
        resp = abrir(opener, link)
        if "text/html" in resp.headers.get("Content-Type", ""):
            sys.exit("O link abre uma página, não um vídeo. Mande um link direto do arquivo ou do Google Drive.")
        nome = nome_do_header(resp, os.path.basename(urllib.parse.urlparse(link).path) or "video.mp4")

    if not nome.lower().endswith(EXTS):
        nome += ".mp4"
    destino = os.path.join(pasta, nome)
    print(f"baixando {nome}…", flush=True)
    n = salvar(resp, destino)
    if n < 10_000:
        os.remove(destino)
        sys.exit("O download veio vazio. Confira o compartilhamento do arquivo.")
    print(destino)


if __name__ == "__main__":
    main()
