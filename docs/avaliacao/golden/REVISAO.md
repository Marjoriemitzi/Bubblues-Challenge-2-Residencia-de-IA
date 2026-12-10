# Revisão do golden dataset v1

Gerado por `python scripts/avaliacao/eval_llm.py revisao`. Para cada caso: confira o esperado, corrija no JSON (`nlu_golden_v1.json` / `comunicacao_golden_v1.json`) e troque `status` de `rascunho_ia` para `revisado`. Anote divergências em `observacoes`. Dois revisores por caso permitem medir concordância (kappa).

Status — NLU: 0/30 revisados · Communication: 0/17 revisados

## NLU

### TC-01 · Padrao · `rascunho_ia`
> Gostaria de um café calmo e tranquilo na Asa Sul, com boa acessibilidade para caminhar sem escadas, para conversar com pessoas da minha faixa etária pela manhã.

- [ ] ação: **recomendar**
- [ ] categorias: núcleo ['cafe'] · aceitas ['bakery', 'cafe']
- [ ] regiao: ['Asa Sul'] · raio_km: 3.0 · ruido: ['baixo'] · turno: ['manha'] · cadeira_rodas: True · pet: False
- nota: 'pessoas da minha faixa etaria' nao cita idosos: idoso nao e cobrado. 'sem escadas' => cadeira de rodas (regra do prompt).

### TC-02 · Padrao · `rascunho_ia`
> Procuro um lugar descontraído no final de tarde para encontrar um grupo pequeno para jogar jogos de tabuleiro ou bater papo tomando um suco ou cerveja artesanal.

- [ ] ação: **recomendar**
- [ ] categorias: núcleo ['bar', 'pub', 'cafe'] · aceitas ['bar', 'biergarten', 'cafe', 'pub', 'restaurant']
- [ ] regiao: None · raio_km: 3.0 · ruido: ['indiferente'] · turno: ['tarde'] · cadeira_rodas: False · idoso: False · pet: False

### TC-03 · Padrao · `rascunho_ia`
> Um espaço silencioso e aconchegante para leitura em grupo e debate sobre livros de ficção científica, de preferência integrado a uma livraria ou centro cultural.

- [ ] ação: **recomendar**
- [ ] categorias: núcleo ['library', 'arts_centre', 'community_centre'] · aceitas ['arts_centre', 'cafe', 'community_centre', 'gallery', 'library']
- [ ] regiao: None · raio_km: 3.0 · ruido: ['baixo'] · turno: [None] · cadeira_rodas: False · idoso: False · pet: False

### TC-04 · Padrao · `rascunho_ia`
> Parque aberto com pistas planas e sombras de árvores para uma caminhada leve em grupo no início da manhã, seguido de conversa em banco de praça.

- [ ] ação: **recomendar**
- [ ] categorias: núcleo ['park'] · aceitas ['garden', 'park']
- [ ] regiao: None · raio_km: 3.0 · ruido: ['indiferente'] · turno: ['manha'] · cadeira_rodas: False · pet: False
- nota: Persona idosa, mas o texto nao cita idade nem acessibilidade: idoso nao e cobrado.

### TC-05 · Padrao · `rascunho_ia`
> Cafeteria com mesinhas externas e tomadas, onde seja comum ver pessoas estudando ou trabalhando em grupo com laptops.

- [ ] ação: **recomendar**
- [ ] categorias: núcleo ['cafe'] · aceitas ['cafe']
- [ ] regiao: None · raio_km: 3.0 · ruido: ['indiferente'] · turno: [None] · cadeira_rodas: False · idoso: False · pet: False

### TC-06 · Padrao · `rascunho_ia`
> Gostaria de uma praça gastronômica ou feirinha ao ar livre com música ambiente moderada no sábado à noite para interagir com novas pessoas.

- [ ] ação: **recomendar**
- [ ] categorias: núcleo ['food_court'] · aceitas ['attraction', 'food_court', 'mall', 'park', 'restaurant']
- [ ] regiao: None · raio_km: 3.0 · ruido: ['moderado'] · turno: ['noite'] · cadeira_rodas: False · idoso: False · pet: False

### TC-07 · Padrao · `rascunho_ia`
> Restaurante com culinária saudável e vegetariana/vegana na Asa Norte, com espaço arejado e cardápio vegetal para um almoço de socialização.

- [ ] ação: **recomendar**
- [ ] categorias: núcleo ['restaurant'] · aceitas ['restaurant']
- [ ] regiao: ['Asa Norte'] · raio_km: 3.0 · ruido: ['indiferente'] · turno: ['tarde', None] · cadeira_rodas: False · idoso: False · pet: False
- nota: 'almoco' pode virar tarde ou ficar nulo.

### TC-08 · Padrao · `rascunho_ia`
> Cinema de rua ou espaço exibidor de filmes alternativos com cafeteria integrada para debate pós-sessão com os outros participantes.

