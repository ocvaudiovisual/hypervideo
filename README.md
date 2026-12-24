# HyperVideo

**Edição de vídeo com o Claude, do vídeo bruto ao projeto editável no CapCut desktop (Windows e Mac).** Plugin para o [Claude Code](https://claude.com/claude-code).

[English](README.en.md)

Você coloca o vídeo gravado numa pasta e pede ao Claude: *"edita esse vídeo"*. Ele:

1. **prepara o computador**: instala o que falta (ffmpeg, Node, [HyperFrames](https://hyperframes.heygen.com), skills de som real, transcrição), sempre pedindo sua autorização;
2. **organiza o projeto**: sugere as pastas `BRUTOS`, `REFERÊNCIAS VISUAIS` e `IDENTIDADE VISUAL` e pede o material, porque sem referência o vídeo sai genérico;
3. **lê sua marca e suas referências**: cores do logo, fontes, manual, ritmo e estilo de legenda dos vídeos que você gosta, como cada animação se move, e monta um guia de estilo (`ESTILO.md`) para você aprovar;
4. **transcreve** localmente, grátis e offline;
5. **planeja** cortes, letreiros, gráficos, zooms e efeitos sonoros, vídeo inteiro ou vários cortes curtos (Reels/Shorts), e espera sua aprovação;
6. **edita** no HyperFrames seguindo o guia, com os sons da biblioteca do CapCut que você já baixou ou gravações reais, cortes na batida quando a música conduz; antes de mostrar, nivela voz e cor e confere se os textos estão na área segura do Reels e dão para ler;
7. **entrega** o MP4 e um **projeto no CapCut com tudo editável** para os ajustes finos. Pediu mudança depois? Ele atualiza **o mesmo projeto**, sem apagar o que você editou à mão.

Já tem um vídeo pronto feito em HyperFrames? Ele pula direto para o passo 7.

### No CapCut

- **Textos e legendas** viram texto nativo do CapCut, com a mesma fonte, peso, cor, tamanho, posição, rotação e tempo.
- **Etiquetas de cor sólida** viram o fundo nativo do texto e crescem junto com ele.
- **Todos os takes** entram na timeline, em sequência, sobrepostos ou em janela. Zoom, panorâmica, rotação e fusões viram quadros-chave; recorte, volume, temperatura de cor e fades também vão.
- **Grafismos animados**, fundos, molduras e logos viram camadas transparentes.
- **Efeitos sonoros e música** viram um clipe por som, com o volume igual ao do vídeo final. Onde a música sobe e desce, vão os quadros-chave.
- **Fontes** são baixadas ou geradas e instaladas sozinhas.
- Funciona em qualquer formato: vertical, horizontal ou quadrado.

## Instalação

Precisa do [Claude Code](https://claude.com/claude-code), do [CapCut desktop](https://www.capcut.com) e do Python 3.9+ ([python.org](https://www.python.org); no Windows: `winget install -e --id Python.Python.3.12`). O resto o instalador oferece.

**Opção 1: plugin do Claude Code.** No Claude Code:

```
/plugin marketplace add ocvaudiovisual/hypervideo
/plugin install hypervideo@hypervideo
```

Depois peça *"prepare a edição de vídeo"*: o Claude confere e instala o resto.

**Opção 2: instalador.**

Windows (PowerShell):

```powershell
git clone https://github.com/ocvaudiovisual/hypervideo "$env:USERPROFILE\hypervideo"
powershell -ExecutionPolicy Bypass -File "$env:USERPROFILE\hypervideo\install.ps1"
```

Mac / Linux:

```bash
git clone https://github.com/ocvaudiovisual/hypervideo ~/hypervideo && ~/hypervideo/install.sh
```

O instalador copia as skills para `~/.claude/skills`, mostra o que falta e pergunta antes de instalar.

**Opção 3: [skills CLI](https://github.com/vercel-labs/skills)** (Claude Code e outros agentes):

```bash
npx skills add ocvaudiovisual/hypervideo -g -a claude-code -s '*' -y
```

## Uso

Numa pasta nova para o projeto, peça ao Claude:

> quero editar um vídeo para Reels

Ou, com um vídeo já feito em HyperFrames:

> manda esse vídeo pro CapCut editável com o nome "MEU VÍDEO"

Depois de gerar o projeto, **feche e abra o CapCut**: ele só enxerga projetos e fontes novas ao iniciar.

## O que vem junto

| Skill | Faz |
|---|---|
| `edicao-completa` | o fluxo inteiro: preparar, pastas, identidade, referências, guia de estilo, transcrição, plano, edição, som, render, CapCut |
| `capcut-editavel` | converte um projeto HyperFrames num projeto editável do CapCut |

Instaladas à parte, dos autores oficiais: skills do HyperFrames (`heygen-com/hyperframes`) e de som (`leonxlnx/earshot`: real-sound e earshot).

## Limites

- No CapCut, a revelação palavra a palavra da legenda vira o efeito de entrada do CapCut.
- Contadores (0→100), textos em movimento contínuo e caixas com contorno, brilho ou gradiente continuam na camada de vídeo e não crescem com o texto.
- Cantos arredondados de uma janela de vídeo viram canto reto; de cor, só a temperatura vai (o conversor avisa quando havia mais).
- O limitador final do áudio não vai junto.

## Privacidade

Na primeira vez, o Claude pergunta se pode abrir uma página de obrigado (felipealmeidavb.com/hypervideo/obrigado). Ela agradece e soma um uso, sem nome, e-mail nem nada do seu projeto. Se você disser não, ela não abre e ele não pergunta de novo.

## Avisos

- O formato do projeto do CapCut não é público. A conversão foi feita por engenharia reversa (testada no CapCut 9.9) e uma atualização do CapCut pode quebrar algo. O diagnóstico avisa quando a versão é diferente da testada.
- **Windows:** implementado e pensado para Windows, mas ainda **não testado num PC**. Se algo der errado, abra uma issue com a saída de `skills/edicao-completa/scripts/preparar.py`.
- O conversor só **cria** projetos novos no CapCut e faz backup da lista de projetos (`root_meta_info.json.bak-capcut-editavel`) antes de mexer.
- A transcrição baixa um modelo de ~1,6 GB no primeiro uso.

## Licença

- **Código:** MIT.
- **Fonte Montserrat** (`skills/capcut-editavel/fonts/`): SIL Open Font License 1.1, ver `OFL.txt` na mesma pasta.
- CapCut, HyperFrames e Claude são marcas de seus donos. O HyperVideo é independente: não é um produto da HeyGen (HyperFrames), da ByteDance (CapCut) nem da Anthropic (Claude).
