---
name: capcut-editavel
description: Transforma um vídeo feito em HyperFrames (index.html + compositions/) num projeto do CapCut desktop (Windows ou Mac) totalmente editável — textos fixos e legendas viram TEXTO NATIVO do CapCut (mesma fonte, cor, tamanho, posição, rotação e tempo), caixas de cor sólida atrás dos textos viram o fundo nativo do texto, todos os takes (em sequência, sobrepostos ou em janela) ficam com escala/posição/rotação/opacidade em quadros-chave, recorte e fades, cenas animadas e o resto do index (fundos, molduras, logos) viram camadas transparentes, efeitos sonoros e música viram clipes. Funciona com qualquer estilo e formato (vertical, horizontal, quadrado). Use sempre que o usuário pedir para "mandar/transferir/exportar para o CapCut", "deixar editável no CapCut", "abrir a timeline no CapCut", "editar legenda/texto/grafismo no CapCut", ou "send/export this HyperFrames video to CapCut" / "make it editable in CapCut".
---

# CapCut editável (HyperFrames → CapCut)

`<SKILL>` = pasta desta skill (a "Base directory" mostrada quando ela carrega; instalada à mão fica em `~/.claude/skills/capcut-editavel`). Mac: `python3`; Windows: `python`.

Gera um projeto novo na lista do CapCut desktop a partir do projeto HyperFrames de um vídeo pronto, de qualquer estilo de edição e formato.

## Antes da primeira vez

Rode o diagnóstico e resolva o que aparecer como ERRO:

```bash
python "<SKILL>/scripts/check.py"
```

Ele confere Python, fontTools, Node, ffmpeg, as peças do HyperFrames (Chrome, puppeteer, GSAP), a instalação e a versão do CapCut, a pasta de projetos e se o CapCut grava projetos em JSON aberto. Se faltar fontTools, rode `edicao-completa/scripts/preparar.py --instalar` (ou o instalador do pacote), que cria o `.venv` da skill; o conversor usa esse `.venv` sozinho.

## Como rodar

```bash
python "<SKILL>/scripts/hf_to_capcut.py" "<pasta do projeto HyperFrames>" \
  --name "<NOME NO CAPCUT>" [--media "<pasta fixa das mídias>"] [--reference "<MP4 final>"]
```

| Opção | Para quê |
|---|---|
| `--name` | nome do projeto na lista do CapCut (obrigatório; se já existir, o script para, a não ser com `--atualizar`) |
| `--atualizar` | muda o projeto que já existe com esse nome, sem perder o que foi editado à mão (veja abaixo) |
| `--media` | pasta onde ficam vídeo, camadas e sons do projeto. **Não mover/apagar depois** (o CapCut aponta para ela). Padrão: `<projeto>/capcut/midias` |
| `--reference` | MP4 final renderizado: mede a loudness e ajusta o volume de todos os clipes para soar igual. Passe sempre que existir |
| `--target-lufs` | alternativa ao `--reference` (ex.: `-14`) |
| `--no-native-boxes` | deixa todas as caixas atrás dos textos na camada de vídeo |
| `--force-render` | renderiza de novo todas as camadas (padrão: só as que mudaram) |

- Se o projeto tiver um `build.py` (ou similar) que gera `index.html`/`compositions`, rode antes.
- Leva ~1 min por cena para renderizar; o resto é rápido.
- Depois: **feche e abra o CapCut** (ele só lê projetos e fontes novas ao iniciar) e abra o projeto na tela inicial.
- Para conferir: player em tela cheia em alguns tempos, comparando com o MP4 final.
- Ao terminar, mostre ao usuário o resumo que o script imprime (textos nativos, caixas nativas e por que outras ficaram no vídeo, ganho de volume, fontes instaladas).
- Textos grandes ou pequenos demais num projeto já criado: `python "<SKILL>/scripts/ajustar_textos.py" "<NOME>" --fator 0.7 [--legenda 5]`, com o CapCut fechado. Guarda o original em `.bak-ajuste`.

## Ajustar um projeto já entregue

Mude o HyperFrames e rode o mesmo comando com `--atualizar`, **com o CapCut fechado**. Não crie outro projeto.

