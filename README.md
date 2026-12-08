# variantes

**1 vídeo vertical → 10 variações prontas para teste de criativo.**

Skill para o [Claude Code](https://claude.com/claude-code). Você manda um Reel, anúncio ou criativo falado, já
editado, como arquivo (`.mp4`, `.mov`…) ou link do Google Drive. Ela devolve **N versões** (padrão 10) para testar em
**campanhas de Meta Ads** (achar o criativo com menor CPA/CPL) ou em **Reels de teste do Instagram**, com capas,
legenda de post de cada uma e um relatório.

Tudo roda no seu computador com ffmpeg e Python. A skill **nunca publica nem envia** nada.

```
vídeo.mp4 ──► preparar.py ──► plano.json (escrito pelo Claude) ──► gerar.py ──► V01…V10.mp4 + capas + relatório
             base 9:16          níveis, ganchos, públicos,             sorteio dos ajustes,
             rosto, fala        aberturas, legendas de post            render, −14 LUFS, conferência
```

> **Guia visual:** abra [`guia.html`](guia.html) no navegador. Ele tem um simulador dos níveis, o prompt único e o
> passo a passo. No GitHub, baixe o arquivo ou ative o GitHub Pages para ver online.

---

## Começo rápido

```bash
git clone https://github.com/SEU-USUARIO/variantes.git ~/.claude/skills/variantes
python3 -m pip install -r ~/.claude/skills/variantes/requirements.txt
```

A pasta precisa se chamar `variantes` e ficar em `~/.claude/skills/`. Depois, abra o Claude Code na pasta onde quer os
arquivos e mande:

```
faz variações desse vídeo: ~/Downloads/criativo.mp4
```

Pronto: sai com 10 variantes de nível 2 para anúncio Meta. Para escolher tudo, use o prompt único abaixo.

---

## Prompt único

Copie, troque cada `[colchete]` pelo seu dado e mande. Com ele o Claude não faz perguntas: prepara, escreve o plano,
renderiza, confere e entrega de uma vez.

```
faz [quantidade] variações desse vídeo
vídeo: [link do Google Drive ou caminho do arquivo]
nível: [nível 1 / nível 2 / nível 3 / nível 1, 2 e 3]
destino: [anúncio Meta / Reels orgânico]
texto na imagem: [sim / não]
oferta: [o que você vende]
público: [para quem é]
testar: [ganchos / públicos / aberturas]
```

| Campo | O que pôr | Se você não disser |
|---|---|---|
| `[quantidade]` | 5, 10, 15 ou 20 | 10 |
| `[link]` / `[caminho]` | Link do arquivo no Drive ou o arquivo arrastado para o terminal | **Obrigatório:** é o único campo que o Claude pergunta |
| `[nível]` | `nível 1`, `nível 2`, `nível 3` ou `nível 1, 2 e 3` | **Nível 2 automático** (o do meio) |
| `[destino]` | `anúncio Meta` ou `Reels orgânico` | Anúncio Meta |
| `[texto na imagem]` | `sim` se o vídeo já tem legenda, texto ou logo | O Claude olha um quadro do vídeo; na dúvida, não espelha |
| `[oferta]` `[público]` `[testar]` | Só para o nível 3 | Tira da fala do vídeo e testa ganchos com ângulos diferentes |

### Exemplos

**Rodar tudo junto (os três níveis):**
```
faz 10 variações desse vídeo
vídeo: https://drive.google.com/file/d/SEU_ID/view
nível: nível 1, 2 e 3
destino: anúncio Meta
texto na imagem: não
oferta: energia solar residencial, parcela menor que a conta de luz
público: donos de casa com conta acima de R$ 300
testar: ganchos
```

**Só um nível:**
```
faz [quantidade] variações desse vídeo em [nível 1]: [link]
```

**Só testar ganchos:**
```
faz [quantidade] variações em [nível 3] testando ganchos: [link]
oferta: [o que você vende]
público: [para quem é]
```

**Vários vídeos de uma vez** (cada vídeo vira um projeto próprio):
```
faz [quantidade] variações de cada vídeo
vídeo: [link 1]
vídeo: [link 2]
nível: [nível 1 / nível 2 / nível 3 / nível 1, 2 e 3]
```

Prefere escolher em perguntas de múltipla escolha? Escreva `me pergunta antes` no fim do pedido.

---

## Os três níveis

Pode usar um, dois ou os três. Só os níveis escolhidos são aplicados.

| Nível | Para que serve | O que entra (sorteado, sem repetir combinação entre variantes) |
|---|---|---|
| **1 · leves** | Diferenciar o arquivo sem mudar a mensagem | velocidade 1,02–1,06× · zoom 3–8% · cor leve (brilho, contraste, saturação) · granulação · nitidez · 25 fps · tom de voz ±1–1,5% · EQ de áudio · corte de 0,1–0,4 s de silêncio no início |
| **2 · médios** (padrão) | Mudar bem a aparência | espelhar (desligado se houver texto na imagem) · moldura 86–92% com fundo desfocado · punch-in (zoom em cortes a cada 2,5–4 s) · filtro quente/frio · barra de progresso |
| **3 · fortes** | **Testar hipóteses de verdade** | gancho diferente na tela nos primeiros segundos · micro-legenda de público ou contexto · abertura alternativa (cold open com o trecho mais forte da fala) · versão curta |

O nível 3 não é sorteado: os textos vêm do `plano.json`, que o Claude escreve a partir da transcrição e da oferta.

Ajustes sorteados por variante: só nível 1 → 4; nível 1 com outros → 3; nível 2 → 2 ou 3 (3 se for o único nível).

> **Importante:** variantes só de nível 1 não são teste de criativo. A Meta agrupa anúncios muito parecidos e os trata
> quase como um só. O que tende a baixar o custo é o **nível 3**; os níveis 1 e 2 são acabamento para as versões não
> ficarem iguais.

### O que toda variante garante

- **Rosto nunca coberto:** o rosto é detectado e os textos vão acima da cabeça ou abaixo do queixo, considerando zoom,
  punch-in e moldura.
- **Zona segura:** anúncio x 65–1015, y 270–1248; Reels x 90–990, y 220–1520, sem nada na coluna de botões.
- **Áudio:** −14 LUFS integrado (loudnorm em duas passadas), pico ≤ −1 dBTP.
- **Arquivo:** 1080×1920, H.264 + AAC, `faststart`, **sem metadados**.
- **Cor natural no rosto:** os ajustes de cor são leves de propósito.

---

## Instalação

### Requisitos

- **ffmpeg** e **ffprobe** com `libx264` (testado com ffmpeg 8.1).
- **Python 3.10+** e os pacotes de [`requirements.txt`](requirements.txt) (`numpy`, `pillow`, `opencv-python-headless`).
- **Opcional, para transcrição:** `whisper-cli` (whisper.cpp) com o modelo `ggml-large-v3-turbo.bin` em
  `~/.cache/whisper-cpp/`, mais a skill `reel` em `~/.claude/skills/reel/`, cujo script de transcrição é
  reaproveitado. Sem isso a skill funciona, mas você precisa colar o texto da fala na conversa para o Claude escrever
  ganchos fiéis ao vídeo.

Instalando o ffmpeg:

```bash
# Ubuntu / Debian
sudo apt install ffmpeg
# macOS
brew install ffmpeg
```

### Como skill do Claude Code

```bash
git clone https://github.com/SEU-USUARIO/variantes.git ~/.claude/skills/variantes
python3 -m pip install -r ~/.claude/skills/variantes/requirements.txt
```

A skill dispara sozinha pelo [`SKILL.md`](SKILL.md) quando você pede variações de um vídeo.

---

## De onde vem o vídeo

- **Arquivo no computador:** `.mp4`, `.mov` (inclusive do iPhone), `.m4v`, `.webm` ou `.mkv`. Passe o caminho ou
  arraste o arquivo para o terminal.
- **Link do Google Drive** de um arquivo (`drive.google.com/file/d/…/view`, `open?id=…` ou `uc?id=…`), compartilhado
  como **"Qualquer pessoa com o link"** (*Compartilhar → Acesso geral*). Link de pasta não serve: abra o vídeo e copie
  o link dele.
- **Link direto** para um arquivo de vídeo.

Links são baixados por `scripts/baixar.py`, que o `preparar.py` chama sozinho, mostrando o progresso em MB.

---

## Uso manual (linha de comando)

O Claude roda isso por você. Use direto só se quiser refazer algo sem conversar.

```bash
S=~/.claude/skills/variantes

# 1. prepara (cria ./variantes-cliente/): caminho de arquivo ou link do Drive
python3 $S/scripts/preparar.py ~/Downloads/criativo.mp4 ./variantes-cliente
python3 $S/scripts/preparar.py "https://drive.google.com/file/d/SEU_ID/view" ./variantes-cliente

# 2. escreve o plano (copie e edite o exemplo)
cp $S/referencia/plano-exemplo.json ./variantes-cliente/entrada/plano.json

# 3. confere o sorteio e renderiza
python3 $S/scripts/gerar.py ./variantes-cliente --so-plano
python3 $S/scripts/gerar.py ./variantes-cliente

# refazer só algumas / sortear outra combinação dos níveis 1 e 2
python3 $S/scripts/gerar.py ./variantes-cliente --so V03,V07
python3 $S/scripts/gerar.py ./variantes-cliente --replanejar
```

### `plano.json`

```json
{
  "niveis": [1, 2, 3],
  "n": 10,
  "perfil": "anuncio",
  "texto_queimado": false,
  "semente": 7,
  "duracao_gancho": 3.0,
  "cor_destaque": "#FFD400",
  "preset": "veryfast",
  "variantes": [
    {"angulo": "número", "gancho": "Até *R$ 3 mil* por laudo", "contexto": "Para engenheiros",
     "abertura": [8.80, 14.14], "legenda_post": "Texto do anúncio da V01"},
    {"angulo": "versão curta", "gancho": "Perito ganha *por laudo*", "fim": 18.72}
  ]
}
```

| Campo | Padrão | O que é |
|---|---|---|
| `niveis` | `[2]` | Lista com 1, 2 e/ou 3. |
| `n` | 10 | Quantidade de variantes. |
| `perfil` | `anuncio` | `anuncio` ou `reels`: muda a zona segura. |
| `texto_queimado` | `false` | `true` desliga o espelhamento (texto e logo ficariam invertidos). |
| `semente` | 1 | Troque para sortear outra combinação dos níveis 1 e 2. |
| `duracao_gancho` | 3.0 | Segundos que o gancho fica na tela. |
| `cor_destaque` | `#FFD400` | Cor das palavras entre `*asteriscos*` e da barra de progresso. |
| `preset` | `veryfast` | Preset do x264; `medium` dá mais qualidade e é bem mais lento. |
| `variantes[]` | — | Só com nível 3: um item por variante, com pelo menos `gancho`, `contexto`, `abertura` ou `fim`. |
| `gancho` | — | Texto na tela no início, até 8 palavras; `*palavra*` fica em destaque. |
| `contexto` | — | Micro-legenda visível de público ou situação, até 4 palavras; fica o vídeo todo. |
| `abertura` | — | `[início, fim]` em segundos de um trecho da fala repetido no começo (2–6 s, em limite de palavra). |
| `fim` | — | Corta o vídeo nesse segundo (versão curta), no fim de uma frase. |
| `angulo` | — | Rótulo do teste (dor, número, público…), que vai para o relatório. |
| `legenda_post` | — | Texto do post ou anúncio dessa variante, que vai para `legendas-post.txt`. |

Quatro estilos de caixa de gancho se alternam entre as variantes: branco, preto, amarelo e contorno.

---

## O que sai

```
variantes-cliente/
├── entrada/            original.* (intocado) e plano.json
├── trabalho/           base.mkv, rosto.json, palavras.json, texto.txt, plano-final.json (sorteio salvo)
├── variantes/          variantes-cliente-V01.mp4 … V10.mp4
├── capas/              um quadro de cada variante com o gancho
└── relatorio/
    ├── RELATORIO.md    duração, LUFS, distância ao original, ajustes de cada nível, avisos
    ├── plano.csv       o mesmo em planilha, para cruzar com os resultados da campanha
    ├── legendas-post.txt
    └── folha.jpg       todas as variantes lado a lado
```

**Distância ao original:** mediana, por quadro, da diferença de dHash (0–64) para o quadro mais parecido do original.
0–4 ≈ igual; 5–10 ≈ parecido; acima de 10 ≈ diferente. É um indicador aproximado, não o algoritmo da Meta.

**Avisos** do relatório: gancho com fonte pequena (pouco espaço fora do rosto), gancho fora da zona segura ou
micro-legenda que não coube. Encurte o texto e rode `--so Vxx`. Vídeo gravado mais aberto também resolve.

---

## Como testar em campanha

Resumo de [`referencia/ganchos-e-teste.md`](referencia/ganchos-e-teste.md):

- **Uma variável por rodada:** primeiro os ganchos; o vencedor vira a base da próxima rodada (públicos ou aberturas).
- **Estrutura:** uma campanha de teste, um conjunto com público amplo e as variantes como anúncios separados, ou o
  Teste A/B da Meta. Mesmo texto e mesmo destino.
- **Ordem de leitura:** taxa de gancho (3 s ÷ impressões) → retenção (ThruPlay ÷ 3 s) → CTR → **CPA/CPL**, que decide.
- **Deixe gastar antes de pausar:** cerca de 1–2× o CPA alvo por variante.

---

## Estrutura do repositório

```
SKILL.md                      instruções que o Claude Code segue (padrões, fluxo, conferência, entrega)
README.md                     este arquivo
guia.html                     guia visual com simulador e prompt único
requirements.txt              numpy, pillow, opencv-python-headless
scripts/
  baixar.py                   baixa o vídeo de um link do Google Drive ou link direto
  preparar.py                 base 1080×1920 30 fps (recorte 9:16 no rosto), rosto, transcrição
  gerar.py                    sorteio dos níveis, textos, filtros do ffmpeg, áudio, capas, relatório
  comum.py                    sonda de vídeo, detecção de rosto, loudnorm em duas passadas, dHash
referencia/
  plano-exemplo.json          modelo de plano
  ganchos-e-teste.md          ângulos de gancho, regras de escrita e como montar o teste
assets/
  fonts/                      Plus Jakarta Sans (OFL 1.1)
  modelos/                    detector de rosto Haar do OpenCV (Intel License)
```

Os projetos gerados (`variantes-*/`) e os vídeos ficam fora do repositório pelo [`.gitignore`](.gitignore).

## Desempenho

Num notebook de 4 núcleos, um vídeo de 23 s levou cerca de 1 min por variante (10 variantes ≈ 10 min) com `preset`
`veryfast`. O preparo leva de 1 a 3 min, uma vez por vídeo.

## Limites e cuidados

- Use só com **conteúdo próprio ou do cliente**. Variar vídeo de terceiros para repostar é conteúdo não original e
  viola as regras das plataformas.
- Nada de texto escondido, minúsculo ou de baixo contraste "só para o algoritmo". A micro-legenda é sempre visível.
- Ganchos fiéis à fala e à oferta, dentro das políticas de anúncio da Meta (sem promessa de ganho garantido, sem
  apontar atributo pessoal sensível).
- A detecção de rosto (Haar) é simples: de perfil ou com o rosto muito pequeno ela pode falhar. Aí os textos vão para o
  terço de cima e é preciso conferir na folha de capas.
- O espelhamento inverte texto e logo que estejam na imagem: use `texto_queimado: true` nesses vídeos.

## Licenças de terceiros

- **Plus Jakarta Sans:** SIL Open Font License 1.1 ([`assets/fonts/OFL-PlusJakartaSans.txt`](assets/fonts/OFL-PlusJakartaSans.txt)).
- **Haar cascade do OpenCV:** Intel License Agreement, no cabeçalho de
  [`assets/modelos/haarcascade_frontalface_default.xml`](assets/modelos/haarcascade_frontalface_default.xml).
- **Código da skill:** ainda sem licença. Adicione um arquivo `LICENSE` antes de publicar se quiser liberar o uso.
