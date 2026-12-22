# Plano de edição

O plano vira roteiro que o usuário aprova **antes** de qualquer trabalho pesado. Plano errado custa minutos; edição feita em cima dele custa horas. Este passo só planeja: não renderiza, não corta, não anima.

## Material

- Transcrição: `TRABALHO/<nome>.frases.json` (e `.transcricao.txt`, `.palavras.json`).
- Guia de estilo: `ESTILO.md` na raiz do projeto. Ele manda mais que os padrões daqui.
- Candidatos automáticos a corte (só ponto de partida — leia o contexto antes de aceitar):

  ```bash
  python "<skill>/scripts/candidatos.py" "TRABALHO/<nome>" --pausa 0.2
  ```

  Bruto longo: comece com `--pausa 1.5`. Depois de escolher os trechos, pegue as pausas curtas deles em `TRABALHO/<nome>.silencios.json`, que lista tudo a partir de 0,2 s.

## 1. Entender o assunto

Leia a transcrição inteira. Anote tema, público e blocos (abertura, tópicos, fechamento). Letreiros e gráficos reforçam blocos; não espalhe ao acaso.

## 2. Que vídeo(s) sai(em) daqui

- **Vídeo inteiro editado** (YouTube, aula, podcast): o bruto todo, limpo.
- **Vários cortes curtos** (Reels/Shorts/TikTok): escolha trechos que se sustentam sozinhos — começam com gancho nos 3 primeiros segundos, têm uma ideia completa e terminam numa frase de fechamento. Duração do guia (padrão 30–60 s). Dê a cada corte número, título, início/fim e o gancho.

**Gancho**: a frase mais concreta e vivida da fala (uma dor, uma cena, em geral em 1ª pessoa), mesmo que esteja no fim do bruto. Não use a conclusão nem a moral. Fora também a pergunta de quem entrevista, o preâmbulo e o "né?".

Se o usuário não disse qual, pergunte junto com o formato (vertical 9:16, horizontal 16:9, quadrado 1:1, 4:5).

## 3. Cortes dentro do trecho

- **pausa**: silêncio de 0,2 s ou mais; deixe ~0,15 s de respiro. Só fica mais quando é gesto ou movimento de câmera de propósito (~0,5 s), ou quando o guia pede fala mais solta (aula, podcast).
- **repeticao**: mesma ideia duas vezes seguidas; fica a melhor (em geral a última).
- **retomada**: frase começada, interrompida e recomeçada.
- **erro**: tropeço, tosse, "corta isso", ajuste de câmera, conversa fora.
- **enrolacao**: trecho que não acrescenta (sugira com cuidado e diga por quê).

Tempos exatos, tirados da transcrição. O corte entra 0,1 a 0,17 s antes da primeira palavra.

No Mac com chip Apple, `python3 "<skill>/scripts/limpar_falas.py" "BRUTOS/<video>" <início> <fim>` (em segundos) já devolve os trechos a manter, sem muletas, gaguejos e pausas. Precisa do pacote `mlx-whisper`: peça autorização para instalar.

## 4. Elementos visuais

- **letreiro**: nome e cargo (confirme com o usuário quem é quem), título de bloco, termo técnico, palavra grande. A palavra grande diz o benefício concreto, não a expressão de efeito.
- **grafico**: números, comparações, porcentagens, evolução no tempo. Em tela cheia, só depois de a pessoa aparecer falando, em cima da palavra.
- **lista**: quando a fala enumera.
- **zoom**: lento em todo take de 2 s ou mais; take de até 1,5 s fica parado.
- **broll**: imagem de apoio quando a fala cita algo visual (só se houver material ou o usuário topar gerar/buscar). Varie pessoas e takes, e não amplie take vertical para encher quadro horizontal.
- **depoimento** em vídeo dinâmico: só a frase mais forte (1,7 a 4,4 s), com ~2 s de rosto e depois imagem de apoio.
- **trilha**: onde ela sobe (vãos sem fala, tela final) e onde troca.
- **sfx**: onde um som reforça (entrada de letreiro, virada, impacto). O desenho fino do som vem depois.

Tamanhos, volumes e tempos de cada um: `acabamento.md`.

Na descrição, o texto exato que aparece na tela e o porquê.

## 5. Salvar TRABALHO/plano.json

```json
{
  "video": "BRUTOS/IMG_0001.MOV",
  "transcricao": "TRABALHO/IMG_0001.frases.json",
  "formato": "vertical 9:16",
  "assunto": "uma frase",
  "resumo": "3–5 linhas",
  "status": "aguardando_aprovacao",
  "saidas": [
    {"id": "V1", "titulo": "…", "inicio": "00:01:10.000", "fim": "00:01:52.400", "gancho": "…",
     "cortes": [{"id": "C1", "tipo": "pausa", "inicio": "…", "fim": "…", "motivo": "…"}],
     "elementos": [{"id": "E1", "tipo": "letreiro", "inicio": "…", "fim": "…", "descricao": "…", "texto": "…"}]}
  ]
}
```

Vídeo inteiro = uma saída só, do começo ao fim.

## 6. Mostrar e pedir aprovação

Em tabelas no chat: assunto/resumo; saídas (ID · título · duração · gancho); cortes; elementos. Pergunte o que aprovar (tudo, tudo menos alguns IDs, ajustes). **Pare e espere.** Ajustes → atualize e mostre só o que mudou. Aprovado → `status: "aprovado"`, sem os itens recusados.
