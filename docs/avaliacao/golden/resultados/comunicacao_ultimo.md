# Eval do COMUNICACAO contra o golden v1

Gerado por `scripts/avaliacao/eval_llm.py comunicacao` em 2026-12-04T20:33:59+00:00 (commit `1e36648+local`, modelo `deepseek-flash`).

## Médias

| métrica | média | n |
|---|---:|---:|
| com_abertura_direta | 1.00 | 17 |
| com_avisos | 1.00 | 11 |
| com_concisao | 1.00 | 17 |
| com_fundamentada | 1.00 | 17 |
| com_lugares_na_ordem | 1.00 | 17 |
| com_similaridade_referencia | 0.95 | 17 |
| com_usou_llm | 1.00 | 17 |
| juiz_avisos | 1.00 | 17 |
| juiz_clareza | 1.00 | 17 |
| juiz_cobertura | 0.99 | 17 |
| juiz_fidelidade | 0.99 | 17 |
| juiz_media | 0.99 | 17 |
| juiz_tom | 1.00 | 17 |
| juiz_vs_referencia | 0.47 | 17 |

## Por caso

### TC-15
> Lanchonete ou café cultural perto da universidade aberto até às 22h com clima jovem e opções de lanches rápidos e baratos.
- com_similaridade_referencia = 0.96 · juiz_media = 1.00
- **juiz_vs_referencia** = 0.50: igual: Mesma estrutura e conteúdo da referência, com o aviso de horário um pouco mais detalhado ao nomear os locais.

<details><summary>texto do modelo</summary>

Subway, a 0,08 km: lanchonete de sanduíches. https://www.openstreetmap.org/node/10236270111

Starbucks, a 0,32 km: café, cafeteria. https://www.openstreetmap.org/node/9577464680

Sabor do Café, a 0,71 km: lanchonete. https://www.openstreetmap.org/node/6247734224

Sobre o horário: não foi possível confirmar no OpenStreetMap o horário pedido, até 22h, para Subway, Starbucks e Sabor do Café. Vale confirmar com o local antes de ir.

</details>

### TC-14
> Espaço com jardim florido ou orquidário com banquinhos à sombra para conversar e tomar uma água de coco na manhã de domingo.
- com_similaridade_referencia = 0.94 · juiz_media = 1.00
- **juiz_vs_referencia** = 0.50: igual: Mesma estrutura e conteúdo essencial da referência; apenas redação levemente diferente, sem perda de qualidade.

<details><summary>texto do modelo</summary>

Área verde, a 0,76 km. É um jardim. https://www.openstreetmap.org/way/551056721

Praça Galeria, a 0,67 km. É um parque. https://www.openstreetmap.org/way/555952785

Parque Ana Lídia, a 1,41 km. É um parque. https://www.openstreetmap.org/way/227022746

Sobre o horário: não foi possível confirmar no OpenStreetMap o horário pedido, "manhã", para nenhum desses lugares. Vale confirmar com o local antes de ir.

</details>

### TC-13
> Quero comer sushi e comida japonesa fresca num restaurante agradável na Asa Sul com mesas coletivas ou tatames aconchegantes.
- com_similaridade_referencia = 0.99 · juiz_media = 1.00
- **juiz_vs_referencia** = 0.50: igual: Mesma estrutura e conteúdo da referência, com redação levemente diferente mas equivalente em qualidade.

<details><summary>texto do modelo</summary>

Sushi San, a 0,66 km: restaurante.
https://www.openstreetmap.org/node/6779836007

Sushi San, a 1,57 km: restaurante de culinária sushi.
https://www.openstreetmap.org/node/2691239583

OMA Japanese Experience, a 1,34 km: restaurante de culinária japonesa e sushi.
https://www.openstreetmap.org/node/2691239353

</details>

### TC-12
> Quadra pública ou parque com mesas de ping-pong ou xadrez ao ar livre para encontrar parceiros de partida recreativa sem custo.
- com_similaridade_referencia = 0.82 · juiz_media = 0.95
- **juiz_cobertura** = 0.75: Cita os três lugares na ordem, com distância, motivo e link; porém não menciona a ausência de mesas de ping-pong/xadrez nem a acessibilidade não especificada.
- **juiz_vs_referencia** = 0.00: pior: A referência acrescenta a ressalva sobre ping-pong/xadrez e usa descrições mais específicas; a candidata é correta, mas menos informativa.

<details><summary>texto do modelo</summary>

