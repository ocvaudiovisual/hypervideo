# Plano de edição

O plano vira roteiro que o usuário aprova **antes** de qualquer trabalho pesado. Plano errado custa minutos; edição feita em cima dele custa horas. Este passo só planeja: não renderiza, não corta, não anima.

## Material

- Transcrição: `TRABALHO/<nome>.frases.json` (e `.transcricao.txt`, `.palavras.json`).
- Guia de estilo: `ESTILO.md` na raiz do projeto. Ele manda mais que os padrões daqui.
- Candidatos automáticos a corte (só ponto de partida — leia o contexto antes de aceitar):

  ```bash
  python "<skill>/scripts/candidatos.py" "TRABALHO/<nome>" --pausa 1.5
  ```

## 1. Entender o assunto

Leia a transcrição inteira. Anote tema, público e blocos (abertura, tópicos, fechamento). Letreiros e gráficos reforçam blocos; não espalhe ao acaso.

## 2. Que vídeo(s) sai(em) daqui

- **Vídeo inteiro editado** (YouTube, aula, podcast): o bruto todo, limpo.
- **Vários cortes curtos** (Reels/Shorts/TikTok): escolha trechos que se sustentam sozinhos — começam com gancho forte nos 3 primeiros segundos, têm uma ideia completa e terminam numa frase de fechamento. Duração do guia (padrão 30–60 s). Dê a cada corte número, título, início/fim e o gancho.

Se o usuário não disse qual, pergunte junto com o formato (vertical 9:16, horizontal 16:9, quadrado 1:1, 4:5).

## 3. Cortes dentro do trecho

- **pausa**: silêncio acima do guia (padrão 1,5 s em vídeo longo, 0,4 s em corte curto); deixe 0,2–0,3 s de respiro.
- **repeticao**: mesma ideia duas vezes seguidas; fica a melhor (em geral a última).
- **retomada**: frase começada, interrompida e recomeçada.
- **erro**: tropeço, tosse, "corta isso", ajuste de câmera, conversa fora.
- **enrolacao**: trecho que não acrescenta (sugira com cuidado e diga por quê).

Tempos exatos, tirados da transcrição.

## 4. Elementos visuais

- **letreiro**: nome e cargo, título de bloco, frase de efeito, termo técnico.
- **grafico**: números, comparações, porcentagens, evolução no tempo.
- **lista**: quando a fala enumera.
- **zoom**: ênfase, emoção, piada, ponto-chave — com moderação.
- **broll**: imagem de apoio quando a fala cita algo visual (só se houver material ou o usuário topar gerar/buscar).
- **sfx**: onde um som reforça (entrada de letreiro, virada, impacto). O desenho fino do som vem depois.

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
