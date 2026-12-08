#!/usr/bin/env python3
"""Gera N variantes de UM vídeo, aplicando só os níveis escolhidos (1, 2, 3).

Uso: gerar.py <pasta-do-projeto> [--so V03,V07] [--replanejar] [--so-plano]

Lê   <projeto>/entrada/plano.json      (escrito pelo Claude a partir das respostas da pessoa; ver referencia/plano-exemplo.json)
     <projeto>/trabalho/base.mkv       (criado por preparar.py)
Grava <projeto>/trabalho/plano-final.json   o sorteio dos ajustes (reaproveitado nas próximas rodadas)
      <projeto>/variantes/<slug>-Vxx.mp4    as variantes (1080x1920, H.264, AAC, −14 LUFS, sem metadados)
      <projeto>/capas/<slug>-Vxx.jpg        um quadro com o gancho, para capa/miniatura
      <projeto>/relatorio/                  RELATORIO.md, plano.csv, legendas-post.txt, folha.jpg

Níveis
  1 · leves     velocidade, zoom, cor, granulação, nitidez, 25 fps, tom de voz, EQ de áudio, corte do início
  2 · médios    espelhar, moldura com fundo desfocado, zoom em cortes (punch), filtro quente/frio, barra de progresso
  3 · fortes    gancho na tela (texto diferente por variante), micro-legenda de contexto, abertura alternativa
                (cold open), versão curta — vêm do plano.json, não são sorteados
"""
import argparse, csv, hashlib, json, os, random, shutil, subprocess, sys, tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from comum import sonda, rodar, audio_final, hashes, distancia_mediana  # noqa: E402

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

FONTE = os.path.join(AQUI, "..", "assets", "fonts", "PlusJakartaSans.ttf")
ZONAS = {  # R7 da casa
    "anuncio": {"x": (65, 1015), "y": (270, 1248), "botoes": None},
    "reels": {"x": (90, 990), "y": (220, 1520), "botoes": (940, 1150)},
}
L1 = ["velocidade", "zoom", "cor", "granulacao", "nitidez", "fps25", "tom", "eq_audio", "corte_inicio"]
L2 = ["espelhar", "moldura", "punch", "filtro_cor", "barra_progresso"]
ESTILOS = ["branco", "preto", "amarelo", "contorno"]


# ---------------------------------------------------------------- sorteio
def params(nome, rng, ctx):
    if nome == "velocidade": return {"fator": rng.choice([1.02, 1.03, 1.04, 1.05, 1.06])}
    if nome == "zoom": return {"fator": rng.choice([1.03, 1.04, 1.05, 1.06, 1.07, 1.08])}
    if nome == "cor": return {"brilho": round(rng.uniform(-0.03, 0.03), 3), "contraste": round(rng.uniform(1.0, 1.06), 3),
                              "saturacao": round(rng.uniform(0.95, 1.08), 3)}
    if nome == "granulacao": return {"forca": rng.choice([3, 4, 5, 6])}
    if nome == "nitidez": return {"forca": rng.choice([0.3, 0.4, 0.5, 0.6])}
    if nome == "fps25": return {"fps": 25}
    if nome == "tom": return {"fator": rng.choice([0.985, 0.99, 1.01, 1.015])}
    if nome == "eq_audio": return {"tipo": rng.choice(["graves", "agudos", "medios"])}
    if nome == "corte_inicio": return {"segundos": round(rng.uniform(0.1, ctx["corte_max"]), 2)}
    if nome == "espelhar": return {}
    if nome == "moldura": return {"escala": rng.choice([0.86, 0.88, 0.9, 0.92])}
    if nome == "punch": return {"zoom": rng.choice([1.08, 1.1, 1.12, 1.14]), "periodo": rng.choice([2.5, 3.0, 3.5, 4.0])}
    if nome == "filtro_cor": return {"tipo": rng.choice(["quente", "frio"])}
    if nome == "barra_progresso": return {"altura": 10}
    raise KeyError(nome)


