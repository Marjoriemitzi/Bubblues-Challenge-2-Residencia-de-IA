# Eval do NLU contra o golden v1

Gerado por `scripts/avaliacao/eval_llm.py nlu` em 2026-12-04T20:26:30+00:00 (commit `1e36648+local`, modelo `deepseek-flash`).

## Médias

| métrica | média | n |
|---|---:|---:|
| nlu_acao_correta | 1.00 | 30 |
| nlu_cadeira_rodas | 1.00 | 24 |
| nlu_categoria_nucleo | 1.00 | 24 |
| nlu_categorias_precisao | 1.00 | 24 |
| nlu_exatidao_campos | 0.99 | 24 |
| nlu_idoso | 1.00 | 20 |
| nlu_pet | 1.00 | 24 |
| nlu_raio_km | 1.00 | 24 |
| nlu_regiao | 1.00 | 24 |
| nlu_ruido | 0.96 | 24 |
| nlu_turno | 1.00 | 24 |
| nlu_valido | 1.00 | 30 |

## Por caso

### TC-30
> Academia ao ar livre ou quadra perto da UnB pra jogar vôlei no domingo de manhã.
- tudo certo

### TC-29
> Biblioteca silenciosa para estudar em grupo de manhã no Sudoeste.
- tudo certo

### TC-28
> Lugar para fazer piquenique e ver o pôr do sol no fim da tarde, num mirante ou parque, até 10 km.
- tudo certo

### TC-27
> Sorveteria em Águas Claras aberta até as 23h, num raio de 4 km.
- tudo certo

### TC-26
> Quero um restaurante subaquático com vista para o mar aqui em Brasília.
- tudo certo

### TC-25
> Quero contratar um encanador para consertar a pia da cozinha hoje.
- tudo certo

### TC-24
> Qualquer lugar.
- tudo certo

### TC-23
> Me indica uma padaria tranquila no Lago Sul pra tomar café da manhã com minha avó de 80 anos.
- tudo certo

### TC-22
> Quero jogar boliche com uns amigos de madrugada no sábado.
- tudo certo

### TC-21
> Preciso de um lugar com rampa e banheiro acessível para cadeirante, pode ser museu ou centro cultural, na Asa Norte, à tarde.
- tudo certo

### TC-20
> Um bar perto do metrô com música ao vivo, mas som moderado, pra ir sexta à noite.
- tudo certo

### TC-19
> Quero um parque em Taguatinga pra levar meu cachorro, no máximo a 2 km de casa.
- tudo certo

### TC-18
> Preciso urgente de um frete com caminhão baú e 2 carregadores para transportar meus móveis da Asa Norte até Taguatinga no próximo sábado.
- tudo certo

### TC-17
> Procuro uma cafeteria vegana com pista de patinação no gelo e música ao vivo na Asa Sul aberta às 03:30 da madrugada de segunda-feira.
- tudo certo

### TC-16
> Quero sair para algum lugar legal para espairecer ou encontrar gente, qualquer coisa bacana serve.
- tudo certo

### TC-15
> Lanchonete ou café cultural perto da universidade aberto até às 22h com clima jovem e opções de lanches rápidos e baratos.
- tudo certo

### TC-14
> Espaço com jardim florido ou orquidário com banquinhos à sombra para conversar e tomar uma água de coco na manhã de domingo.
- **nlu_ruido** = 0.00: esperado=['indiferente'] obtido='baixo'
- **nlu_exatidao_campos** = 0.83: 5/6 campos

### TC-13
> Quero comer sushi e comida japonesa fresca num restaurante agradável na Asa Sul com mesas coletivas ou tatames aconchegantes.
- tudo certo

### TC-12
> Quadra pública ou parque com mesas de ping-pong ou xadrez ao ar livre para encontrar parceiros de partida recreativa sem custo.
- tudo certo

### TC-11
> Quero um chá da tarde em ambiente muito discreto e pouco barulhento, com mesas espaçadas para conversar sem me sentir vigiado.
- tudo certo

### TC-10
> Parque ou praça pet friendly com cercado para cachorros, onde tutores costumam se reunir para deixar os pets brincarem e socializarem.
- tudo certo

### TC-09
> Ateliê comunitário ou centro de convivência público para oficina de cerâmica ou artesanato em grupo na parte da tarde.
- tudo certo

### TC-08
> Cinema de rua ou espaço exibidor de filmes alternativos com cafeteria integrada para debate pós-sessão com os outros participantes.
- tudo certo

### TC-07
> Restaurante com culinária saudável e vegetariana/vegana na Asa Norte, com espaço arejado e cardápio vegetal para um almoço de socialização.
- tudo certo

### TC-06
> Gostaria de uma praça gastronômica ou feirinha ao ar livre com música ambiente moderada no sábado à noite para interagir com novas pessoas.
- tudo certo

### TC-05
> Cafeteria com mesinhas externas e tomadas, onde seja comum ver pessoas estudando ou trabalhando em grupo com laptops.
- tudo certo

### TC-04
> Parque aberto com pistas planas e sombras de árvores para uma caminhada leve em grupo no início da manhã, seguido de conversa em banco de praça.
- tudo certo

### TC-03
> Um espaço silencioso e aconchegante para leitura em grupo e debate sobre livros de ficção científica, de preferência integrado a uma livraria ou centro cultural.
- tudo certo

### TC-02
> Procuro um lugar descontraído no final de tarde para encontrar um grupo pequeno para jogar jogos de tabuleiro ou bater papo tomando um suco ou cerveja artesanal.
- tudo certo

### TC-01
> Gostaria de um café calmo e tranquilo na Asa Sul, com boa acessibilidade para caminhar sem escadas, para conversar com pessoas da minha faixa etária pela manhã.
- tudo certo
