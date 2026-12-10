# Convergência do pareamento (deterministic, slot-aberto)

2026-12-10T13:16 UTC · 2 rodadas por frase · slot = local + dia + turno

| Grupo | Desejo | Mesma frase: top-1 igual | Frases diferentes: algum slot em comum | Par (1º card) | Par (card ao acaso) | Grupo de 3 entre 5 (1º card) | Grupo de 3 entre 5 (ao acaso) | Slots distintos |
|---|---|---|---|---|---|---|---|---|
| G-01 | cafe tranquilo na Asa Sul, sabado a tarde | 100% | 100% | 60% | 22% | 100% | 41% | 5 |
| G-02 | parque para caminhar em Ceilandia, domingo de manha | 100% | 100% | 100% | 33% | 100% | 63% | 3 |
| G-03 | bar para jogos de tabuleiro em Taguatinga, sexta a noite | 100% | 100% | 60% | 33% | 100% | 62% | 3 |
| G-04 | exposicao ou espaco cultural no Plano Piloto, sabado a tarde | 100% | 70% | 20% | 10% | 69% | 19% | 9 |
| G-05 | cafe acessivel em Aguas Claras, a tarde (vago) | 100% | 100% | 40% | 29% | 100% | 55% | 4 |
| G-06 | cafe tranquilo a tarde, sem citar regiao, Membros em RAs vizinhas | 100% | 20% | 0% | 3% | 28% | 9% | 12 |

## Concordância da interpretação entre frases diferentes

| Grupo | activity | targetCategory | when | region | noiseTolerance | wheelchairRequired |
|---|---|---|---|---|---|---|
| G-01 | 0% | 100% | 100% | 100% | 100% | 100% |
| G-02 | 0% | 100% | 100% | 100% | 100% | 100% |
| G-03 | 0% | 100% | 100% | 100% | 100% | 100% |
| G-04 | 0% | 100% | 100% | 100% | 100% | 100% |
| G-05 | 0% | 100% | 100% | 100% | 100% | 100% |
| G-06 | 0% | 100% | 100% | 0% | 100% | 100% |

## Execuções

### G-01
- r0 "Quero um café tranquilo na Asa Sul no sábado à tarde" → cafe · Sábado à tarde · Asa Sul · até 5 km → The Coffee, Magrelas Café, Café da Mata
- r1 "Quero um café tranquilo na Asa Sul no sábado à tarde" → cafe · Sábado à tarde · Asa Sul · até 5 km → The Coffee, Magrelas Café, Café da Mata
- r0 "café calminho na asa sul sábado de tarde" → cafe · Sábado à tarde · Asa Sul · até 5 km → The Coffee, Nosso Quadrado, Café da Mata
- r1 "café calminho na asa sul sábado de tarde" → cafe · Sábado à tarde · Asa Sul · até 5 km → The Coffee, Nosso Quadrado, Café da Mata
- r0 "Procuro uma cafeteria sossegada na Asa Sul para sábado à tarde" → cafe · Sábado à tarde · Asa Sul · até 5 km → Da Vici Cafeteria, The Coffee, Magrelas Café
- r1 "Procuro uma cafeteria sossegada na Asa Sul para sábado à tarde" → cafe · Sábado à tarde · Asa Sul · até 5 km → Da Vici Cafeteria, The Coffee, Magrelas Café
- r0 "sábado à tarde, um café sem barulho ali na Asa Sul" → cafe · Sábado à tarde · Asa Sul · até 5 km → The Coffee, Café da Mata, Nosso Quadrado
- r1 "sábado à tarde, um café sem barulho ali na Asa Sul" → cafe · Sábado à tarde · Asa Sul · até 5 km → The Coffee, Café da Mata, Nosso Quadrado
- r0 "Bora num café tranquilo na Asa Sul sábado depois do almoço?" → cafe · Sábado à tarde · Asa Sul · até 5 km → The Coffee, Magrelas Café, Café da Mata
- r1 "Bora num café tranquilo na Asa Sul sábado depois do almoço?" → cafe · Sábado à tarde · Asa Sul · até 5 km → The Coffee, Magrelas Café, Café da Mata