def sortear(plano, ctx):
    niveis = set(plano.get("niveis", [2]))
    n = int(plano.get("n", 10))
    rng = random.Random(plano.get("semente", 1))
    pool1 = [x for x in L1 if not (x == "corte_inicio" and ctx["corte_max"] < 0.12)]
    pool2 = [x for x in L2 if not (x == "espelhar" and plano.get("texto_queimado"))]
    k1 = (4 if niveis == {1} else 3) if 1 in niveis else 0
    so2 = niveis == {2}
    uso = {x: 0 for x in pool1 + pool2}
    vistos, saida = set(), []

    def escolher(pool, k):
        ordem = sorted(pool, key=lambda x: (uso[x], rng.random()))
        return sorted(ordem[:k])

    for i in range(n):
        k2 = (3 if so2 else (2 if i % 2 == 0 else 3)) if 2 in niveis else 0
        for _ in range(60):
            a = escolher(pool1, k1) if k1 else []
            b = escolher(pool2, min(k2, len(pool2))) if k2 else []
            if (tuple(a), tuple(b)) not in vistos:
                break
            rng.shuffle(pool1); rng.shuffle(pool2)
            a = rng.sample(pool1, k1) if k1 else []
            b = rng.sample(pool2, min(k2, len(pool2))) if k2 else []
            if (tuple(sorted(a)), tuple(sorted(b))) not in vistos:
                a, b = sorted(a), sorted(b)
                break
        vistos.add((tuple(a), tuple(b)))
        for x in a + b:
            uso[x] += 1
        v3 = (plano.get("variantes") or [{}] * n)[i] if 3 in niveis else {}
        saida.append({
            "id": f"V{i+1:02d}",
            "nivel1": {x: params(x, rng, ctx) for x in a},
            "nivel2": {x: params(x, rng, ctx) for x in b},
            "nivel3": {k: v3.get(k) for k in ("gancho", "contexto", "abertura", "fim", "angulo") if v3.get(k)},
            "estilo_gancho": ESTILOS[i % len(ESTILOS)],
            "legenda_post": ((plano.get("variantes") or [{}] * n)[i] or {}).get("legenda_post", ""),
        })
    return saida


# ---------------------------------------------------------------- texto em PNG
def _fonte(px):
    f = ImageFont.truetype(FONTE, px)
    try:
        f.set_variation_by_name("ExtraBold")
    except Exception:
        pass
    return f


def _tokens(texto):
    """'Até *R$ 3 mil* por laudo' -> [('Até', False), ('R$', True), ('3', True), ('mil', True), ('por', False), ...]"""
    out, ligado = [], False
    for w in texto.split():
        palavra, dest = "", False
        for ch in w:
            if ch == "*":
                ligado = not ligado
                continue
            palavra += ch
            dest = dest or ligado
        if palavra:
            out.append((palavra, dest))
    return out