Quadra de tênis, a 1,46 km. É uma quadra ou campo esportivo. https://www.openstreetmap.org/way/1357081471

Praça das bicicletas, a 0,48 km. É uma quadra ou campo esportivo. https://www.openstreetmap.org/node/2524893720

Quadra poliesportiva, a 1,72 km. É uma quadra ou campo esportivo. https://www.openstreetmap.org/way/1356541833

</details>

### TC-11
> Quero um chá da tarde em ambiente muito discreto e pouco barulhento, com mesas espaçadas para conversar sem me sentir vigiado.
- com_similaridade_referencia = 0.98 · juiz_media = 1.00
- **juiz_vs_referencia** = 0.50: igual: Mesma qualidade geral: cobre os três lugares com distância, motivo e link, e inclui o aviso de horário de forma clara.

<details><summary>texto do modelo</summary>

Melbourne Café & Co. fica a 0,45 km. É um café com mesas ao ar livre, e o horário de funcionamento é de segunda a sexta, das 8h15 às 17h30, compatível com o pedido. https://www.openstreetmap.org/node/5416977721

Starbucks fica a 0,32 km. É um café, com culinária de cafeteria. https://www.openstreetmap.org/node/9577464680

Grande Café fica a 0,76 km. É um café. https://www.openstreetmap.org/node/4585529781

Não foi possível confirmar no OpenStreetMap o horário pedido, à tarde, para Starbucks e Grande Café. Vale confirmar com o local antes de ir.

</details>

### TC-10
> Parque ou praça pet friendly com cercado para cachorros, onde tutores costumam se reunir para deixar os pets brincarem e socializarem.
- com_similaridade_referencia = 0.89 · juiz_media = 1.00
- **juiz_vs_referencia** = 0.50: igual: Mesma estrutura e informações essenciais; a referência acrescenta uma ressalva sobre cercado para cachorros não presente nos FATOS, mas a candidata cumpre igualmente bem o essencial.

<details><summary>texto do modelo</summary>

Parque Ana Lídia, a 1,41 km. Tipo de lugar: parque.
https://www.openstreetmap.org/way/227022746

Parquinho de madeira, a 1,75 km. Tipo de lugar: parquinho.
https://www.openstreetmap.org/node/7179049890

Parquinho Infantil, a 2,12 km. Tipo de lugar: parque.
https://www.openstreetmap.org/node/14334436644

</details>

### TC-09
> Ateliê comunitário ou centro de convivência público para oficina de cerâmica ou artesanato em grupo na parte da tarde.
- com_similaridade_referencia = 0.95 · juiz_media = 0.95
- **juiz_fidelidade** = 0.75: Nomes, distâncias e links conferem; 'centro cultural' é interpretação razoável de amenity=arts_centre, mas não é literal nos destaques.
- **juiz_vs_referencia** = 0.50: igual: Mesma estrutura e conteúdo essencial; apenas descreve os três como centro cultural em vez de espaço de artes.

<details><summary>texto do modelo</summary>

Espaço Cultural Canteiro Central, a 0,67 km. É um centro cultural.
https://www.openstreetmap.org/node/5116146130

Cursos de Artes, a 1,18 km. É um centro cultural.
https://www.openstreetmap.org/node/4185561285

Oficina de Arte, a 1,87 km. É um centro cultural.
https://www.openstreetmap.org/node/4156223788

Sobre o horário da tarde: não consegui confirmar no OpenStreetMap para nenhum desses lugares. Vale confirmar com o local antes de ir.

</details>

### TC-08R
> Cinema de rua ou espaço exibidor de filmes alternativos com cafeteria integrada para debate pós-sessão com os outros participantes.
- com_similaridade_referencia = 0.97 · juiz_media = 1.00
- **juiz_vs_referencia** = 0.50: igual: Mesmo conteúdo e estrutura da referência, com aviso igualmente claro.

<details><summary>texto do modelo</summary>

Gaudi Café, a 0,36 km: café.
https://www.openstreetmap.org/node/4908141129

Art Café, a 0,68 km: café.
https://www.openstreetmap.org/node/3958863453

Grande Café, a 0,76 km: café.
https://www.openstreetmap.org/node/4585529781

O raio da busca foi ampliado de 0,5 km para 1 km porque não havia resultados suficientes no raio pedido, então os lugares podem estar mais longe do que o desejado.

</details>