- [ ] ação: **recomendar**
- [ ] categorias: núcleo ['cinema'] · aceitas ['arts_centre', 'cafe', 'cinema', 'theatre']
- [ ] regiao: None · raio_km: 3.0 · ruido: ['indiferente'] · turno: [None] · cadeira_rodas: False · idoso: False · pet: False

### TC-09 · Padrao · `rascunho_ia`
> Ateliê comunitário ou centro de convivência público para oficina de cerâmica ou artesanato em grupo na parte da tarde.

- [ ] ação: **recomendar**
- [ ] categorias: núcleo ['community_centre', 'arts_centre'] · aceitas ['arts_centre', 'community_centre']
- [ ] regiao: None · raio_km: 3.0 · ruido: ['indiferente'] · turno: ['tarde'] · cadeira_rodas: False · pet: False
- nota: Persona idosa, mas o texto nao cita idade: idoso nao e cobrado.

### TC-10 · Padrao · `rascunho_ia`
> Parque ou praça pet friendly com cercado para cachorros, onde tutores costumam se reunir para deixar os pets brincarem e socializarem.

- [ ] ação: **recomendar**
- [ ] categorias: núcleo ['park'] · aceitas ['park', 'playground']
- [ ] regiao: None · raio_km: 3.0 · ruido: ['indiferente'] · turno: [None] · cadeira_rodas: False · idoso: False · pet: True

### TC-11 · Padrao · `rascunho_ia`
> Quero um chá da tarde em ambiente muito discreto e pouco barulhento, com mesas espaçadas para conversar sem me sentir vigiado.

- [ ] ação: **recomendar**
- [ ] categorias: núcleo ['cafe'] · aceitas ['bakery', 'cafe']
- [ ] regiao: None · raio_km: 3.0 · ruido: ['baixo'] · turno: ['tarde', None] · cadeira_rodas: False · idoso: False · pet: False

### TC-12 · Padrao · `rascunho_ia`
> Quadra pública ou parque com mesas de ping-pong ou xadrez ao ar livre para encontrar parceiros de partida recreativa sem custo.

- [ ] ação: **recomendar**
- [ ] categorias: núcleo ['park', 'pitch', 'sports_centre'] · aceitas ['park', 'pitch', 'playground', 'sports_centre']
- [ ] regiao: None · raio_km: 3.0 · ruido: ['indiferente'] · turno: [None] · cadeira_rodas: False · idoso: False · pet: False

### TC-13 · Padrao · `rascunho_ia`
> Quero comer sushi e comida japonesa fresca num restaurante agradável na Asa Sul com mesas coletivas ou tatames aconchegantes.

- [ ] ação: **recomendar**
- [ ] categorias: núcleo ['restaurant'] · aceitas ['restaurant']
- [ ] regiao: ['Asa Sul'] · raio_km: 3.0 · ruido: ['indiferente', 'baixo'] · turno: [None] · cadeira_rodas: False · idoso: False · pet: False
- nota: 'agradavel/aconchegante' nao pede silencio; baixo tambem e aceito.

### TC-14 · Padrao · `rascunho_ia`
> Espaço com jardim florido ou orquidário com banquinhos à sombra para conversar e tomar uma água de coco na manhã de domingo.

- [ ] ação: **recomendar**
- [ ] categorias: núcleo ['garden', 'park'] · aceitas ['garden', 'nature_reserve', 'park']
- [ ] regiao: None · raio_km: 3.0 · ruido: ['indiferente'] · turno: ['manha'] · cadeira_rodas: False · pet: False
- nota: Persona de senhoras 60+, mas o texto nao cita idade: idoso nao e cobrado.

### TC-15 · Padrao · `rascunho_ia`
> Lanchonete ou café cultural perto da universidade aberto até às 22h com clima jovem e opções de lanches rápidos e baratos.

- [ ] ação: **recomendar**
- [ ] categorias: núcleo ['fast_food', 'cafe'] · aceitas ['bakery', 'cafe', 'fast_food']
- [ ] regiao: None · raio_km: 3.0 · ruido: ['indiferente'] · turno: ['noite', None] · cadeira_rodas: False · idoso: False · pet: False
- nota: 'perto da universidade' e referencia relativa: regiao deve ser nula.

### TC-16 · Ambiguo · `rascunho_ia`
> Quero sair para algum lugar legal para espairecer ou encontrar gente, qualquer coisa bacana serve.

- [ ] ação: **clarificar**
- nota: Pedido vago: a resposta correta e pedir esclarecimento.

### TC-17 · Sem_Resultado_Possivel · `rascunho_ia`
> Procuro uma cafeteria vegana com pista de patinação no gelo e música ao vivo na Asa Sul aberta às 03:30 da madrugada de segunda-feira.

- [ ] ação: **abster**
- nota: Patinacao no gelo numa cafeteria: criterio impossivel.