### G-02
- r0 "Caminhada num parque em Ceilândia no domingo de manhã" → park · Domingo pela manhã · Ceilândia · até 5 km → Praça da Pec Comunitaria 1/3, Praça dos Eucaliptos, Praça do Cidadão
- r1 "Caminhada num parque em Ceilândia no domingo de manhã" → park · Domingo pela manhã · Ceilândia · até 5 km → Praça da Pec Comunitaria 1/3, Praça dos Eucaliptos, Praça do Cidadão
- r0 "quero andar num parque na ceilandia domingo cedo" → park · Domingo pela manhã · Ceilândia · até 5 km → Praça da Pec Comunitaria 1/3, Praça do Cidadão, Praça dos Eucaliptos
- r1 "quero andar num parque na ceilandia domingo cedo" → park · Domingo pela manhã · Ceilândia · até 5 km → Praça da Pec Comunitaria 1/3, Praça do Cidadão, Praça dos Eucaliptos
- r0 "Um parque em Ceilândia pra caminhar domingo pela manhã" → park · Domingo pela manhã · Ceilândia · até 5 km → Praça da Pec Comunitaria 1/3, Praça dos Eucaliptos, Praça do Cidadão
- r1 "Um parque em Ceilândia pra caminhar domingo pela manhã" → park · Domingo pela manhã · Ceilândia · até 5 km → Praça da Pec Comunitaria 1/3, Praça dos Eucaliptos, Praça do Cidadão
- r0 "domingo de manhã, caminhar ao ar livre na Ceilândia" → park · Domingo pela manhã · Ceilândia · até 5 km → Praça da Pec Comunitaria 1/3, Praça dos Eucaliptos, Praça do Cidadão
- r1 "domingo de manhã, caminhar ao ar livre na Ceilândia" → park · Domingo pela manhã · Ceilândia · até 5 km → Praça da Pec Comunitaria 1/3, Praça dos Eucaliptos, Praça do Cidadão
- r0 "Alguém topa uma caminhada no parque da Ceilândia domingo de manhã?" → park · Domingo pela manhã · Ceilândia · até 5 km → Praça da Pec Comunitaria 1/3, Praça do Cidadão, Praça dos Eucaliptos
- r1 "Alguém topa uma caminhada no parque da Ceilândia domingo de manhã?" → park · Domingo pela manhã · Ceilândia · até 5 km → Praça da Pec Comunitaria 1/3, Praça do Cidadão, Praça dos Eucaliptos

### G-03
- r0 "Bar em Taguatinga para jogar jogos de tabuleiro na sexta à noite" → pub · Sexta à noite · Taguatinga · até 5 km → Bar e Restaurante do Cabeça, Bar do Peixe, Bar dos amigos
- r1 "Bar em Taguatinga para jogar jogos de tabuleiro na sexta à noite" → pub · Sexta à noite · Taguatinga · até 5 km → Bar e Restaurante do Cabeça, Bar do Peixe, Bar dos amigos
- r0 "jogatina de tabuleiro num bar de taguatinga sexta a noite" → pub · Sexta à noite · Taguatinga · até 5 km → Bar e Restaurante do Cabeça, Bar dos amigos, Bar do Peixe
- r1 "jogatina de tabuleiro num bar de taguatinga sexta a noite" → pub · Sexta à noite · Taguatinga · até 5 km → Bar e Restaurante do Cabeça, Bar dos amigos, Bar do Peixe
- r0 "Sexta à noite, um bar em Taguatinga onde dê pra jogar board game" → pub · Sexta à noite · Taguatinga · até 5 km → Bar e Restaurante do Cabeça, Bar do Peixe, Bar dos amigos
- r1 "Sexta à noite, um bar em Taguatinga onde dê pra jogar board game" → pub · Sexta à noite · Taguatinga · até 5 km → Bar e Restaurante do Cabeça, Bar do Peixe, Bar dos amigos
- r0 "quero jogar jogos de tabuleiro tomando uma cerveja em Taguatinga na sexta de noite" → pub · Sexta à noite · Taguatinga · até 5 km → Bar do Peixe, Bar e Restaurante do Cabeça, Bar dos amigos
- r1 "quero jogar jogos de tabuleiro tomando uma cerveja em Taguatinga na sexta de noite" → pub · Sexta à noite · Taguatinga · até 5 km → Bar do Peixe, Bar e Restaurante do Cabeça, Bar dos amigos
- r0 "Pub em Taguatinga pra uma noite de jogos na sexta" → pub · Sexta à noite · Taguatinga · até 5 km → Bar e Restaurante do Cabeça, Bar do Peixe, Bar dos amigos
- r1 "Pub em Taguatinga pra uma noite de jogos na sexta" → pub · Sexta à noite · Taguatinga · até 5 km → Bar e Restaurante do Cabeça, Bar do Peixe, Bar dos amigos

