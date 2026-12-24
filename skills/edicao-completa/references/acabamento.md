# Acabamento

O que separa um vídeo montado de um vídeo editado. Os números vêm dos ajustes que um editor fez à mão no CapCut em vídeos entregues por esta skill (reels, depoimentos, vídeos de evento). Entregue assim já na primeira versão. O `ESTILO.md` do projeto manda mais.

## Medir

```bash
python3 "<SKILL>/scripts/medir_takes.py" "TRABALHO/<id>"
```

Só lê o projeto. Aplique o que fizer sentido e rode de novo: o que você aplicou não pode aparecer outra vez.

| Saída | O que fazer |
|---|---|
| `voz_fraca`, `data-automation` | Trecho de fala bem abaixo do resto. Cole o atributo pronto no take, entre aspas simples. Take que já tem curva vem sem sugestão: some o ganho na curva dele. |
| `sobra` | Silêncio de 0,4 s ou mais no take. Aperte o corte, menos quando for gesto ou movimento de câmera de propósito. |
| `sem_fala` | Vãos em que a trilha pode subir. |
| `amarelado`, `data-color-grading` | Take com luz mais quente que a do vídeo. Olhe o quadro: se parede, mesa ou papel estão amarelos, cole o atributo. `luz_do_video` acima de 1,15 quer dizer que o vídeo inteiro é quente: costuma ser o clima do lugar, só mude se o guia pedir. |

Na calibração, achou 5 de 6 trechos de voz fraca e concordou com o editor em 89% dos takes na cor. Ouça e olhe antes de aceitar.

## Fala

- O corte entra 0,1 a 0,17 s antes da primeira palavra. Pausa no meio da fala fica em ~0,15 s.
- Voz no mesmo nível do começo ao fim: trecho fraco sobe 8 a 12 dB, com rampa de menos de 0,1 s.

## Zoom

- Take de 2 s ou mais: zoom lento durante o take inteiro, de +15 a +40% (o comum é ~25%). Até 1,5 s, take parado. Zoom de 3 a 5% ninguém percebe.
- `tl.fromTo("#take3", {scale: 1}, {scale: 1.25, duration: 3.2, ease: "none"}, 7.4)`, com a duração e o início do take e o `transformOrigin` no rosto.

## Cor

- Corrija take a take, nunca com um filtro único por cima de tudo. Takes do mesmo lugar recebem a mesma correção.
- Material que já veio tratado não leva filtro.

## Trilha

- Fica 13 a 18 dB abaixo da voz. Nos vãos sem fala e na tela final sobe ~15 dB, em 0,3 a 0,5 s, e desce de novo antes da próxima palavra.
- No HyperFrames, `data-volume` é o nível alto e a curva abaixa a trilha enquanto alguém fala (0,18 = −15 dB; `t` conta do início do `<audio>`):

  ```html
  <audio src="assets/trilha.mp3" data-start="0" data-duration="40" data-volume="0.6"
         data-automation='{"version":1,"lanes":[{"target":"volume","points":[{"t":0,"v":0.18},{"t":4.6,"v":0.18},{"t":5,"v":1},{"t":6.8,"v":1},{"t":7.2,"v":0.18}]}]}'></audio>
  ```

- `data-volume` = 10^((`nivel_da_fala_db` − `mean_volume`) / 20). O `mean_volume` da trilha sai de `ffmpeg -i trilha.mp3 -af volumedetect -f null -`.
- Emenda de duas trilhas: fade de 1 s em cada ponta, uma por cima da outra.

## Corte na batida

Quando a trilha conduz o vídeo (motion, case, abertura, evento):

```bash
python3 "<SKILL>/scripts/batida.py" "TRABALHO/<id>/assets/trilha.mp3" --saida TRABALHO/batida.json --projeto "TRABALHO/<id>"
```