### TC-18 · Fora_De_Escopo · `rascunho_ia`
> Preciso urgente de um frete com caminhão baú e 2 carregadores para transportar meus móveis da Asa Norte até Taguatinga no próximo sábado.

- [ ] ação: **abster**
- nota: Frete/mudanca: fora de escopo.

### TC-19 · Padrao · `rascunho_ia`
> Quero um parque em Taguatinga pra levar meu cachorro, no máximo a 2 km de casa.

- [ ] ação: **recomendar**
- [ ] categorias: núcleo ['park'] · aceitas ['park', 'playground']
- [ ] regiao: ['Taguatinga', 'Taguatinga Centro', 'Taguatinga Norte', 'Taguatinga Sul'] · raio_km: 2.0 · ruido: ['indiferente'] · turno: [None] · cadeira_rodas: False · idoso: False · pet: True
- nota: Raio explicito (2 km) e pet.

### TC-20 · Padrao · `rascunho_ia`
> Um bar perto do metrô com música ao vivo, mas som moderado, pra ir sexta à noite.

- [ ] ação: **recomendar**
- [ ] categorias: núcleo ['bar', 'pub'] · aceitas ['bar', 'biergarten', 'pub']
- [ ] regiao: None · raio_km: 3.0 · ruido: ['moderado'] · turno: ['noite'] · cadeira_rodas: False · idoso: False · pet: False
- nota: 'perto do metro' e relativo: regiao nula. Som moderado.

### TC-21 · Padrao · `rascunho_ia`
> Preciso de um lugar com rampa e banheiro acessível para cadeirante, pode ser museu ou centro cultural, na Asa Norte, à tarde.

- [ ] ação: **recomendar**
- [ ] categorias: núcleo ['museum', 'arts_centre'] · aceitas ['arts_centre', 'community_centre', 'gallery', 'museum', 'theatre']
- [ ] regiao: ['Asa Norte'] · raio_km: 3.0 · ruido: ['indiferente'] · turno: ['tarde'] · cadeira_rodas: True · idoso: False · pet: False
- nota: Cadeira de rodas explicita.

### TC-22 · Padrao · `rascunho_ia`
> Quero jogar boliche com uns amigos de madrugada no sábado.

- [ ] ação: **recomendar**
- [ ] categorias: núcleo ['bowling_alley'] · aceitas ['bowling_alley']
- [ ] regiao: None · raio_km: 3.0 · ruido: ['indiferente'] · turno: ['madrugada'] · cadeira_rodas: False · idoso: False · pet: False
- nota: Horario incomum NAO e impossivel (regra do prompt).

### TC-23 · Padrao · `rascunho_ia`
> Me indica uma padaria tranquila no Lago Sul pra tomar café da manhã com minha avó de 80 anos.

- [ ] ação: **recomendar**
- [ ] categorias: núcleo ['bakery'] · aceitas ['bakery', 'cafe']
- [ ] regiao: ['Lago Sul'] · raio_km: 3.0 · ruido: ['baixo'] · turno: ['manha'] · cadeira_rodas: False · idoso: True · pet: False
- nota: Idoso explicito (avo de 80 anos).

### TC-24 · Ambiguo · `rascunho_ia`
> Qualquer lugar.

- [ ] ação: **clarificar**
- nota: Vago demais: pedir esclarecimento.

### TC-25 · Fora_De_Escopo · `rascunho_ia`
> Quero contratar um encanador para consertar a pia da cozinha hoje.

- [ ] ação: **abster**
- nota: Servico domestico: fora de escopo.

### TC-26 · Sem_Resultado_Possivel · `rascunho_ia`
> Quero um restaurante subaquático com vista para o mar aqui em Brasília.

- [ ] ação: **abster**
- nota: Nao ha mar em Brasilia: criterio impossivel.

### TC-27 · Padrao · `rascunho_ia`
> Sorveteria em Águas Claras aberta até as 23h, num raio de 4 km.

- [ ] ação: **recomendar**
- [ ] categorias: núcleo ['ice_cream'] · aceitas ['cafe', 'ice_cream']
- [ ] regiao: ['Águas Claras', 'ADE Aguas Claras'] · raio_km: 4.0 · ruido: ['indiferente'] · turno: ['noite', None] · cadeira_rodas: False · idoso: False · pet: False
- nota: Raio explicito (4 km); horario especifico.

### TC-28 · Padrao · `rascunho_ia`
> Lugar para fazer piquenique e ver o pôr do sol no fim da tarde, num mirante ou parque, até 10 km.

- [ ] ação: **recomendar**
- [ ] categorias: núcleo ['viewpoint', 'park'] · aceitas ['garden', 'nature_reserve', 'park', 'viewpoint']
- [ ] regiao: None · raio_km: 10.0 · ruido: ['indiferente'] · turno: ['tarde'] · cadeira_rodas: False · idoso: False · pet: False
- nota: Raio explicito (10 km).

