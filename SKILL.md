---
name: variantes
description: Pega UM vídeo vertical (Reel, anúncio, criativo falado) — arquivo .mp4/.mov no computador ou link do Google Drive — e entrega N variações (padrão 10) para teste — Meta Ads/campanhas de performance (achar o criativo com menor CPA/CPL) ou Reels de teste do Instagram. Três níveis que a pessoa escolhe no começo (sem nível dito, usa o 2) — 1 leves (velocidade, zoom, cor, granulação, tom de voz, EQ, 25 fps), 2 médios (espelhar, moldura com fundo desfocado, punch-in, filtro quente/frio, barra de progresso), 3 fortes (gancho diferente na tela, micro-legenda de contexto/público, abertura alternativa/cold open, versão curta). Protege o rosto, respeita a zona segura de anúncio, −14 LUFS, sem metadados, e gera relatório, capas e legendas de post. Use SEMPRE que pedirem "variações/variantes desse vídeo", "faz 10 versões", "criativos para teste", "testar ganchos/hooks", "duplicar o criativo", "variar o anúncio", "reels de teste", ou mandarem um link do Drive/arquivo de vídeo pedindo versões, mesmo sem citar a skill. NÃO edita o bruto (isso é a skill reel) e nunca publica nem sobe nada.
---

# variantes · 1 vídeo → N variações para teste

Entrada: **um vídeo pronto** (já editado), de um destes jeitos:
- **arquivo no computador**: `.mp4`, `.mov` (iPhone incluso), `.m4v`, `.webm`, `.mkv` — o caminho, ou o arquivo arrastado para o terminal;
- **link do Google Drive** de um arquivo (`drive.google.com/file/d/…`, `open?id=…`, `uc?id=…`) compartilhado como
  **"Qualquer pessoa com o link"**; ou um link direto para o arquivo de vídeo.

 Saída: `variantes/<projeto>-V01.mp4 … V10.mp4` + capas + relatório.
**Nunca publique, suba ou envie** as variantes; a pessoa sobe no Gerenciador de Anúncios ou no Instagram.

`S=~/.claude/skills/variantes` · scripts em `$S/scripts/` · exemplo de plano em `$S/referencia/plano-exemplo.json`
· como escrever ganchos e montar o teste em `$S/referencia/ganchos-e-teste.md`.

## 1. Leia o pedido e complete com os padrões