### TC-08
> Cinema de rua ou espaço exibidor de filmes alternativos com cafeteria integrada para debate pós-sessão com os outros participantes.
- com_similaridade_referencia = 0.91 · juiz_media = 1.00
- **juiz_vs_referencia** = 0.50: igual: Mesma estrutura e dados essenciais da referência; apenas omite a frase final sobre cafés para o debate e ausência de cinema, que não é exigida pelos FATOS.

<details><summary>texto do modelo</summary>

Gaudi Café, a 0,36 km: café.
https://www.openstreetmap.org/node/4908141129

Art Café, a 0,68 km: café.
https://www.openstreetmap.org/node/3958863453

Grande Café, a 0,76 km: café.
https://www.openstreetmap.org/node/4585529781

</details>

### TC-07
> Restaurante com culinária saudável e vegetariana/vegana na Asa Norte, com espaço arejado e cardápio vegetal para um almoço de socialização.
- com_similaridade_referencia = 0.93 · juiz_media = 1.00
- **juiz_vs_referencia** = 0.50: igual: Cobre os mesmos lugares, distâncias, links e aviso obrigatório; a referência acrescenta um detalhe extra sobre cardápio vegetariano não presente nos FATOS, mas a candidata cumpre igualmente bem o essencial.

<details><summary>texto do modelo</summary>

Apetit Natural fica a 0,73 km. É um restaurante.
https://www.openstreetmap.org/node/5131056525

Churrasgril fica a 0,83 km. É um restaurante, com horário de funcionamento de domingo a domingo, das 11h às 15h, compatível com o pedido.
https://www.openstreetmap.org/node/3200165050

A Tribo fica a 0,95 km. É um restaurante.
https://www.openstreetmap.org/node/5129563422

Não foi possível confirmar no OpenStreetMap o horário pedido, à tarde, para Apetit Natural e A Tribo. Vale confirmar com o local antes de ir.

</details>

### TC-06
> Gostaria de uma praça gastronômica ou feirinha ao ar livre com música ambiente moderada no sábado à noite para interagir com novas pessoas.
- com_similaridade_referencia = 0.98 · juiz_media = 1.00
- **juiz_vs_referencia** = 0.50: igual: Mesma informação e estrutura da referência, com redação levemente diferente mas equivalente em qualidade.

<details><summary>texto do modelo</summary>

Edifício Financial Center Park, a 0,52 km. É uma praça de alimentação. https://www.openstreetmap.org/node/11209188936

Lanchonete Pimenta de Cheiro, a 0,93 km. É uma praça de alimentação. https://www.openstreetmap.org/node/4185562604

Espaço do Servidor, a 2,32 km. É uma praça de alimentação. https://www.openstreetmap.org/node/6587306453

Sobre o horário: não foi possível confirmar no OpenStreetMap o horário pedido, de sábado à noite, para nenhum desses três lugares. Vale confirmar com o local antes de ir.

</details>

### TC-05
> Cafeteria com mesinhas externas e tomadas, onde seja comum ver pessoas estudando ou trabalhando em grupo com laptops.
- com_similaridade_referencia = 0.96 · juiz_media = 1.00
- **juiz_vs_referencia** = 0.50: igual: Mesmo conteúdo e estrutura da referência, com redação equivalente e igualmente clara.

<details><summary>texto do modelo</summary>

Quanto fica a 1,81 km. É um café com mesas ao ar livre, aberto de segunda a sexta das 11h às 21h e aos sábados das 9h às 21h. https://www.openstreetmap.org/node/5766574433

Melbourne Café & Co. fica a 0,45 km. É um café com mesas ao ar livre, aberto de segunda a sexta das 8h15 às 17h30. https://www.openstreetmap.org/node/5416977721

Caramella fica a 1,51 km. É um café acessível para cadeira de rodas, aberto todos os dias das 7h30 às 21h. https://www.openstreetmap.org/node/3222516874

</details>

### TC-04
> Parque aberto com pistas planas e sombras de árvores para uma caminhada leve em grupo no início da manhã, seguido de conversa em banco de praça.
- com_similaridade_referencia = 0.96 · juiz_media = 1.00
- **juiz_vs_referencia** = 0.50: igual: Mesma qualidade: cobre os três lugares com distância, motivo e link, e traz o aviso de horário de forma equivalente.

<details><summary>texto do modelo</summary>

Parque Ana Lídia, a 1,41 km. Tipo de lugar: parque. https://www.openstreetmap.org/way/227022746

Praça Galeria, a 0,67 km. Tipo de lugar: parque. https://www.openstreetmap.org/way/555952785