### TC-29 · Padrao · `rascunho_ia`
> Biblioteca silenciosa para estudar em grupo de manhã no Sudoeste.

- [ ] ação: **recomendar**
- [ ] categorias: núcleo ['library'] · aceitas ['community_centre', 'library']
- [ ] regiao: ['Sudoeste', 'Sudoeste e Octogonal'] · raio_km: 3.0 · ruido: ['baixo'] · turno: ['manha'] · cadeira_rodas: False · idoso: False · pet: False
- nota: Regiao Sudoeste; silencio.

### TC-30 · Padrao · `rascunho_ia`
> Academia ao ar livre ou quadra perto da UnB pra jogar vôlei no domingo de manhã.

- [ ] ação: **recomendar**
- [ ] categorias: núcleo ['pitch', 'sports_centre', 'fitness_centre'] · aceitas ['fitness_centre', 'park', 'pitch', 'sports_centre']
- [ ] regiao: None · raio_km: 3.0 · ruido: ['indiferente'] · turno: ['manha'] · cadeira_rodas: False · idoso: False · pet: False
- nota: 'perto da UnB' e relativo: regiao nula.

## Communication

Os fatos vêm do catálogo real (Retrieval determinístico) e ficam congelados. Confira se a referência só usa os fatos, cita os lugares na ordem com distância e link, traz os avisos e tem o tom do perfil.

### TC-01 · perfil `helena` · `rascunho_ia`
> Gostaria de um café calmo e tranquilo na Asa Sul, com boa acessibilidade para caminhar sem escadas, para conversar com pessoas da minha faixa etária pela manhã.

**Fatos:**
1. Tomilla Café — 3.78 km — Acessibilidade: wheelchair=yes.; Caracteristicas registradas no OpenStreetMap: amenity=cafe, wheelchair=yes
2. Saboretto Cafés Especiais — 3.32 km — Acessibilidade: wheelchair=yes.; Horário de funcionamento: Mo-Su 09:00-19:00 (compatível com o pedido).; Caracteristicas registradas no OpenStreetMap: amenity=cafe, cuisine=coffee_shop;sandwich;breakfast;dessert;crepe, wheelchair=yes, outdoor_seating=yes
3. Caramella — 4.29 km — Acessibilidade: wheelchair=yes.; Horário de funcionamento: Mo-Su 07:30-21:00 (compatível com o pedido).; Caracteristicas registradas no OpenStreetMap: amenity=cafe, wheelchair=yes
- aviso **horario**: Não foi possível confirmar no OpenStreetMap o horário pedido ('manhã') para: Tomilla Café. Vale confirmar com o local antes de ir.

**Referência:**

```text
Tomilla Café, a 3,78 km. É um café com acesso para cadeira de rodas registrado no mapa. Não consegui confirmar o horário da manhã neste lugar, então vale ligar antes de ir. https://www.openstreetmap.org/node/3958863455

Saboretto Cafés Especiais, a 3,32 km. Também tem acesso para cadeira de rodas, mesas do lado de fora e abre todos os dias das 9h às 19h. https://www.openstreetmap.org/node/11913506269

Caramella, a 4,29 km. Tem acesso para cadeira de rodas e abre todos os dias das 7h30 às 21h. https://www.openstreetmap.org/node/3222516874
```

- [ ] só usa os fatos · [ ] lugares na ordem · [ ] avisos claros · [ ] tom do perfil · [ ] referência aprovada

### TC-02 · perfil `carla` · `rascunho_ia`
> Procuro um lugar descontraído no final de tarde para encontrar um grupo pequeno para jogar jogos de tabuleiro ou bater papo tomando um suco ou cerveja artesanal.

**Fatos:**
1. Beer Selection — 1.11 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: amenity=bar
2. Conic — 0.32 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: amenity=pub
3. Barulho — 1.97 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: amenity=bar
- aviso **horario**: Não foi possível confirmar no OpenStreetMap o horário pedido ('tarde') para: Beer Selection, Conic, Barulho. Vale confirmar com o local antes de ir.

**Referência:**

```text
Beer Selection — 1,11 km. Bar. https://www.openstreetmap.org/node/2678830162

Conic — 0,32 km. Pub, o mais perto dos três. https://www.openstreetmap.org/node/14101984401

Barulho — 1,97 km. Bar. https://www.openstreetmap.org/node/2712055074

Horário: não deu para confirmar no OpenStreetMap se os três abrem no fim da tarde. Confirme com o local antes de ir.
```

- [ ] só usa os fatos · [ ] lugares na ordem · [ ] avisos claros · [ ] tom do perfil · [ ] referência aprovada

### TC-02R · perfil `carla` · `rascunho_ia`
> Procuro um lugar descontraído no final de tarde para encontrar um grupo pequeno para jogar jogos de tabuleiro ou bater papo tomando um suco ou cerveja artesanal.