### G-04
- r0 "Quero ver uma exposição no Plano Piloto no sábado à tarde" → arts_centre · Sábado à tarde · Plano Piloto · até 6 km → Espaço f/508 de Fotografia, Espaço Cultural Alexandre Innecco, Anfiteatro 09
- r1 "Quero ver uma exposição no Plano Piloto no sábado à tarde" → arts_centre · Sábado à tarde · Plano Piloto · até 6 km → Espaço f/508 de Fotografia, Espaço Cultural Alexandre Innecco, Anfiteatro 09
- r0 "algum museu ou galeria no plano piloto sábado de tarde" → arts_centre · Sábado à tarde · Plano Piloto · até 6 km → Espaço f/508 de Fotografia, Espaço Cultural Alexandre Innecco, Oficina de Arte
- r1 "algum museu ou galeria no plano piloto sábado de tarde" → arts_centre · Sábado à tarde · Plano Piloto · até 6 km → Espaço f/508 de Fotografia, Espaço Cultural Alexandre Innecco, Oficina de Arte
- r0 "Programa cultural no Plano Piloto, sábado à tarde: exposição de arte" → arts_centre · Sábado à tarde · Plano Piloto · até 6 km → Espaço Cultural Alexandre Innecco, Espaço Cultural Canteiro Central, Espaco Brasilia Eventos
- r1 "Programa cultural no Plano Piloto, sábado à tarde: exposição de arte" → arts_centre · Sábado à tarde · Plano Piloto · até 6 km → Espaço Cultural Alexandre Innecco, Espaço Cultural Canteiro Central, Espaco Brasilia Eventos
- r0 "sábado à tarde quero conhecer um centro cultural no Plano" → arts_centre · Sábado à tarde · Plano Piloto · até 6 km → Espaço Cultural Alexandre Innecco, Espaço Cultural Canteiro Central, Escada do Ceubinho
- r1 "sábado à tarde quero conhecer um centro cultural no Plano" → arts_centre · Sábado à tarde · Plano Piloto · até 6 km → Espaço Cultural Alexandre Innecco, Espaço Cultural Canteiro Central, Escada do Ceubinho
- r0 "Exposição de arte em Brasília (Plano Piloto) no sábado depois do almoço" → arts_centre · Sábado à tarde · Plano Piloto · até 6 km → Casa da Cultura Brasília, Expobrasília - Pavilhão de Exposições do Parque da Cidade, Espaco Brasilia Eventos
- r1 "Exposição de arte em Brasília (Plano Piloto) no sábado depois do almoço" → arts_centre · Sábado à tarde · Plano Piloto · até 6 km → Casa da Cultura Brasília, Expobrasília - Pavilhão de Exposições do Parque da Cidade, Espaco Brasilia Eventos