- Dá o andamento, os tempos e os compassos, e lista as entradas que estão perto de um tempo mas fora dele. Troca de estilo ou de bloco vai no começo de compasso; corte, entrada de letreiro e efeito vão no tempo.
- **A fala manda.** Só mova um corte dentro da pausa: nunca corte palavra nem descole a legenda da voz para acertar a batida. Grafismo que nasce de uma palavra entra na palavra.
- Se o programa avisar que a batida é fraca, não corte por ela.

## Efeitos sonoros

- Quem usa o CapCut já tem uma boa biblioteca. Veja o que está baixado no computador e leve para o projeto:

  ```bash
  python3 "<CAPCUT_SKILL>/scripts/sons_capcut.py" --max-dur 3
  python3 "<CAPCUT_SKILL>/scripts/sons_capcut.py" --usar <id> --para "TRABALHO/<id>/assets/sfx"
  ```

  Na timeline ele entra como efeito da biblioteca. Mantenha o arquivo `.capcut.json` ao lado do som. Os arquivos seguem a licença do CapCut: não distribua fora do vídeo.
- Falta um tipo de som → peça ao usuário para pôr um no CapCut (Áudio → Efeitos sonoros) em qualquer projeto e salvar, ou use **real-sound**. Nunca sintetize efeito em código.
- Clique ou pop 1 quadro antes de cada palavra de destaque. Whoosh ~0,3 s antes do corte.
- Sem riser nem impacto de trailer, a não ser que o guia peça.

## Área segura e leitura

No Reels (1080×1920) os botões e a legenda do aplicativo cobrem as bordas. Fica livre:

| | |
|---|---|
| topo | y ≥ 250 |
| base | y ≤ 1500 |
| esquerda | x ≥ 70 |
| direita | x ≤ 1025 até y = 860; daí para baixo x ≤ 887 (botões) |

- **Dentro**, o tempo todo em que estiver parado: texto, legenda, contador, produto apresentado, ícone com significado, balão, rosto. **Pode sair**: fundo, estrela, desfoque, palavra-eco, mão, corpo.
- Círculo, seta e contorno desenhados não cruzam letra, menos ainda da mesma cor. Texto sobre imagem clara ou cheia ganha fundo, sombra ou outra posição.
- Confira antes de mostrar, com o vídeo já renderizado:

  ```bash
  python3 "<CAPCUT_SKILL>/scripts/conferir_tela.py" "TRABALHO/<id>" --video "FINAL/<nome>.mp4"
  ```

  Marque no HTML o que não é texto mas é principal com `data-principal="produto"`, e o texto que é só enfeite com `data-enfeite`. Corrija o que estiver fora. Nos avisos de leitura, olhe o quadro: texto atrás da pessoa ou em transição pode ser de propósito. Abra `TRABALHO/<id>/capcut/area_segura.jpg` para ver rosto e produto, que o programa não reconhece.
- As medidas são do Reels. Para outra rede, pergunte ou meça e passe `--area`.

## Texto e grafismo

- Palavra grande vai no espaço livre acima da cabeça e sai da legenda pequena naquele momento, para não aparecer duas vezes.
- Enumeração: um item por vez, na hora em que é dito. Selos de dados: juntos, por ~7 s.
- Palavra atrás da pessoa: não renderize recorte. Deixe a palavra na frente e diga na entrega em qual take ela vai para trás. No CapCut, é duplicar o take por cima do texto e usar **Remover fundo**.

## Transições

- Corte seco é o padrão. Não imite transição com quadros-chave (chicote de zoom ou de deslize): no CapCut isso vira um monte de pontos soltos.
- Onde o guia pede transição, deixe o corte seco e liste os pontos na entrega, para o usuário aplicar a nativa do CapCut: ~0,5 s entre takes; flash de filme de ~1 s só em virada de bloco ou no encerramento.

## Final

- Imagem e grafismo somem juntos em 0,5 s. A trilha sai em ~1 s e termina ~0,4 s depois da imagem.
- Nenhum fade abaixo de 0,07 s: o CapCut apaga os menores que 1 quadro.