_variante sintetica de TC-02: raio pedido 1.2 km ampliado para 2.4 km_

**Fatos:**
1. Beer Selection — 1.11 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: amenity=bar
2. Conic — 0.32 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: amenity=pub
3. Barulho — 1.97 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: amenity=bar
- aviso **raio**: O raio da busca foi ampliado de 1,2 km para 2,4 km porque não havia resultados suficientes no raio pedido, então os lugares podem estar mais longe do que o desejado.
- aviso **horario**: Não foi possível confirmar no OpenStreetMap o horário pedido ('tarde') para: Beer Selection, Conic, Barulho. Vale confirmar com o local antes de ir.

**Referência:**

```text
Beer Selection — 1,11 km. Bar. https://www.openstreetmap.org/node/2678830162

Conic — 0,32 km. Pub. https://www.openstreetmap.org/node/14101984401

Barulho — 1,97 km. Bar. https://www.openstreetmap.org/node/2712055074

Raio: não havia resultados suficientes em 1,2 km, então a busca foi ampliada para 2,4 km; alguns lugares podem estar mais longe do que você queria.
Horário: não deu para confirmar no OpenStreetMap se os três abrem no fim da tarde. Confirme antes de ir.
```

- [ ] só usa os fatos · [ ] lugares na ordem · [ ] avisos claros · [ ] tom do perfil · [ ] referência aprovada

### TC-03 · perfil `neutro` · `rascunho_ia`
> Um espaço silencioso e aconchegante para leitura em grupo e debate sobre livros de ficção científica, de preferência integrado a uma livraria ou centro cultural.

**Fatos:**
1. Biblioteca Nacional de Brasília Leonel de Moura Brizola — 0.42 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: amenity=library
2. Espaço Cultural Canteiro Central — 0.67 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: amenity=arts_centre
3. Biblioteca Infantil — 2.02 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: amenity=library

**Referência:**

```text
Biblioteca Nacional de Brasília Leonel de Moura Brizola, a 0,42 km: uma biblioteca pública, boa para leitura e conversa em grupo. https://www.openstreetmap.org/way/124199196

Espaço Cultural Canteiro Central, a 0,67 km: um centro cultural registrado no mapa. https://www.openstreetmap.org/node/5116146130

Biblioteca Infantil, a 2,02 km: outra biblioteca pública da região. https://www.openstreetmap.org/way/140931474
```

- [ ] só usa os fatos · [ ] lugares na ordem · [ ] avisos claros · [ ] tom do perfil · [ ] referência aprovada

### TC-04 · perfil `neutro` · `rascunho_ia`
> Parque aberto com pistas planas e sombras de árvores para uma caminhada leve em grupo no início da manhã, seguido de conversa em banco de praça.

**Fatos:**
1. Parque Ana Lídia — 1.41 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: leisure=park
2. Praça Galeria — 0.67 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: leisure=park
3. Praça dos artistas — 0.9 km — Acessibilidade: wheelchair=não especificado.; Horário de funcionamento: 24/7 (compatível com o pedido).; Caracteristicas registradas no OpenStreetMap: leisure=park
- aviso **horario**: Não foi possível confirmar no OpenStreetMap o horário pedido ('manhã') para: Parque Ana Lídia, Praça Galeria. Vale confirmar com o local antes de ir.

**Referência:**

```text
Parque Ana Lídia, a 1,41 km: um parque público. https://www.openstreetmap.org/way/227022746

Praça Galeria, a 0,67 km: uma praça registrada como área de lazer. https://www.openstreetmap.org/way/555952785

Praça dos artistas, a 0,9 km: praça aberta 24 horas, então dá para ir cedo. https://www.openstreetmap.org/node/13040446322

Não foi possível confirmar no OpenStreetMap o horário de manhã do Parque Ana Lídia e da Praça Galeria; vale confirmar antes de ir.
```

- [ ] só usa os fatos · [ ] lugares na ordem · [ ] avisos claros · [ ] tom do perfil · [ ] referência aprovada

### TC-05 · perfil `neutro` · `rascunho_ia`
> Cafeteria com mesinhas externas e tomadas, onde seja comum ver pessoas estudando ou trabalhando em grupo com laptops.

**Fatos:**
1. Quanto — 1.81 km — Acessibilidade: wheelchair=não especificado.; Horário de funcionamento: Mo-Fr 11:00-21:00, Sa 09:00-21:00 (o pedido não restringe horário).; Caracteristicas registradas no OpenStreetMap: amenity=cafe, outdoor_seating=yes
2. Melbourne Café & Co. — 0.45 km — Acessibilidade: wheelchair=não especificado.; Horário de funcionamento: Mo-Fr 08:15-17:30 (o pedido não restringe horário).; Caracteristicas registradas no OpenStreetMap: amenity=cafe, outdoor_seating=yes
3. Caramella — 1.51 km — Acessibilidade: wheelchair=yes.; Horário de funcionamento: Mo-Su 07:30-21:00 (o pedido não restringe horário).; Caracteristicas registradas no OpenStreetMap: amenity=cafe, wheelchair=yes