- Só o que mudou no HyperFrames desde a última geração é levado; o resto fica como está no CapCut. Se o usuário mexeu na mesma coisa, fica a versão dele. O que ele apagou continua fora.
- Uma cópia do projeto vai antes para `<projeto>/capcut/copias/`. Mostre o relatório "atualizacao": o que mudou, entrou, saiu e o que ficou como ele deixou.
- Use os mesmos `--media` e `--reference` da criação e não apague `<projeto>/capcut/base_<NOME>.json`: é por ele que o script sabe o que mudou. Projeto criado antes da versão 1.2 não tem esse arquivo: crie com outro nome uma vez.
- Dê `id` aos textos e aos `<audio>`: sem `id`, trocar a ordem dos elementos parece troca de conteúdo. Um clipe que o usuário dividiu recebe a mudança só na primeira parte.
- As camadas de vídeo são refeitas no mesmo arquivo; posição e corte delas no CapCut ficam.

## O que vai para a timeline

| No vídeo | No CapCut | Editável |
|---|---|---|
| Cada `<video>` do index (+ áudio, `data-media-start`, volume e curva de volume, `muted`, fades, temperatura de cor) | um clipe por take; os que se sobrepõem vão em faixas de cima, na mesma ordem de pintura do HTML | corte, volume, tudo |
| Movimento de câmera (zoom, panorâmica, rotação, fusão por opacidade), em qualquer elemento pai | quadros-chave de escala, posição, rotação e opacidade (simplificados) | tudo |
| Take dentro de janela (`overflow:hidden`, `clip-path`) | recorte do CapCut | recorte |
| Resto do index (fundo, moldura, logo, escurecimento) | uma camada **atrás** e/ou uma **na frente** dos takes; PNG se for parada, vídeo transparente se animar; a de trás é descartada se os takes cobrem a tela o tempo todo | mover, apagar |
| Cada cena animada (e a camada da legenda) | vídeo transparente (ProRes 4444) **sem os textos editáveis**; vira PNG se for parada e some se só tinha texto | mover, cortar, apagar |
| Textos fixos (títulos, selos, nomes, rótulos, carimbos inclinados) | **texto nativo**, mesma fonte/peso/cor/tamanho/posição/rotação, entrada com preset do CapCut (Fade-in, Pequeno salto, Deslizar para cima) | tudo |
| Caixa de cor sólida atrás de um texto (etiqueta, pílula sem contorno) | **fundo nativo do texto** — cresce junto quando o texto muda | cor, opacidade, cantos, folga |
| Caixas com contorno de outra cor, sombra/brilho, gradiente, ícone dentro, caixa que se mexe sozinha ou mais justa que o mínimo do CapCut | continuam na camada de vídeo | reexportar a camada |
| Textos animados (contagem 0→N, texto que desliza/cresce o tempo todo) | continuam na camada de vídeo | reexportar a camada |
| Legenda (cada linha) | texto nativo por linha; palavra destacada troca de cor quando a caixa de destaque entra | tudo |
| Sombra ou brilho do texto (`text-shadow`) | **sombra nativa** com a mesma cor; várias sombras viram uma só, com força ajustada por medição | cor, opacidade, desfoque, distância |
| Efeitos sonoros e música (`<audio>`) | um clipe por som, com tempo, ponto de início, volume, curva de volume em quadros-chave e fades | tudo |

Fontes: qualquer família usada nas composições. O script procura o arquivo no projeto, no computador e, se faltar, no Google Fonts; gera uma versão ESTÁTICA por peso (o CapCut desenharia fonte variável no peso mais fino) e instala na pasta de fontes do usuário (Windows: registra também). Família não encontrada cai na Montserrat (vem junto, licença OFL).

## Limites (avisar o usuário)

- Caixas que ficaram no vídeo não crescem com o texto.
- A revelação palavra a palavra da legenda e o desfoque de entrada viram o preset de entrada do CapCut.
- Cantos arredondados de uma janela de vídeo viram canto reto (o recorte do CapCut é retangular) — dá para pôr uma máscara à mão.
- Filtro de cor CSS e `object-fit: fill` (esticado) não vão. Volume animado no GSAP também não: use `data-automation`, de que vai só o volume. Do `data-color-grading` vai só a temperatura. O script avisa em todos os casos.
- Fade menor que 1 quadro some quando o CapCut salva: use 0,07 s ou mais.
- Movimento com curva (ease) vira trechos retos entre quadros-chave próximos — igual a olho, mas com mais pontos.
- O limitador final do mix não vai junto (o script avisa se os picos podem distorcer).
- O formato do projeto do CapCut é fechado (descoberto por engenharia reversa); uma atualização do CapCut pode exigir recalibrar.
- Windows: caminhos, fontes e formato implementados com base no mesmo formato de projeto (os projetos do CapCut são os mesmos entre Mac e Windows), mas ainda **sem teste num PC**. A camada transparente usa ProRes 4444; se o CapCut do Windows mostrar fundo preto nas camadas, avise.