def caixa_texto(texto, px, maxw, estilo, destaque):
    f = _fonte(px)
    esp = f.getlength(" ")
    padx, pady = int(px * 0.5), int(px * 0.28)
    linhas, atual = [], []
    for tok in _tokens(texto):
        teste = atual + [tok]
        if atual and sum(f.getlength(t) for t, _ in teste) + esp * (len(teste) - 1) + 2 * padx > maxw:
            linhas.append(atual); atual = [tok]
        else:
            atual = teste
    if atual:
        linhas.append(atual)
    larg = [sum(f.getlength(t) for t, _ in l) + esp * (len(l) - 1) for l in linhas]
    if max(larg) + 2 * padx > maxw:
        return None
    asc, desc = f.getmetrics()
    lh = asc + desc + 2 * pady
    gap = int(px * 0.08) if estilo != "contorno" else 0
    W = int(max(larg) + 2 * padx + 8); H = int(len(linhas) * lh + (len(linhas) - 1) * gap + 8)
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    fundo = {"branco": (255, 255, 255, 255), "preto": (17, 17, 17, 235), "amarelo": (255, 212, 0, 255)}.get(estilo)
    cor = {"branco": (17, 17, 17), "preto": (255, 255, 255), "amarelo": (17, 17, 17), "contorno": (255, 255, 255)}[estilo]
    cor_d = destaque if estilo in ("preto", "contorno") else ((200, 30, 45) if estilo == "branco" else cor)
    y = 4
    for l, lw in zip(linhas, larg):
        x0 = (W - lw) / 2
        if fundo:
            d.rounded_rectangle([x0 - padx, y, x0 + lw + padx, y + lh], radius=int(px * 0.3), fill=fundo)
        x = x0
        for t, dest in l:
            kw = {"stroke_width": max(3, px // 12), "stroke_fill": (0, 0, 0)} if estilo == "contorno" else {}
            d.text((x, y + pady), t, font=f, fill=cor_d if dest else cor, **kw)
            x += f.getlength(t) + esp
        y += lh + gap
    return img


def hex_rgb(h):
    h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


# ---------------------------------------------------------------- geometria / onde cabe texto
def rosto_saida(rosto, v):
    """Topo/queixo do rosto no quadro final, considerando zoom, punch e moldura."""
    if not rosto:
        return None
    z0 = v["nivel1"].get("zoom", {}).get("fator", 1.0)
    zs = [z0]
    if "punch" in v["nivel2"]:
        zs.append(z0 * v["nivel2"]["punch"]["zoom"])
    cy = (rosto["topo"] + rosto["queixo"]) / 2
    topo, queixo = 1e9, -1e9
    for z in zs:
        y0 = min(max(0, cy - 1920 / z / 2), 1920 - 1920 / z)
        topo = min(topo, (rosto["topo"] - y0) * z); queixo = max(queixo, (rosto["queixo"] - y0) * z)
    s = v["nivel2"].get("moldura", {}).get("escala", 1.0)
    return {"topo": 960 + (topo - 960) * s, "queixo": 960 + (queixo - 960) * s}


def regioes(perfil, rf):
    z = ZONAS[perfil]; Y0, Y1 = z["y"]; m = 30
    if rf:
        cima = (Y0, min(Y1, rf["topo"] - m)); baixo = (max(Y0, rf["queixo"] + m), Y1)
    else:
        cima = (Y0, Y0 + 520); baixo = (Y1 - 320, Y1)

    def largura(r):
        x0, x1 = z["x"]; w = x1 - x0 - 30
        if z["botoes"] and r[1] > z["botoes"][1]:
            w = min(w, 2 * (z["botoes"][0] - 540) - 30)
        return w
    return [{"nome": "cima", "y": cima, "h": cima[1] - cima[0], "w": largura(cima)},
            {"nome": "baixo", "y": baixo, "h": baixo[1] - baixo[0], "w": largura(baixo)}]


def posicionar(v, plano, rosto, pasta_tmp):
    """Gera os PNGs do gancho e do contexto e escolhe onde ficam. Devolve overlays e avisos."""
    perfil = plano.get("perfil", "anuncio")
    destaque = hex_rgb(plano.get("cor_destaque", "#FFD400"))
    rf = rosto_saida(rosto, v)
    regs = regioes(perfil, rf)
    ov, avisos = {}, []
    Y1 = ZONAS[perfil]["y"][1]
    g = v["nivel3"].get("gancho"); c = v["nivel3"].get("contexto")
    rot = caixa_texto(c, 34, 700, "preto", destaque) if c else None
    ordem = sorted(regs, key=lambda r: (r["nome"] != "cima" or r["h"] < 170, -r["h"]))
    escolha = None
    if g:
        for r in ordem:
            outra_cabe = rot is None or any(o is not r and o["h"] >= rot.height for o in regs)
            reserva = 0 if outra_cabe else rot.height + 16
            for px in range(78, 47, -4):
                img = caixa_texto(g, px, r["w"], v["estilo_gancho"], destaque)
                if img and img.height <= r["h"] - reserva:
                    escolha = (r, img, px); break
            if escolha: break
        if not escolha:  # sem espaço para os dois: prioriza o gancho
            for r in ordem:
                for px in range(78, 43, -4):
                    img = caixa_texto(g, px, r["w"], v["estilo_gancho"], destaque)
                    if img and img.height <= r["h"]:
                        escolha = (r, img, px); break
                if escolha: break
        if not escolha:
            r = max(regs, key=lambda r: r["h"]); px = 44
            img = caixa_texto(g, px, r["w"], v["estilo_gancho"], destaque) or caixa_texto(g, px, 950, v["estilo_gancho"], destaque)
            escolha = (r, img, px)
        r, img, px = escolha
        y = max(r["y"][0], ZONAS[perfil]["y"][0])
        if y + img.height > Y1:
            avisos.append(f"gancho passa {int(y + img.height - Y1)}px da zona segura (encurte o texto)")
        if px < 52:
            avisos.append(f"gancho ficou com fonte pequena ({px}px): pouco espaço fora do rosto; encurte o texto")
        p = os.path.join(pasta_tmp, f"{v['id']}-gancho.png"); img.save(p)
        ov["gancho"] = {"png": p, "x": int(540 - img.width / 2), "y": int(y), "h": img.height, "px": px, "regiao": r["nome"]}
    if rot:
        usada = (escolha[0]["nome"], ov["gancho"]["y"] + ov["gancho"]["h"]) if g else None
        y = None
        for r in regs:
            if usada and r["nome"] == usada[0]: continue
            if r["h"] >= rot.height:
                y = r["y"][1] - rot.height if r["nome"] == "baixo" else r["y"][0]; break
        if y is None and usada:
            r = next(r for r in regs if r["nome"] == usada[0])
            if r["y"][1] - usada[1] >= rot.height + 16:
                y = usada[1] + 16
        if y is None and not usada:
            r = max(regs, key=lambda r: r["h"])
            if r["h"] >= rot.height: y = r["y"][0]
        if y is not None:
            p = os.path.join(pasta_tmp, f"{v['id']}-contexto.png"); rot.save(p)
            ov["contexto"] = {"png": p, "x": int(540 - rot.width / 2), "y": int(y)}
        else:
            avisos.append("micro-legenda de contexto não coube fora do rosto: não foi aplicada")
    return ov, avisos


# ---------------------------------------------------------------- render
def renderizar(v, plano, base, D, rosto, tmp, saida_mkv):
    n1, n2, n3 = v["nivel1"], v["nivel2"], v["nivel3"]
    ini = n1.get("corte_inicio", {}).get("segundos", 0.0)
    fim = min(float(n3.get("fim") or D), D)
    segs = []
    if n3.get("abertura"):
        a, b = map(float, n3["abertura"]); segs.append((a, min(b, D)))
    segs.append((ini, fim))
    s = n1.get("velocidade", {}).get("fator", 1.0)
    Dv = sum(b - a for a, b in segs) / s

    ov, avisos = posicionar(v, plano, rosto, tmp)
    G = min(float(plano.get("duracao_gancho", 3.0)), Dv)

    ins = ["-i", base]; idx = 1
    fc = []
    k = len(segs)
    fc.append(f"[0:v]split={k}" + "".join(f"[vs{i}]" for i in range(k)))
    fc.append(f"[0:a]asplit={k}" + "".join(f"[as{i}]" for i in range(k)))
    for i, (a, b) in enumerate(segs):
        fc.append(f"[vs{i}]trim=start={a:.3f}:end={b:.3f},setpts=PTS-STARTPTS[v{i}]")
        fc.append(f"[as{i}]atrim=start={a:.3f}:end={b:.3f},asetpts=PTS-STARTPTS[a{i}]")
    fc.append("".join(f"[v{i}][a{i}]" for i in range(k)) + f"concat=n={k}:v=1:a=1[vc][ac]")

    vf = []
    if s != 1.0: vf.append(f"setpts=PTS/{s}")
    vf.append("fps=30")
    z0 = n1.get("zoom", {}).get("fator", 1.0)
    if z0 > 1.0 or "punch" in n2:
        if "punch" in n2:
            P, Zp = n2["punch"]["periodo"], n2["punch"]["zoom"]
            zexpr = f"{z0}*if(mod(floor(in/{int(P*30)}),2),{Zp},1)"
        else:
            zexpr = f"{z0}"
        cx = rosto["cx"] if rosto else 540
        cy = (rosto["topo"] + rosto["queixo"]) / 2 if rosto else 960
        vf.append(f"zoompan=z='{zexpr}':x='max(0,min(iw-iw/zoom,{cx}-iw/zoom/2))':"
                  f"y='max(0,min(ih-ih/zoom,{cy}-ih/zoom/2))':d=1:s=1080x1920:fps=30")
    if "espelhar" in n2: vf.append("hflip")
    fc.append(f"[vc]{','.join(vf)}[vg]")
    cur = "vg"
    if "moldura" in n2:
        e = n2["moldura"]["escala"]; w = int(1080 * e) // 2 * 2; h = int(1920 * e) // 2 * 2
        fc.append(f"[{cur}]split[mf][mb];[mb]scale=270:480,gblur=sigma=12,scale=1080:1920,eq=brightness=-0.12[mbg];[mf]scale={w}:{h}[mfg];"
                  f"[mbg][mfg]overlay=(W-w)/2:(H-h)/2[vm]")
        cur = "vm"
    cor = []
    if "cor" in n1:
        c = n1["cor"]; cor.append(f"eq=brightness={c['brilho']}:contrast={c['contraste']}:saturation={c['saturacao']}")
    if "filtro_cor" in n2:
        cor.append("colorbalance=rm=0.04:bm=-0.04" if n2["filtro_cor"]["tipo"] == "quente" else "colorbalance=rm=-0.04:bm=0.04")
    if "nitidez" in n1: cor.append(f"unsharp=5:5:{n1['nitidez']['forca']}")
    if "granulacao" in n1: cor.append(f"noise=alls={n1['granulacao']['forca']}:allf=u")
    if cor:
        fc.append(f"[{cur}]{','.join(cor)}[vcor]"); cur = "vcor"
    if "gancho" in ov:
        o = ov["gancho"]
        ins += ["-loop", "1", "-framerate", "30", "-t", f"{G:.3f}", "-i", o["png"]]
        fc.append(f"[{idx}:v]format=rgba,fade=t=in:st=0:d=0.12:alpha=1,fade=t=out:st={max(0, G-0.3):.3f}:d=0.3:alpha=1[hk]")
        fc.append(f"[{cur}][hk]overlay=x={o['x']}:y={o['y']}:eof_action=pass[vh]"); cur = "vh"; idx += 1
    if "contexto" in ov:
        o = ov["contexto"]
        ins += ["-loop", "1", "-framerate", "30", "-t", f"{Dv:.3f}", "-i", o["png"]]
        fc.append(f"[{cur}][{idx}:v]overlay=x={o['x']}:y={o['y']}:eof_action=pass[vx]"); cur = "vx"; idx += 1
    if "barra_progresso" in n2:
        corb = plano.get("cor_destaque", "#FFD400").lstrip("#")
        fc.append(f"color=c=0x{corb}:s=1080x{n2['barra_progresso']['altura']}:r=30:d={Dv:.3f}[bar]")
        fc.append(f"[{cur}][bar]overlay=x='-w+w*t/{Dv:.3f}':y=0:eof_action=pass[vb]"); cur = "vb"
    fim_v = ["format=yuv420p"]
    if "fps25" in n1: fim_v.insert(0, "fps=25")
    fc.append(f"[{cur}]{','.join(fim_v)}[vout]")

    af = []
    if s != 1.0: af.append(f"atempo={s}")
    if "tom" in n1:
        p = n1["tom"]["fator"]; af.append(f"asetrate={int(48000*p)},aresample=48000,atempo={1/p:.5f}")
    if "eq_audio" in n1:
        af.append({"graves": "equalizer=f=120:t=q:w=1:g=2.5", "agudos": "equalizer=f=6000:t=q:w=1:g=2.5",
                   "medios": "equalizer=f=400:t=q:w=1:g=-2.5"}[n1["eq_audio"]["tipo"]])
    af.append("aresample=48000")
    fc.append(f"[ac]{','.join(af)}[aout]")

    cmd = ["ffmpeg", "-v", "error", "-y"] + ins + ["-filter_complex", ";".join(fc), "-map", "[vout]", "-map", "[aout]",
           "-t", f"{Dv:.3f}", "-c:v", "libx264", "-preset", plano.get("preset", "veryfast"), "-crf", "18", "-profile:v", "high",
           "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", saida_mkv]
    rodar(cmd)
    return {"duracao": round(Dv, 2), "overlays": {k: {kk: vv for kk, vv in o.items() if kk != "png"} for k, o in ov.items()},
            "avisos": avisos}


# ---------------------------------------------------------------- descrição
def descrever(v):
    n1, n2, n3 = v["nivel1"], v["nivel2"], v["nivel3"]
    t1 = {"velocidade": lambda p: f"velocidade {p['fator']}×", "zoom": lambda p: f"zoom {p['fator']}×",
          "cor": lambda p: f"cor (brilho {p['brilho']:+}, contraste {p['contraste']}, saturação {p['saturacao']})",
          "granulacao": lambda p: f"granulação {p['forca']}", "nitidez": lambda p: f"nitidez {p['forca']}",
          "fps25": lambda p: "25 fps", "tom": lambda p: f"tom de voz {(p['fator']-1)*100:+.1f}%",
          "eq_audio": lambda p: f"EQ de áudio ({p['tipo']})", "corte_inicio": lambda p: f"início cortado {p['segundos']}s"}
    t2 = {"espelhar": lambda p: "espelhado", "moldura": lambda p: f"moldura {int(p['escala']*100)}% + fundo desfocado",
          "punch": lambda p: f"punch-in {p['zoom']}× a cada {p['periodo']}s", "filtro_cor": lambda p: f"filtro {p['tipo']}",
          "barra_progresso": lambda p: "barra de progresso"}
    d3 = []
    if n3.get("gancho"): d3.append(f"gancho “{n3['gancho'].replace('*','')}” ({v['estilo_gancho']})")
    if n3.get("contexto"): d3.append(f"contexto “{n3['contexto']}”")
    if n3.get("abertura"): d3.append(f"abertura {n3['abertura'][0]}–{n3['abertura'][1]}s")
    if n3.get("fim"): d3.append(f"corta em {n3['fim']}s")
    return ("; ".join(t1[k](p) for k, p in n1.items()), "; ".join(t2[k](p) for k, p in n2.items()), "; ".join(d3))


def folha(capas, saida):
    th = [Image.open(c).convert("RGB").resize((216, 384)) for c in capas]
    cols = min(5, len(th)); rows = (len(th) + cols - 1) // cols
    img = Image.new("RGB", (cols * 226 + 10, rows * 420 + 10), (24, 24, 24)); d = ImageDraw.Draw(img)
    f = _fonte(22)
    for i, (t, c) in enumerate(zip(th, capas)):
        x, y = 10 + (i % cols) * 226, 10 + (i // cols) * 420
        img.paste(t, (x, y)); d.text((x, y + 390), os.path.basename(c).rsplit(".", 1)[0][-3:], font=f, fill=(255, 255, 255))
    img.save(saida, quality=88)


# ---------------------------------------------------------------- main
def corte_max(trab, base):
    pal = os.path.join(trab, "palavras.json")
    if os.path.exists(pal):
        ws = json.load(open(pal))
        if ws:
            return max(0.0, min(0.4, float(ws[0]["i"]) - 0.08))
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-t", "2", "-i", base, "-af",
                        "silencedetect=n=-35dB:d=0.1", "-f", "null", "-"], capture_output=True, text=True)
    ini = fimz = None
    for ln in r.stderr.splitlines():
        if "silence_start" in ln and ini is None: ini = float(ln.split("silence_start:")[1].split()[0])
        if "silence_end" in ln and fimz is None: fimz = float(ln.split("silence_end:")[1].split("|")[0])
    if ini is not None and ini <= 0.02 and fimz:
        return max(0.0, min(0.4, fimz - 0.05))
    return 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("projeto"); ap.add_argument("--so", default="")
    ap.add_argument("--replanejar", action="store_true"); ap.add_argument("--so-plano", action="store_true")
    a = ap.parse_args()
    P = os.path.abspath(a.projeto); slug = os.path.basename(P.rstrip("/"))
    trab = os.path.join(P, "trabalho"); base = os.path.join(trab, "base.mkv")
    if not os.path.exists(base): sys.exit("falta trabalho/base.mkv: rode preparar.py antes")
    plano_p = os.path.join(P, "entrada", "plano.json")
    if not os.path.exists(plano_p): sys.exit("falta entrada/plano.json")
    plano = json.load(open(plano_p))
    niveis = set(plano.get("niveis", [2]))
    if not niveis or not niveis <= {1, 2, 3}: sys.exit("plano.json: 'niveis' precisa ser uma lista com 1, 2 e/ou 3")
    n = int(plano.get("n", 10))
    if 3 in niveis:
        vs = plano.get("variantes") or []
        if len(vs) < n: sys.exit(f"nível 3 escolhido: plano.json precisa de {n} itens em 'variantes' (tem {len(vs)})")
        if not all(x.get("gancho") or x.get("contexto") or x.get("abertura") or x.get("fim") for x in vs[:n]):
            sys.exit("nível 3: toda variante precisa de pelo menos gancho, contexto, abertura ou fim")
    D = sonda(base)["duracao"]
    rosto = json.load(open(os.path.join(trab, "rosto.json"))) if os.path.exists(os.path.join(trab, "rosto.json")) else None

    assinatura = hashlib.sha1(json.dumps(plano, sort_keys=True).encode()).hexdigest()
    pf = os.path.join(trab, "plano-final.json")
    if os.path.exists(pf) and not a.replanejar and json.load(open(pf)).get("assinatura") == assinatura:
        final = json.load(open(pf))
    else:
        final = {"assinatura": assinatura, "variantes": sortear(plano, {"corte_max": corte_max(trab, base)})}
        json.dump(final, open(pf, "w"), indent=1, ensure_ascii=False)
    if a.so_plano:
        for v in final["variantes"]:
            d1, d2, d3 = descrever(v); print(v["id"], "|", d1, "|", d2, "|", d3)
        return

    alvo = {x.strip().upper() for x in a.so.split(",") if x.strip()}
    hb = hashes(base, fps=2)
    resultados = {}
    rel_json = os.path.join(P, "relatorio", "resultados.json")
    if os.path.exists(rel_json): resultados = json.load(open(rel_json))
    with tempfile.TemporaryDirectory() as tmp:
        for v in final["variantes"]:
            if alvo and v["id"] not in alvo: continue
            nome = f"{slug}-{v['id']}"
            mkv = os.path.join(tmp, nome + ".mkv"); mp4 = os.path.join(P, "variantes", nome + ".mp4")
            print(f"{v['id']}: renderizando…", flush=True)
            r = renderizar(v, plano, base, D, rosto, tmp, mkv)
            r["audio"] = audio_final(mkv, mp4)
            capa = os.path.join(P, "capas", nome + ".jpg")
            rodar(["ffmpeg", "-v", "error", "-y", "-ss", f"{min(1.0, r['duracao']/2):.2f}", "-i", mp4, "-frames:v", "1", "-q:v", "3", capa])
            r["hash"] = hashes(mp4, fps=1).astype(int).tolist()
            r["dist_original"] = distancia_mediana(hashes(mp4, fps=1), hb)
            resultados[v["id"]] = r
            print(f"   {r['duracao']}s · {r['audio']['lufs'] if r['audio'] else '?'} LUFS · distância ao original {r['dist_original']}"
                  + ("".join(f"\n   AVISO: {x}" for x in r["avisos"])))
    json.dump(resultados, open(rel_json, "w"))

    # relatório
    import numpy as np
    ids = [v["id"] for v in final["variantes"] if v["id"] in resultados]
    hs = {i: np.array(resultados[i]["hash"], dtype=bool) for i in ids}
    par = []
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            par.append((distancia_mediana(hs[ids[i]], hs[ids[j]]), ids[i], ids[j]))
    rp = os.path.join(P, "relatorio")
    with open(os.path.join(rp, "plano.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["variante", "arquivo", "duracao_s", "lufs", "dist_original", "nivel1", "nivel2", "nivel3", "angulo", "avisos"])
        for v in final["variantes"]:
            if v["id"] not in resultados: continue
            r = resultados[v["id"]]; d1, d2, d3 = descrever(v)
            w.writerow([v["id"], f"{slug}-{v['id']}.mp4", r["duracao"], r["audio"]["lufs"] if r["audio"] else "",
                        r["dist_original"], d1, d2, d3, v["nivel3"].get("angulo", ""), " | ".join(r["avisos"])])
    with open(os.path.join(rp, "legendas-post.txt"), "w") as f:
        for v in final["variantes"]:
            if v.get("legenda_post"): f.write(f"=== {slug}-{v['id']} ===\n{v['legenda_post']}\n\n")
    capas = [os.path.join(P, "capas", f"{slug}-{i}.jpg") for i in ids]
    if capas: folha(capas, os.path.join(rp, "folha.jpg"))
    with open(os.path.join(rp, "RELATORIO.md"), "w") as f:
        f.write(f"# Variantes · {slug}\n\nNíveis aplicados: {', '.join(str(x) for x in sorted(niveis))} · perfil {plano.get('perfil','anuncio')} · "
                f"original {D:.1f}s\n\n| Var | Duração | LUFS | Dist. original | Nível 1 | Nível 2 | Nível 3 |\n|---|---|---|---|---|---|---|\n")
        for v in final["variantes"]:
            if v["id"] not in resultados: continue
            r = resultados[v["id"]]; d1, d2, d3 = descrever(v)
            f.write(f"| {v['id']} | {r['duracao']}s | {r['audio']['lufs'] if r['audio'] else '?'} | {r['dist_original']} | {d1 or '—'} | {d2 or '—'} | {d3 or '—'} |\n")
        if par:
            mn = min(par)
            f.write(f"\n**Distância** = mediana, por quadro, da diferença (0–64 bits de dHash) para o quadro mais parecido. "
                    f"0–4 ≈ visualmente igual; 5–10 ≈ parecido; > 10 ≈ diferente. É um indicador aproximado, não o algoritmo da Meta.\n\n"
                    f"Par de variantes mais parecido: {mn[1]} × {mn[2]} (distância {mn[0]}).\n")
        av = [(v["id"], x) for v in final["variantes"] if v["id"] in resultados for x in resultados[v["id"]]["avisos"]]
        if av:
            f.write("\n## Avisos\n" + "".join(f"- {i}: {x}\n" for i, x in av))
    print(f"\npronto: {os.path.join(P, 'variantes')}  ·  relatório: {os.path.join(rp, 'RELATORIO.md')}")


if __name__ == "__main__":
    main()