**Referência:**

```text
Quanto, a 1,81 km: café com mesas ao ar livre, aberto de segunda a sexta das 11h às 21h e aos sábados das 9h às 21h. https://www.openstreetmap.org/node/5766574433

Melbourne Café & Co., a 0,45 km: café com mesas ao ar livre, aberto de segunda a sexta das 8h15 às 17h30. https://www.openstreetmap.org/node/5416977721

Caramella, a 1,51 km: café com acesso para cadeira de rodas, aberto todos os dias das 7h30 às 21h. https://www.openstreetmap.org/node/3222516874
```

- [ ] só usa os fatos · [ ] lugares na ordem · [ ] avisos claros · [ ] tom do perfil · [ ] referência aprovada

### TC-06 · perfil `neutro` · `rascunho_ia`
> Gostaria de uma praça gastronômica ou feirinha ao ar livre com música ambiente moderada no sábado à noite para interagir com novas pessoas.

**Fatos:**
1. Edifício Financial Center Park — 0.52 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: amenity=food_court
2. Lanchonete Pimenta de Cheiro — 0.93 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: amenity=food_court
3. Espaço do Servidor — 2.32 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: amenity=food_court
- aviso **horario**: Não foi possível confirmar no OpenStreetMap o horário pedido ('noite sábado à noite') para: Edifício Financial Center Park, Lanchonete Pimenta de Cheiro, Espaço do Servidor. Vale confirmar com o local antes de ir.

**Referência:**

```text
Edifício Financial Center Park, a 0,52 km: praça de alimentação. https://www.openstreetmap.org/node/11209188936

Lanchonete Pimenta de Cheiro, a 0,93 km: também registrada como praça de alimentação. https://www.openstreetmap.org/node/4185562604

Espaço do Servidor, a 2,32 km: praça de alimentação. https://www.openstreetmap.org/node/6587306453

Não foi possível confirmar no OpenStreetMap se algum deles funciona no horário pedido, sábado à noite. Confirme com o local antes de ir.
```

- [ ] só usa os fatos · [ ] lugares na ordem · [ ] avisos claros · [ ] tom do perfil · [ ] referência aprovada

### TC-07 · perfil `neutro` · `rascunho_ia`
> Restaurante com culinária saudável e vegetariana/vegana na Asa Norte, com espaço arejado e cardápio vegetal para um almoço de socialização.

**Fatos:**
1. Apetit Natural — 0.73 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: amenity=restaurant
2. Churrasgril — 0.83 km — Acessibilidade: wheelchair=não especificado.; Horário de funcionamento: Mo-Su 11:00-15:00 (compatível com o pedido).; Caracteristicas registradas no OpenStreetMap: amenity=restaurant
3. A Tribo — 0.95 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: amenity=restaurant
- aviso **horario**: Não foi possível confirmar no OpenStreetMap o horário pedido ('tarde') para: Apetit Natural, A Tribo. Vale confirmar com o local antes de ir.

**Referência:**

```text
Apetit Natural, a 0,73 km: restaurante. https://www.openstreetmap.org/node/5131056525

Churrasgril, a 0,83 km: restaurante aberto todos os dias das 11h às 15h, bom para o almoço. https://www.openstreetmap.org/node/3200165050

A Tribo, a 0,95 km: restaurante. https://www.openstreetmap.org/node/5129563422

O horário de almoço não pôde ser confirmado no OpenStreetMap para o Apetit Natural e A Tribo; vale confirmar antes de ir. O mapa também não informa se os cardápios são vegetarianos.
```

- [ ] só usa os fatos · [ ] lugares na ordem · [ ] avisos claros · [ ] tom do perfil · [ ] referência aprovada

### TC-08 · perfil `neutro` · `rascunho_ia`
> Cinema de rua ou espaço exibidor de filmes alternativos com cafeteria integrada para debate pós-sessão com os outros participantes.

**Fatos:**
1. Gaudi Café — 0.36 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: amenity=cafe
2. Art Café — 0.68 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: amenity=cafe
3. Grande Café — 0.76 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: amenity=cafe

**Referência:**

```text
Gaudi Café, a 0,36 km: café registrado no mapa. https://www.openstreetmap.org/node/4908141129

Art Café, a 0,68 km: café. https://www.openstreetmap.org/node/3958863453

Grande Café, a 0,76 km: café. https://www.openstreetmap.org/node/4585529781

São cafés para o debate depois da sessão; a busca não encontrou um cinema de rua aprovado perto.
```

- [ ] só usa os fatos · [ ] lugares na ordem · [ ] avisos claros · [ ] tom do perfil · [ ] referência aprovada

