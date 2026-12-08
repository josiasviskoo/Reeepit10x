"""Funções compartilhadas: sonda de vídeo, rosto, áudio final, hash perceptual."""
import json, os, re, subprocess, sys, tempfile

import numpy as np


def rodar(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        sys.stderr.write("\n$ " + " ".join(cmd) + "\n" + r.stderr[-3000:] + "\n")
        raise SystemExit(f"falhou: {cmd[0]}")
    return r


def sonda(path):
    r = rodar(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", path])
    j = json.loads(r.stdout)
    v = next(s for s in j["streams"] if s["codec_type"] == "video")
    auds = [s for s in j["streams"] if s["codec_type"] == "audio" and s.get("codec_name") not in (None, "unknown", "none")]
    tem_audio = bool(auds)
    idx_audio = auds[0]["index"] if auds else None
    W, H = int(v["width"]), int(v["height"])
    rot = 0
    for sd in v.get("side_data_list", []) or []:
        if "rotation" in sd:
            rot = int(float(sd["rotation"]))
    if "rotate" in (v.get("tags") or {}):
        rot = int(v["tags"]["rotate"])
    if abs(rot) % 180 == 90:  # o ffmpeg gira ao decodificar
        W, H = H, W
    dur = float(j["format"].get("duration") or v.get("duration") or 0)
    num, den = (v.get("avg_frame_rate") or "30/1").split("/")
    fps = float(num) / float(den) if float(den) else 30.0
    return {"largura": W, "altura": H, "duracao": dur, "fps": fps, "tem_audio": tem_audio, "idx_audio": idx_audio, "rotacao": rot}


def analisar_rosto(video, passo=0.5):
    """Topo da cabeça (p5), queixo (p95) e centro x (mediana) em px do vídeo. None se não achar."""
    try:
        import cv2
    except ImportError:
        print("aviso: opencv ausente (pip install opencv-python-headless); sem detecção de rosto")
        return None
    cap = cv2.VideoCapture(video)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    W = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    xml = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "modelos", "haarcascade_frontalface_default.xml")
    if not os.path.exists(xml):
        xml = os.path.join(getattr(cv2, "data", None).haarcascades if hasattr(cv2, "data") else "", "haarcascade_frontalface_default.xml")
    casc = cv2.CascadeClassifier(xml)
    if casc.empty():
        print("aviso: modelo de rosto não encontrado; sem detecção de rosto")
        return None
    esc = 0.5 if W > 1200 else 1.0
    topos, queixos, cxs = [], [], []
    for k in range(0, max(n, 1), max(1, int(round(fps * passo)))):
        cap.set(cv2.CAP_PROP_POS_FRAMES, k)
        ok, f = cap.read()
        if not ok:
            break
        g = cv2.cvtColor(cv2.resize(f, None, fx=esc, fy=esc), cv2.COLOR_BGR2GRAY)
        fs = casc.detectMultiScale(g, 1.1, 6, minSize=(int(60 * esc), int(60 * esc)))
        if len(fs) == 0:
            continue
        x, y, w, h = [int(v / esc) for v in max(fs, key=lambda r: r[2] * r[3])]
        topos.append(max(0, int(y - 0.35 * h)))
        queixos.append(int(y + 1.02 * h))
        cxs.append(x + w // 2)
    if len(topos) < 2:
        return None
    return {"topo": int(np.percentile(topos, 5)), "queixo": int(np.percentile(queixos, 95)),
            "cx": int(np.median(cxs)), "amostras": len(topos)}


def audio_final(entrada, saida, alvo=-14.0, pico=-1.0):
    """loudnorm em duas passadas para −14 LUFS, copiando o vídeo; remove metadados."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", entrada, "-map", "0:a:0", "-af",
                        f"loudnorm=I={alvo}:TP={pico}:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
    if not m:
        raise SystemExit("loudnorm: medição falhou")
    j = json.loads(m[-1])
    af = (f"loudnorm=I={alvo}:TP={pico}:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:"
          f"measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true")
    rodar(["ffmpeg", "-v", "error", "-y", "-i", entrada, "-map", "0:v:0", "-map", "0:a:0",
           "-c:v", "copy", "-af", af + ",aresample=48000", "-c:a", "aac", "-b:a", "192k",
           "-map_metadata", "-1", "-map_chapters", "-1", "-movflags", "+faststart", saida])
    return medir_lufs(saida)


def medir_lufs(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-map", "0:a:0", "-af",
                        "loudnorm=print_format=json", "-f", "null", "-"], capture_output=True, text=True)
    m = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
    if not m:
        return None
    j = json.loads(m[-1])
    return {"lufs": float(j["input_i"]), "pico": float(j["input_tp"])}


def hashes(video, fps=1.0):
    """dHash 64 bits de quadros amostrados (indicador aproximado de semelhança visual)."""
    with tempfile.TemporaryDirectory() as d:
        rodar(["ffmpeg", "-v", "error", "-i", video, "-vf", f"fps={fps},scale=9:8:flags=area,format=gray",
               os.path.join(d, "q%05d.pgm")])
        hs = []
        for f in sorted(os.listdir(d)):
            raw = open(os.path.join(d, f), "rb").read()
            px = np.frombuffer(raw[-72:], dtype=np.uint8).reshape(8, 9).astype(int)
            hs.append((px[:, 1:] > px[:, :-1]).flatten())
        return np.array(hs, dtype=bool)


def distancia_mediana(a, b):
    """Para cada quadro de a, a distância Hamming ao quadro mais parecido de b; devolve a mediana (0–64)."""
    if len(a) == 0 or len(b) == 0:
        return None
    d = (a[:, None, :] != b[None, :, :]).sum(axis=2).min(axis=1)
    return float(np.median(d))