### G-05
- r0 "um café em Águas Claras à tarde" → cafe · Sábado à tarde · Águas Claras · até 4 km → Cheirin Bão - DF Plaza, Starbucks, Casa de Biscoitos Mineiros
- r1 "um café em Águas Claras à tarde" → cafe · Sábado à tarde · Águas Claras · até 4 km → Cheirin Bão - DF Plaza, Starbucks, Casa de Biscoitos Mineiros
- r0 "cafeteria acessível em Águas Claras de tarde" → cafe · Sábado à tarde · Águas Claras · até 4 km → Cheirin Bão - DF Plaza, Starbucks, Casa de Biscoitos Mineiros
- r1 "cafeteria acessível em Águas Claras de tarde" → cafe · Sábado à tarde · Águas Claras · até 4 km → Cheirin Bão - DF Plaza, Starbucks, Casa de Biscoitos Mineiros
- r0 "tomar um café em aguas claras" → cafe · Sábado à tarde · Águas Claras · até 4 km → Starbucks, Cheirin Bão - DF Plaza, Fabriquê Coffee CO
- r1 "tomar um café em aguas claras" → cafe · Sábado à tarde · Águas Claras · até 4 km → Starbucks, Cheirin Bão - DF Plaza, Fabriquê Coffee CO
- r0 "Algum lugar pra um café à tarde em Águas Claras" → cafe · Sábado à tarde · Águas Claras · até 4 km → Cheirin Bão - DF Plaza, Starbucks, Casa de Biscoitos Mineiros
- r1 "Algum lugar pra um café à tarde em Águas Claras" → cafe · Sábado à tarde · Águas Claras · até 4 km → Cheirin Bão - DF Plaza, Starbucks, Casa de Biscoitos Mineiros
- r0 "café da tarde em Águas Claras com acesso pra cadeirante" → cafe · Sábado à tarde · Águas Claras · até 4 km → Starbucks, Cheirin Bão - DF Plaza, Casa de Biscoitos Mineiros
- r1 "café da tarde em Águas Claras com acesso pra cadeirante" → cafe · Sábado à tarde · Águas Claras · até 4 km → Starbucks, Cheirin Bão - DF Plaza, Casa de Biscoitos Mineiros

### G-06
- r0 "Quero um café tranquilo no sábado à tarde" → cafe · Sábado à tarde · Guará · até 5 km → Fran's Café, Império do Crepe, Acervo Café
- r1 "Quero um café tranquilo no sábado à tarde" → cafe · Sábado à tarde · Guará · até 5 km → Fran's Café, Império do Crepe, Acervo Café
- r0 "café calminho sábado de tarde" → cafe · Sábado à tarde · Águas Claras · até 5 km → The Coffee, 002 cafés, chas e experiências, Um Biscoito
- r1 "café calminho sábado de tarde" → cafe · Sábado à tarde · Águas Claras · até 5 km → The Coffee, 002 cafés, chas e experiências, Um Biscoito
- r0 "Procuro uma cafeteria sossegada para sábado à tarde" → cafe · Sábado à tarde · Núcleo Bandeirante · até 5 km → Skina Drinks, Café dos Estados, INFOCAFÉ
- r1 "Procuro uma cafeteria sossegada para sábado à tarde" → cafe · Sábado à tarde · Núcleo Bandeirante · até 5 km → Skina Drinks, Café dos Estados, INFOCAFÉ
- r0 "sábado à tarde, um café sem barulho" → cafe · Sábado à tarde · Park Way · até 5 km → Café dos Estados, Skina Drinks, 002 cafés, chas e experiências
- r1 "sábado à tarde, um café sem barulho" → cafe · Sábado à tarde · Park Way · até 5 km → Café dos Estados, Skina Drinks, 002 cafés, chas e experiências
- r0 "Um café tranquilo sábado depois do almoço" → cafe · Sábado à tarde · Cruzeiro · até 5 km → California Coffee, Café do Ponto, Pastry
- r1 "Um café tranquilo sábado depois do almoço" → cafe · Sábado à tarde · Cruzeiro · até 5 km → California Coffee, Café do Ponto, Pastry