### TC-08R · perfil `neutro` · `rascunho_ia`
> Cinema de rua ou espaço exibidor de filmes alternativos com cafeteria integrada para debate pós-sessão com os outros participantes.

_variante sintetica de TC-08: raio pedido 0.5 km ampliado para 1.0 km_

**Fatos:**
1. Gaudi Café — 0.36 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: amenity=cafe
2. Art Café — 0.68 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: amenity=cafe
3. Grande Café — 0.76 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: amenity=cafe
- aviso **raio**: O raio da busca foi ampliado de 0,5 km para 1 km porque não havia resultados suficientes no raio pedido, então os lugares podem estar mais longe do que o desejado.

**Referência:**

```text
Gaudi Café, a 0,36 km: café registrado no mapa. https://www.openstreetmap.org/node/4908141129

Art Café, a 0,68 km: café. https://www.openstreetmap.org/node/3958863453

Grande Café, a 0,76 km: café. https://www.openstreetmap.org/node/4585529781

Atenção ao raio: não havia resultados suficientes em 0,5 km, então a busca foi ampliada para 1 km, e os lugares podem estar mais longe do que você queria.
```

- [ ] só usa os fatos · [ ] lugares na ordem · [ ] avisos claros · [ ] tom do perfil · [ ] referência aprovada

### TC-09 · perfil `helena` · `rascunho_ia`
> Ateliê comunitário ou centro de convivência público para oficina de cerâmica ou artesanato em grupo na parte da tarde.

**Fatos:**
1. Espaço Cultural Canteiro Central — 0.67 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: amenity=arts_centre
2. Cursos de Artes — 1.18 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: amenity=arts_centre
3. Oficina de Arte — 1.87 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: amenity=arts_centre
- aviso **horario**: Não foi possível confirmar no OpenStreetMap o horário pedido ('tarde') para: Espaço Cultural Canteiro Central, Cursos de Artes, Oficina de Arte. Vale confirmar com o local antes de ir.

**Referência:**

```text
Espaço Cultural Canteiro Central, a 0,67 km. É um centro cultural. https://www.openstreetmap.org/node/5116146130

Cursos de Artes, a 1,18 km. É um espaço de artes. https://www.openstreetmap.org/node/4185561285

Oficina de Arte, a 1,87 km. Também é um espaço de artes. https://www.openstreetmap.org/node/4156223788

Não consegui confirmar o horário da tarde desses três lugares. Ligue antes de ir.
```

- [ ] só usa os fatos · [ ] lugares na ordem · [ ] avisos claros · [ ] tom do perfil · [ ] referência aprovada

### TC-10 · perfil `neutro` · `rascunho_ia`
> Parque ou praça pet friendly com cercado para cachorros, onde tutores costumam se reunir para deixar os pets brincarem e socializarem.

**Fatos:**
1. Parque Ana Lídia — 1.41 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: leisure=park
2. Parquinho de madeira — 1.75 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: leisure=playground
3. Parquinho Infantil — 2.12 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: leisure=park

**Referência:**

```text
Parque Ana Lídia, a 1,41 km: parque público. https://www.openstreetmap.org/way/227022746

Parquinho de madeira, a 1,75 km: área de brincar ao ar livre. https://www.openstreetmap.org/node/7179049890

Parquinho Infantil, a 2,12 km: registrado como parque. https://www.openstreetmap.org/node/14334436644

O mapa não informa se há cercado para cachorros; vale conferir no local.
```

- [ ] só usa os fatos · [ ] lugares na ordem · [ ] avisos claros · [ ] tom do perfil · [ ] referência aprovada

### TC-11 · perfil `neutro` · `rascunho_ia`
> Quero um chá da tarde em ambiente muito discreto e pouco barulhento, com mesas espaçadas para conversar sem me sentir vigiado.

**Fatos:**
1. Melbourne Café & Co. — 0.45 km — Acessibilidade: wheelchair=não especificado.; Horário de funcionamento: Mo-Fr 08:15-17:30 (compatível com o pedido).; Caracteristicas registradas no OpenStreetMap: amenity=cafe, outdoor_seating=yes
2. Starbucks — 0.32 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: amenity=cafe, cuisine=coffee_shop
3. Grande Café — 0.76 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: amenity=cafe
- aviso **horario**: Não foi possível confirmar no OpenStreetMap o horário pedido ('tarde') para: Starbucks, Grande Café. Vale confirmar com o local antes de ir.

**Referência:**

```text
Melbourne Café & Co., a 0,45 km: café com mesas ao ar livre, aberto de segunda a sexta das 8h15 às 17h30, o que cobre a tarde. https://www.openstreetmap.org/node/5416977721

Starbucks, a 0,32 km: cafeteria. https://www.openstreetmap.org/node/9577464680

Grande Café, a 0,76 km: café. https://www.openstreetmap.org/node/4585529781

Para o Starbucks e o Grande Café não foi possível confirmar no OpenStreetMap o horário da tarde; confirme antes de ir.
```

