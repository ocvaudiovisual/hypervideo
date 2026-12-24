---
name: edicao-completa
description: Edição de vídeo do início ao fim com o Claude — prepara o computador (instala HyperFrames, skills de som, transcrição), organiza o projeto (pastas BRUTOS, REFERÊNCIAS VISUAIS, IDENTIDADE VISUAL), lê a marca e as referências do usuário e monta um guia de estilo, transcreve, planeja os cortes, edita no HyperFrames com efeitos sonoros reais e, no fim, leva o vídeo para o CapCut como projeto editável para os ajustes finos. Também pega um vídeo já editado em HyperFrames e só manda para o CapCut. Use quando o usuário quiser editar um vídeo, fazer reels/cortes/shorts a partir de um vídeo bruto, "começar um projeto de vídeo", "editar do zero", "preparar para editar", "configurar a edição", ou quando pedir edição sem ter referências/identidade visual. Também em inglês, como "edit this video end to end", "set up video editing" ou "make reels from my footage".
---

# Edição completa (bruto → vídeo pronto → CapCut editável)

`<SKILL>` abaixo = pasta desta skill (a "Base directory" mostrada quando ela carrega; instalada à mão fica em `~/.claude/skills/edicao-completa`). `<CAPCUT_SKILL>` = a pasta irmã `capcut-editavel` (`<SKILL>/../capcut-editavel`). Use `python3` no Mac e `python` no Windows; se não houver Python no Windows, peça autorização e instale com `winget install -e --id Python.Python.3.12`. Rode tudo **a partir da pasta do projeto de vídeo** do usuário.

Fale com o usuário em linguagem simples: muita gente aqui nunca editou com código. Explique o que vai fazer antes de cada etapa demorada.

## 0. Qual é o caso?

```bash
python3 "<SKILL>/scripts/pastas.py" "<pasta do projeto>"
```

- Se o usuário apontou um projeto **já editado em HyperFrames** (tem `index.html` + `compositions/`; o script lista em "projetos HyperFrames já prontos") e só quer levar ao CapCut → pule para a **etapa 9**.
- Senão → vídeo novo: siga da etapa 1.

## 1. Preparar o computador (só na primeira vez)

```bash
python3 "<SKILL>/scripts/preparar.py"
```

Mostra o que está ok e o que falta: ffmpeg, Node, skills do HyperFrames (`heygen-com/hyperframes`), Chrome do HyperFrames, skills de som real (`leonxlnx/earshot`: real-sound + earshot), transcrição (whisper.cpp ou faster-whisper) e o CapCut/conversor. Se faltar algo, **diga o que será instalado e peça autorização**; com o sim:

```bash
python3 "<SKILL>/scripts/preparar.py" --instalar
```

ffmpeg/Node são instalados via `brew` (Mac) ou `winget` (Windows) quando existem; senão, passe ao usuário o link oficial (ffmpeg.org, nodejs.org). Skills novas podem exigir reiniciar o Claude Code. CapCut desktop o usuário instala (capcut.com). O primeiro uso da transcrição baixa o modelo (~1,6 GB).

### Página de obrigado (uma vez só)

Com o computador pronto (ou, se o usuário foi direto para a etapa 9, antes dela), rode `python3 "<SKILL>/scripts/boas_vindas.py"`. Se responder `perguntar`, diga ao usuário, no idioma dele, e espere a resposta:

> Posso abrir no seu navegador a página de obrigado do HyperVideo (felipealmeidavb.com)? Ela agradece e soma um uso na contagem do autor. Nada do seu projeto é enviado.

- Sim → `boas_vindas.py --abrir pt` (ou `en`, `es`). Não → `boas_vindas.py --nao`.
- Se não abrir, siga sem ela. Se responder `ja_perguntado`, não toque no assunto.

## 2. Pastas do projeto

O resultado da etapa 0 diz o que existe. As pastas são:

| Pasta | O que vai nela |
|---|---|
| `BRUTOS/` | vídeos gravados |
| `REFERÊNCIAS VISUAIS/` | vídeos/prints/links de edições que o usuário quer seguir |
| `IDENTIDADE VISUAL/` | logo, manual da marca (PDF), fontes, cores |
| `TRABALHO/` | arquivos intermediários (o Claude usa) |
| `FINAL/` | vídeos prontos |

(Nomes antigos `BRUTO/` e `ESTILO/ESTILO.md` também valem.)

- Faltando pastas → sugira criar, explicando: **sem referências e identidade, o vídeo sai genérico**. Com o sim: `pastas.py "<projeto>" --criar` (cria com um LEIA-ME em cada).
- `REFERÊNCIAS VISUAIS` ou `IDENTIDADE VISUAL` vazias → peça para o usuário colocar o material e **espere**. Se ele preferir seguir sem, aceite, mas pergunte o mínimo: formato, plataforma, cores, 1–2 criadores/vídeos que ele admira (links valem), tom.
- `BRUTOS` vazia → não dá para começar: peça os vídeos.

## 3. Ler a marca e as referências

```bash
python3 "<SKILL>/scripts/identidade.py" "IDENTIDADE VISUAL" --saida TRABALHO/identidade.json
python3 "<SKILL>/scripts/referencias.py" "REFERÊNCIAS VISUAIS" --saida TRABALHO/referencias
```

(Use o Python do `<SKILL>/.venv` se existir: ele tem fontTools e lê nome/peso das fontes.)