- Contorno feito com várias `text-shadow` sem desfoque não vai: a sombra nativa é uma só.
- Opacidade parada de um texto (`opacity: .6`) não vai: ele entra opaco.

## Manutenção

- `scripts/check.py` — diagnóstico (e lista de versões testadas, `TESTED`).
- `scripts/hf_env.mjs` — acha puppeteer-core, Chrome headless e GSAP que o HyperFrames já baixou (Mac/Windows/Linux). Sobrescreva com `HF_CHROME` / `HF_NODE_MODULES`.
- `scripts/extract_text.mjs` — abre cada composição no Chrome headless, avança a 15 fps e grava por bloco de texto: caixa das letras, estilo por trecho (família/peso/cor), rotação, quando aparece/some, como entrou, trocas de cor, a caixa atrás e se ela pode virar fundo nativo. Classifica `fixo` / `animado:contagem` / `animado:movimento` / `legenda`.
- `scripts/juntar.py` — junta base, versão nova e projeto do usuário no `--atualizar`; `python juntar.py` roda o autoteste. Depende dos ids estáveis de `capcut_lib.key`.
- `scripts/conferir_tela.py` — área segura e leitura dos textos (as regras estão em `edicao-completa/references/acabamento.md`).
- `scripts/sons_capcut.py` — sons da biblioteca do CapCut já baixados; só lê os projetos.
- `scripts/fonts.py` — famílias → arquivos estáticos instalados.
- `scripts/extract_index.mjs` — abre o `index.html` no Chrome headless (mídia bloqueada) e grava, a 15 fps, a caixa na tela, rotação, opacidade e área visível de cada `<video>`, mais a ordem de pintura e o que sobra no index (atrás/na frente dos takes).
- `scripts/hf_to_capcut.py` — lê `index.html`, roda os extratores, grava `capcut__atras.html`/`capcut__frente.html` (index sem takes, sons e cenas), grava `compositions/<id>__cc.html` (texto editável transparente, caixas nativas sem fundo), renderiza `--format mov`, ajusta volume e monta o projeto.
- `scripts/capcut_lib.py` — escreve o projeto: clona segmentos/materiais (`templates/pieces.json`) e a pasta-esqueleto (`templates/skeleton`) com ids novos. Regras do CapCut: `draft_info.id` == id da timeline principal (`Timelines/project.json`), ids únicos, entrada em `root_meta_info.json` (backup `.bak-capcut-editavel`). Quadro-chave usa o tempo da MÍDIA. Pasta de projetos: Mac `~/Movies/CapCut/User Data/Projects/com.lveditor.draft` (ou a da App Store), Windows `%LOCALAPPDATA%\CapCut\User Data\Projects\com.lveditor.draft`; `CAPCUT_DRAFTS_DIR` sobrescreve.
- Calibração (`templates/calibration.json`, CapCut 9.9): fonte px = 5.17 × size × (W/1080) × (H/1920)^0.27 (o tamanho do texto depende do formato do quadro; medido em 9:16, 1:1, 4:3 e 16:9); letras = letter_spacing × 1.204 × fonte; linha = (1.21 + line_spacing × 1.209) × fonte; fundo: folga = (0.24 + 1.215 × background_width/height) × fonte de cada lado; cantos: background_round_radius 1 = metade do menor lado. Temperatura: em `temperature`, medida no CapCut 10. Sombra: em `shadow`, medida no CapCut 10. O molde de texto não pode ter marcas de legenda automática (`recognize_task_id`, `group_id`, `add_type` 1): com elas o CapCut não toca a animação do texto. Para recalibrar o texto: projeto com "HH" de tamanho conhecido (e fundos com valores conhecidos) sobre uma cor lisa, medir no player em tela cheia.
- Se o CapCut mudar o formato e o projeto não abrir: compare `draft_info.json`/`Timelines/project.json` de um projeto feito à mão na versão nova e atualize `templates/pieces.json` + `templates/skeleton` (sem dados pessoais: caminhos, device_id, nomes).
- Testes: `example/` (vertical, um take com zoom, título, legenda) e `example-horizontal/` (16:9, dois takes com fusão, panorâmica, janela com b-roll, logo, lower third, música com fade, curva de volume na voz e na música, temperatura de cor). Rode `make_assets.py` de cada um e converta.