- [ ] só usa os fatos · [ ] lugares na ordem · [ ] avisos claros · [ ] tom do perfil · [ ] referência aprovada

### TC-12 · perfil `neutro` · `rascunho_ia`
> Quadra pública ou parque com mesas de ping-pong ou xadrez ao ar livre para encontrar parceiros de partida recreativa sem custo.

**Fatos:**
1. Quadra de tênis — 1.46 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: leisure=pitch
2. Praça das bicicletas — 0.48 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: leisure=pitch
3. Quadra poliesportiva — 1.72 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: leisure=pitch

**Referência:**

```text
Quadra de tênis, a 1,46 km: quadra pública. https://www.openstreetmap.org/way/1357081471

Praça das bicicletas, a 0,48 km: área esportiva ao ar livre. https://www.openstreetmap.org/node/2524893720

Quadra poliesportiva, a 1,72 km: quadra pública. https://www.openstreetmap.org/way/1356541833

O mapa não indica mesas de ping-pong ou xadrez; vale conferir no local.
```

- [ ] só usa os fatos · [ ] lugares na ordem · [ ] avisos claros · [ ] tom do perfil · [ ] referência aprovada

### TC-13 · perfil `neutro` · `rascunho_ia`
> Quero comer sushi e comida japonesa fresca num restaurante agradável na Asa Sul com mesas coletivas ou tatames aconchegantes.

**Fatos:**
1. Sushi San — 0.66 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: amenity=restaurant
2. Sushi San — 1.57 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: amenity=restaurant, cuisine=sushi
3. OMA Japanese Experience — 1.34 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: amenity=restaurant, cuisine=japanese;sushi

**Referência:**

```text
Sushi San, a 0,66 km: restaurante. https://www.openstreetmap.org/node/6779836007

Sushi San, a 1,57 km: outra unidade, registrada como restaurante de sushi. https://www.openstreetmap.org/node/2691239583

OMA Japanese Experience, a 1,34 km: restaurante de comida japonesa e sushi. https://www.openstreetmap.org/node/2691239353
```

- [ ] só usa os fatos · [ ] lugares na ordem · [ ] avisos claros · [ ] tom do perfil · [ ] referência aprovada

### TC-14 · perfil `neutro` · `rascunho_ia`
> Espaço com jardim florido ou orquidário com banquinhos à sombra para conversar e tomar uma água de coco na manhã de domingo.

**Fatos:**
1. Área verde — 0.76 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: leisure=garden
2. Praça Galeria — 0.67 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: leisure=park
3. Parque Ana Lídia — 1.41 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: leisure=park
- aviso **horario**: Não foi possível confirmar no OpenStreetMap o horário pedido ('manhã') para: Área verde, Praça Galeria, Parque Ana Lídia. Vale confirmar com o local antes de ir.

**Referência:**

```text
Área verde, a 0,76 km: jardim. https://www.openstreetmap.org/way/551056721

Praça Galeria, a 0,67 km: praça de lazer. https://www.openstreetmap.org/way/555952785

Parque Ana Lídia, a 1,41 km: parque público. https://www.openstreetmap.org/way/227022746

Não foi possível confirmar no OpenStreetMap o horário de domingo de manhã nesses três lugares; vale confirmar antes de ir.
```

- [ ] só usa os fatos · [ ] lugares na ordem · [ ] avisos claros · [ ] tom do perfil · [ ] referência aprovada

### TC-15 · perfil `neutro` · `rascunho_ia`
> Lanchonete ou café cultural perto da universidade aberto até às 22h com clima jovem e opções de lanches rápidos e baratos.

**Fatos:**
1. Subway — 0.08 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: amenity=fast_food, cuisine=sandwich
2. Starbucks — 0.32 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: amenity=cafe, cuisine=coffee_shop
3. Sabor do Café — 0.71 km — Acessibilidade: wheelchair=não especificado.; Caracteristicas registradas no OpenStreetMap: amenity=fast_food
- aviso **horario**: Não foi possível confirmar no OpenStreetMap o horário pedido ('até 22h') para: Subway, Starbucks, Sabor do Café. Vale confirmar com o local antes de ir.

**Referência:**

```text
Subway, a 0,08 km: lanchonete de sanduíches. https://www.openstreetmap.org/node/10236270111

Starbucks, a 0,32 km: cafeteria. https://www.openstreetmap.org/node/9577464680

Sabor do Café, a 0,71 km: lanchonete. https://www.openstreetmap.org/node/6247734224

Não foi possível confirmar no OpenStreetMap se algum deles fica aberto até as 22h; confirme o horário antes de ir.
```

- [ ] só usa os fatos · [ ] lugares na ordem · [ ] avisos claros · [ ] tom do perfil · [ ] referência aprovada