Praça dos artistas, a 0,9 km. Horário de funcionamento: 24 horas, todos os dias. Tipo de lugar: parque. https://www.openstreetmap.org/node/13040446322

Sobre o horário: não foi possível confirmar no OpenStreetMap o horário pedido ("manhã") para o Parque Ana Lídia e a Praça Galeria. Vale confirmar com o local antes de ir.

</details>

### TC-03
> Um espaço silencioso e aconchegante para leitura em grupo e debate sobre livros de ficção científica, de preferência integrado a uma livraria ou centro cultural.
- com_similaridade_referencia = 0.96 · juiz_media = 1.00
- **juiz_vs_referencia** = 0.50: igual: Mesma estrutura e informações essenciais da referência; apenas formula o motivo como 'tipo de lugar' em vez de descrição, mantendo qualidade equivalente.

<details><summary>texto do modelo</summary>

Biblioteca Nacional de Brasília Leonel de Moura Brizola, a 0,42 km. Tipo de lugar: biblioteca. https://www.openstreetmap.org/way/124199196

Espaço Cultural Canteiro Central, a 0,67 km. Tipo de lugar: centro cultural. https://www.openstreetmap.org/node/5116146130

Biblioteca Infantil, a 2,02 km. Tipo de lugar: biblioteca. https://www.openstreetmap.org/way/140931474

</details>

### TC-02R
> Procuro um lugar descontraído no final de tarde para encontrar um grupo pequeno para jogar jogos de tabuleiro ou bater papo tomando um suco ou cerveja artesanal.
- com_similaridade_referencia = 0.96 · juiz_media = 1.00
- **juiz_vs_referencia** = 0.50: igual: Mesmo conteúdo e estrutura da referência, com avisos igualmente claros.

<details><summary>texto do modelo</summary>

Beer Selection, a 1,11 km: bar. https://www.openstreetmap.org/node/2678830162

Conic, a 0,32 km: pub. https://www.openstreetmap.org/node/14101984401

Barulho, a 1,97 km: bar. https://www.openstreetmap.org/node/2712055074

O raio da busca foi ampliado de 1,2 km para 2,4 km porque não havia resultados suficientes no raio pedido, então os lugares podem estar mais longe do que o desejado. Também não foi possível confirmar no OpenStreetMap o horário pedido, à tarde, para nenhum dos três; vale confirmar com o local antes de ir.

</details>

### TC-02
> Procuro um lugar descontraído no final de tarde para encontrar um grupo pequeno para jogar jogos de tabuleiro ou bater papo tomando um suco ou cerveja artesanal.
- com_similaridade_referencia = 0.94 · juiz_media = 1.00
- **juiz_vs_referencia** = 0.50: igual: Mesma informação essencial e mesma estrutura da referência, com redação levemente mais explicativa.

<details><summary>texto do modelo</summary>

Beer Selection fica a 1,11 km. É um bar. https://www.openstreetmap.org/node/2678830162

Conic fica a 0,32 km. É um pub. https://www.openstreetmap.org/node/14101984401

Barulho fica a 1,97 km. É um bar. https://www.openstreetmap.org/node/2712055074

Sobre o horário: não foi possível confirmar no OpenStreetMap o horário da tarde para nenhum dos três. Vale confirmar com o local antes de ir.

</details>

### TC-01
> Gostaria de um café calmo e tranquilo na Asa Sul, com boa acessibilidade para caminhar sem escadas, para conversar com pessoas da minha faixa etária pela manhã.
- com_similaridade_referencia = 0.98 · juiz_media = 1.00
- **juiz_vs_referencia** = 0.50: igual: Mesma qualidade: cobre tudo, mantém o aviso e o tom; a candidata apenas detalha mais os tipos do Saboretto, sem prejuízo.

<details><summary>texto do modelo</summary>

Tomilla Café fica a 3,78 km. É um café, acessível para cadeira de rodas. O horário de funcionamento não pôde ser confirmado para o período da manhã, então vale confirmar com o local antes de ir. https://www.openstreetmap.org/node/3958863455

Saboretto Cafés Especiais fica a 3,32 km. É um café com cafeteria, sanduíches, café da manhã, sobremesas e crepes, com mesas ao ar livre, e é acessível para cadeira de rodas. Funciona todos os dias, das 9h às 19h. https://www.openstreetmap.org/node/11913506269

Caramella fica a 4,29 km. É um café, acessível para cadeira de rodas. Funciona todos os dias, das 7h30 às 21h. https://www.openstreetmap.org/node/3222516874

</details>