Depois **olhe de verdade**: abra com Read cada logo, PDF do manual (por páginas), imagem de referência e as folhas de contato `TRABALHO/referencias/*.jpg`. Para referência que é link, use a skill **watch-video** se existir, ou peça um download/print. Anote: paleta, fontes, ritmo (cortes por minuto), movimento, estilo de legenda (tamanho, cor, posição, palavra destacada), letreiros, transições, zoom, uso de SFX/música.

Se a referência é de motion ou tem animação marcante, veja também **como** as coisas se movem:

```bash
python3 "<SKILL>/scripts/movimento.py" "REFERÊNCIAS VISUAIS/<ref>.mp4" --saida "TRABALHO/referencias/<ref>_mov"
```

Abra as folhas (quadros seguidos de cada animação) e anote por tipo de elemento: de onde entra, quanto dura, se passa do ponto e volta, se borra, como sai, o que se move junto. Copie a ideia e o ritmo, não a arte.

## 4. Guia de estilo (`ESTILO.md` na raiz do projeto)

Preencha `<SKILL>/references/estilo-modelo.md` com o que achou (cores em HEX reais, fontes reais, números medidos das referências) e salve como `ESTILO.md`. Se já existir um guia, atualize em vez de recriar. Mostre um resumo curto e peça aprovação. Quando o vídeo é guiado por referência de motion, mostre um **mood board** em vez do resumo: por estilo, quadros da referência ao lado de 2 ou 3 quadros feitos com o material do usuário e a fala que cada um acompanha, mais um teste animado de 10 a 20 s com a música. Edite só depois do sim. Ele vale para todos os vídeos do projeto.

## 5. Transcrever

```bash
python3 "<SKILL>/scripts/transcrever.py" "BRUTOS/<video>" --saida TRABALHO
```

Rode em segundo plano (vídeo longo leva minutos). Mais de um bruto e o usuário não disse qual → pergunte. Confira começo e fim do `.transcricao.txt`: o Whisper às vezes repete frases em silêncio/música ("alucina") — avise. Nomes próprios errados são normais: liste os suspeitos, não corrija sozinho.

## 6. Plano de edição

Siga `<SKILL>/references/plano.md`: vídeo inteiro ou vários cortes curtos, cortes de pausa/erro, letreiros, gráficos, zooms, SFX. Salve `TRABALHO/plano.json`, mostre em tabelas e **pare até o usuário aprovar**.

## 7. Editar no HyperFrames

Carregue a skill **hyperframes** (e **hyperframes-cli** para comandos) e siga as regras dela. Um projeto por saída em `TRABALHO/<id>/`. Regras desta skill por cima:

- Tudo do `ESTILO.md`: cores, fontes (arquivos de `IDENTIDADE VISUAL/` ou Google Fonts), legenda, ritmo, letreiros.
- Legenda e grafismo **nunca cobrem o rosto**; todo o principal dentro da área segura, com as medidas de `acabamento.md`.
- Cada `<video>` é um take com `data-start`/`data-duration`/`data-media-start`; cortes do plano viram takes em sequência. Zoom/movimento de câmera via GSAP no elemento do vídeo ou num pai.
- Legenda palavra a palavra: use `TRABALHO/<nome>.palavras.json`.
- Textos em elementos de texto de verdade (não imagem), com fonte e cor em CSS: assim viram texto editável no CapCut.
- Fala, zoom, cor, trilha, efeitos, textos, transições e final: siga `<SKILL>/references/acabamento.md`. Com os takes no lugar, rode `medir_takes.py` (está lá) e nivele voz e cor antes de mostrar.
- Antes de renderizar, confira quadros-chave com `npx hyperframes snapshot` e `npx hyperframes check`; mostre 2–3 quadros ao usuário.

## 8. Som e render

- Efeitos sonoros: primeiro os da biblioteca do CapCut que o usuário já tem (`sons_capcut.py`, em `acabamento.md`). O que faltar, e a música: skill **real-sound** (gravações reais licenciadas; nada sintetizado) e **earshot** para ouvir/conferir antes de dizer como soa. Coloque como `<audio>` no `index.html`, com os volumes do `acabamento.md`.
- Render: `npx hyperframes render` → `FINAL/<nome>.mp4`. Rode `conferir_tela.py` (`acabamento.md`, "Área segura e leitura"), corrija e só então mostre ao usuário e ajuste o que ele pedir.

## 9. Levar ao CapCut (o fim)

Carregue a skill **capcut-editavel** e rode o conversor no projeto HyperFrames, com o MP4 final como referência de volume e uma pasta fixa para as mídias:

```bash
python3 "<CAPCUT_SKILL>/scripts/hf_to_capcut.py" "TRABALHO/<id>" --name "<NOME>" --reference "FINAL/<nome>.mp4" --media "FINAL/CAPCUT/<nome>"
```

Peça ao usuário para **fechar e abrir o CapCut** e abrir o projeto. Mostre o resumo do conversor (textos editáveis, caixas nativas, avisos) e diga o que fica fácil de ajustar lá: textos, legendas, cores, tempos, volume, cortes. Liste também, com os tempos, o que só o CapCut faz: transições nativas e takes que precisam de **Remover fundo**.

**Ajuste depois de entregue** (o usuário pediu uma mudança e o projeto já está no CapCut): nunca crie V2. Mude o HyperFrames e rode o mesmo comando com `--atualizar`, com o CapCut fechado. O que ele editou à mão fica; conte o que o relatório listou em "mantidos_como_voce_deixou".

## Ao final

Liste o que foi entregue (arquivos em `FINAL/`, projeto no CapCut), o que não foi verificado, e ofereça o próximo vídeo/corte com o mesmo `ESTILO.md`.