A pessoa costuma mandar o **prompt único** do guia (campos em linhas `campo: valor`; colchetes `[...]` que sobraram
sem trocar = campo não informado):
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
Ou uma frase solta ("faz variações desse vídeo: <link>"). Nos dois casos **não pergunte nada**: use o que veio e
complete o resto com os padrões abaixo. Diga numa linha o que assumiu (ex.: "Nível 2 (padrão), 10 variantes, anúncio
Meta") e siga.

| Campo | Padrão se não vier |
|---|---|
| vídeo | **único obrigatório**: sem vídeo, peça só o link ou o arquivo |
| quantidade | 10 |
| nível | **nível 2** (o do meio), sozinho. "todos", "tudo junto", "1, 2 e 3" → `[1, 2, 3]` |
| destino | anúncio Meta (`perfil: anuncio`); "reels", "orgânico", "teste do Instagram" → `reels` |
| texto na imagem | depois do `preparar.py`, olhe um quadro de `trabalho/base.mkv` (ffmpeg → jpg → Read); na dúvida, `true` (não espelha) |
| oferta / público / testar (só nível 3) | tire da transcrição; teste ganchos com ângulos variados |

Níveis: 1 · leves (velocidade, zoom, cor, granulação, tom de voz, EQ, 25 fps; só diferenciam o arquivo) ·
2 · médios (espelhar, moldura com fundo desfocado, punch-in, filtro quente/frio, barra de progresso) ·
3 · fortes (gancho na tela, micro-legenda de público, abertura alternativa, versão curta; **testa hipótese de verdade**).

**Só pergunte** se a pessoa pedir ("me pergunta antes", "quero escolher"): aí use **AskUserQuestion** numa chamada,
com Níveis (multiSelect, "Nível 2 · médios (Recomendado)" primeiro), Destino, Quantas (10 · 5 · 15 · 20) e Texto
queimado; com nível 3, oferta, público e o que testar em texto livre.

## 2. Prepare o projeto

A pasta do projeto fica no diretório atual: `./variantes-<slug>/` (slug curto do vídeo/cliente, sem espaços).
```bash
python3 $S/scripts/preparar.py "<caminho ou link>" ./variantes-<slug>   # baixa se for link; 1–3 min: base, rosto, transcrição
```
**Link do Drive:** o `preparar.py` baixa sozinho (via `scripts/baixar.py`, com progresso em MB). Se responder que o
arquivo não está compartilhado, peça à pessoa: *Compartilhar → Acesso geral → "Qualquer pessoa com o link"* e o link
de novo. Link de **pasta** não serve: peça o link do vídeo. **Não** use o conector do Google Drive para baixar vídeo
(ele devolve o arquivo em base64 dentro da conversa e estoura o contexto).
Vários vídeos de uma vez: um projeto por vídeo, um `preparar.py` por link/arquivo.
Cria `entrada/original.*` (intocado), `trabalho/base.mkv`, `trabalho/rosto.json`, `trabalho/texto.txt` e
`trabalho/palavras.json` (transcrição com tempo de cada palavra; usa o whisper da skill reel se existir).

## 3. Escreva `entrada/plano.json`

Copie a estrutura de `referencia/plano-exemplo.json`. Campos:
- `niveis`: lista com o que a pessoa escolheu (ex.: `[1, 2, 3]`). `n`, `perfil` (`anuncio`|`reels`), `texto_queimado`.
- `semente`: qualquer inteiro (troque para sortear outra combinação de ajustes). `duracao_gancho` (s, padrão 3).
  `cor_destaque` (hex das palavras entre `*asteriscos*` e da barra). `preset` (`veryfast` padrão; `medium` = melhor/mais lento).
- `variantes` (obrigatório só com nível 3; um item por variante), cada um com pelo menos um de:
  - `gancho`: texto na tela nos primeiros segundos, **≤ 8 palavras**; `*palavra*` vira destaque.
  - `contexto`: micro-legenda **visível** de público/situação (≤ 4 palavras: "Para dentistas"). Fica o vídeo todo.
  - `abertura`: `[início, fim]` em segundos de um trecho forte da fala, repetido no começo (cold open).
    Use **limites de palavra** de `palavras.json` (início da 1ª palavra − 0,05; fim da última + 0,05). 2–6 s.
  - `fim`: corta o vídeo nesse segundo (versão curta) — sempre no fim de uma frase.
  - `angulo` (rótulo do teste: dor, número, curiosidade…) e `legenda_post` (texto do post/anúncio dessa variante).
- Ganchos: leia `trabalho/texto.txt` e siga `referencia/ganchos-e-teste.md`. **Nada que o vídeo não sustente**
  (número, promessa, resultado) — o gancho só pode dizer o que a fala/oferta diz. Nenhuma micro-legenda escondida,
  minúscula ou de baixo contraste "só para o algoritmo": é manipulação e arrisca a conta.

Mostre à pessoa a tabela curta (V01…Vn · ângulo · gancho · contexto) e siga para o render, a não ser que ela queira
revisar antes (pergunte só se ela pediu para aprovar os textos).

## 4. Gere

```bash
python3 $S/scripts/gerar.py ./variantes-<slug> --so-plano     # mostra o sorteio dos níveis 1/2 sem renderizar
python3 $S/scripts/gerar.py ./variantes-<slug>                # renderiza todas (~30–60 s cada; rode em segundo plano)
python3 $S/scripts/gerar.py ./variantes-<slug> --so V03,V07   # refaz só essas (o sorteio fica salvo)
python3 $S/scripts/gerar.py ./variantes-<slug> --replanejar   # sorteia de novo os ajustes 1/2
```
O sorteio garante que **nenhuma variante repete a combinação** de ajustes e espalha os efeitos por igual.
Mudou o `plano.json`? O sorteio é refeito sozinho.

## 5. Confira antes de entregar (obrigatório)

1. Abra `relatorio/folha.jpg` e **olhe** (Read): texto legível, nada sobre o rosto (testa ao queixo), nada cortado,
   destaque certo. Abra 2–3 capas inteiras de `capas/`.
2. Leia `relatorio/RELATORIO.md`: LUFS ≈ −14 em todas; **avisos** (gancho pequeno, fora da zona segura, contexto
   que não coube) → encurte o texto no `plano.json` e rode `--so` naquela variante.
3. **Distância ao original** (dHash, 0–64): só níveis 1 dá ~3–8; com nível 2 sobe; 0–4 = praticamente igual.
   É um indicador aproximado, não o algoritmo da Meta — diga isso se citar o número.

## 6. Entregue

Uma resposta curta: onde estão os arquivos (`variantes/`, `capas/`, `relatorio/plano.csv`, `relatorio/legendas-post.txt`),
a tabela V01…Vn com ângulo + gancho + ajustes principais, os avisos que sobraram, e 3–4 linhas de **como testar**
(de `referencia/ganchos-e-teste.md`). Não publique nada.

## Regras
- O original nunca é alterado; tudo é escrito na pasta do projeto, nunca na pasta da skill.
- Rosto nunca coberto (R1 da skill reel); textos só na zona segura (anúncio: x 65–1015, y 270–1248; reels: y 220–1520).
- Cor natural no rosto: os ajustes de cor são leves de propósito; não aumente.
- Só conteúdo da própria pessoa/cliente. Vídeo de terceiros (repostar conteúdo alheio) → recuse.
- Falhou algo? `ffmpeg`, `python3 -m pip install opencv-python-headless numpy pillow`; o modelo de rosto fica em `assets/modelos/`.
