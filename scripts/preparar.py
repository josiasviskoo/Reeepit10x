#!/usr/bin/env python3
"""Prepara um projeto de variantes a partir de UM vídeo.

Uso: preparar.py <video ou link> <pasta-do-projeto> [--sem-transcricao] [--prompt "Nomes próprios"]

<video ou link>: caminho de um .mp4/.mov/.m4v/.webm/.mkv no computador, ou um link do Google Drive
(compartilhado como "Qualquer pessoa com o link") ou link direto para o arquivo. Links são baixados por baixar.py.

Cria:
  <projeto>/entrada/original.<ext>   cópia intocada do vídeo (nunca é alterada)
  <projeto>/trabalho/base.mkv        1080x1920, 30 fps, recorte 9:16 centrado no rosto, áudio PCM 48 kHz
  <projeto>/trabalho/meta.json       duração, tamanho original, se tinha áudio
  <projeto>/trabalho/rosto.json      topo da cabeça / queixo / centro do rosto em px da base (ou null)
  <projeto>/trabalho/palavras.json   transcrição palavra a palavra (se o whisper estiver disponível)
  <projeto>/trabalho/texto.txt       a fala corrida (para escrever ganchos e escolher aberturas)
"""
import argparse, json, os, shutil, subprocess, sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from comum import sonda, analisar_rosto, rodar  # noqa: E402

REEL_PREPARAR = os.path.expanduser("~/.claude/skills/reel/edicao/ferramentas/preparar.py")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video"); ap.add_argument("projeto")
    ap.add_argument("--sem-transcricao", action="store_true")
    ap.add_argument("--prompt", default="")
    a = ap.parse_args()

    for d in ("entrada", "trabalho", "variantes", "capas", "relatorio"):
        os.makedirs(os.path.join(a.projeto, d), exist_ok=True)
    if a.video.lower().startswith(("http://", "https://")):
        existentes = [f for f in os.listdir(os.path.join(a.projeto, "entrada")) if f.startswith("original.")]
        if existentes:
            a.video = os.path.join(a.projeto, "entrada", existentes[0])
        else:
            pasta_dl = os.path.join(a.projeto, "trabalho", "download")
            r = subprocess.run([sys.executable, os.path.join(AQUI, "baixar.py"), a.video, pasta_dl], text=True,
                               stdout=subprocess.PIPE)
            print(r.stdout.rstrip())
            if r.returncode != 0:
                sys.exit(1)
            a.video = r.stdout.strip().splitlines()[-1]
    a.video = os.path.expanduser(a.video)
    if not os.path.exists(a.video):
        sys.exit(f"vídeo não encontrado: {a.video}")
    try:
        sonda(a.video)
    except (StopIteration, SystemExit, KeyError, ValueError):
        sys.exit(f"o arquivo não tem uma trilha de vídeo que o ffmpeg leia: {a.video}")

    ext = os.path.splitext(a.video)[1].lower() or ".mp4"
    original = os.path.join(a.projeto, "entrada", "original" + ext)
    if not os.path.exists(original):
        if os.path.dirname(os.path.abspath(a.video)) == os.path.abspath(os.path.join(a.projeto, "trabalho", "download")):
            shutil.move(a.video, original)
        else:
            shutil.copy2(a.video, original)

    info = sonda(original)
    W, H, D = info["largura"], info["altura"], info["duracao"]
    print(f"original: {W}x{H}, {D:.2f}s, áudio={'sim' if info['tem_audio'] else 'não'}, rotação={info['rotacao']}")

    # recorte 9:16 centrado no rosto (se não for 9:16)
    trab = os.path.join(a.projeto, "trabalho")
    vf = []
    ar = W / H
    if abs(ar - 9 / 16) > 0.01:
        cx = None
        r0 = analisar_rosto(original, passo=1.0)
        if r0:
            cx = r0["cx"]
        if ar > 9 / 16:  # largo demais: corta laterais
            cw = int(round(H * 9 / 16)) // 2 * 2
            cx = cx if cx is not None else W // 2
            x0 = int(min(max(0, cx - cw // 2), W - cw))
            vf.append(f"crop={cw}:{H}:{x0}:0")
        else:  # alto demais: corta em cima/embaixo (mantém o topo)
            ch = int(round(W * 16 / 9)) // 2 * 2
            vf.append(f"crop={W}:{ch}:0:{max(0,(H-ch)//3)}")
    vf += ["scale=1080:1920:flags=lanczos", "setsar=1", "fps=30", "format=yuv420p"]

    base = os.path.join(trab, "base.mkv")
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", original]
    if not info["tem_audio"]:
        cmd += ["-f", "lavfi", "-t", f"{D}", "-i", "anullsrc=r=48000:cl=stereo"]
    cmd += ["-map", "0:v:0", "-map", f"0:{info['idx_audio']}" if info["tem_audio"] else "1:a:0",
            "-vf", ",".join(vf), "-c:v", "libx264", "-preset", "fast", "-crf", "14",
            "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", "-shortest", base]
    if not os.path.exists(base):
        rodar(cmd)
    bi = sonda(base)
    print(f"base: 1080x1920, {bi['duracao']:.2f}s")

    rosto = analisar_rosto(base, passo=0.5)
    json.dump(rosto, open(os.path.join(trab, "rosto.json"), "w"), indent=1)
    if rosto:
        print(f"rosto: topo≈{rosto['topo']} queixo≈{rosto['queixo']} centro_x≈{rosto['cx']} ({rosto['amostras']} amostras)")
    else:
        print("rosto: não detectado (textos vão para o terço de cima)")

    json.dump({"original": os.path.basename(original), "largura_original": W, "altura_original": H,
               "duracao": bi["duracao"], "tinha_audio": info["tem_audio"]},
              open(os.path.join(trab, "meta.json"), "w"), indent=1)

    if a.sem_transcricao:
        return
    if os.path.exists(REEL_PREPARAR) and shutil.which("whisper-cli"):
        tmp = os.path.join(trab, "transcricao")
        cmd = [sys.executable, REEL_PREPARAR, base, tmp]
        if a.prompt:
            cmd += ["--prompt", a.prompt]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode == 0:
            for f in ("palavras.json", "texto.txt", "pausas.json"):
                p = os.path.join(tmp, f)
                if os.path.exists(p):
                    shutil.copy2(p, os.path.join(trab, f))
            print("transcrição: trabalho/texto.txt e trabalho/palavras.json")
        else:
            print("transcrição falhou (seguindo sem ela):", (r.stderr or r.stdout).strip()[-400:])
    else:
        print("transcrição: whisper-cli/skill reel não encontrados; seguindo sem transcrição")


if __name__ == "__main__":
    main()
