# Juiz com e sem slots abertos vizinhos (deterministic, slot-aberto)

Juiz: `deepseek-flash` · 2026-12-10T17:32 UTC · 12 casos · mesma lista 5/12 · mesmo conjunto 5/12

| Nota | Sem slots | Com slots nos locais 4 a 6 |
|---|---|---|
| `busca_acessibilidade_exigida` | 1.00 | 1.00 |
| `busca_dentro_do_raio` | 0.93 | 0.93 |
| `busca_tem_resultado` | 0.75 | 0.75 |
| `juiz_conjunto` | 0.50 | 0.47 |
| `juiz_intencao` | 0.78 | 0.81 |
| `juiz_media` | 0.66 | 0.68 |
| `juiz_pedido` | 0.66 | 0.69 |
| `juiz_perfil` | 0.69 | 0.75 |
| `juiz_sem_violacao` | 0.70 | 0.70 |

## Por caso

### J-01: Quero um café tranquilo na Asa Sul no sábado à tarde para conversar

- Sem: The Coffee (0.32 km), Nosso Quadrado (1.72 km), Uai Bezinha! (1.33 km) · juiz 0.9375
- Com: The Coffee (0.32 km), Café da Mata (1.32 km, 2 no slot), Cáfe e um chêro (2.94 km, 2 no slot) · juiz 0.8959

### J-02: Uma caminhada num parque perto de casa no domingo de manhã

- Sem: Praça dos Eucaliptos (0.75 km), Praça da Pec Comunitaria 1/3 (0.35 km), Praça do Trabalhador (0.76 km) · juiz 0.6875
- Com: Praça do Cidadão (0.56 km, 2 no slot), Praça de entrequadras (1.51 km, 2 no slot), Praça dos Eucaliptos (0.75 km) · juiz 0.6875

### J-03: Bar animado em Taguatinga pra jogar e tomar uma cerveja na sexta à noite

- Sem: Canta Cerrado (0.31 km), Adega da Cachaça (0.53 km), Bar do Roberto (0.71 km) · juiz 0.4375
- Com: Usina Beer (2.06 km, 2 no slot), Destilaria (0.92 km, 2 no slot), Vosso Bar (2.43 km, 2 no slot) · juiz 0.5625

### J-04: Um lugar calmo e acessível pra cadeira de rodas para tomar café

- Sem: Starbucks (1.67 km), Cheirin Bão - DF Plaza (1.73 km) · juiz 0.875
- Com: Starbucks (1.67 km), Cheirin Bão - DF Plaza (1.73 km) · juiz 0.8125

### J-05: Quero ver uma exposição ou algo cultural no Plano Piloto no sábado à tarde

- Sem: nenhum · juiz None
- Com: nenhum · juiz None

### J-06: Almoço num restaurante no Gama com o pessoal

- Sem: Nova Opção (0.46 km), Quíncas (1.07 km), Supremo (0.94 km) · juiz 0.4375
- Com: Café com Leite (0.59 km, 2 no slot), Armazém 21 (0.94 km, 2 no slot), Nova Opção (0.46 km) · juiz 0.5

### J-07: Um lugar silencioso para um clube de leitura

- Sem: nenhum · juiz None
- Com: nenhum · juiz None

### J-08: Parque no Guará onde dê pra levar cachorro no fim da tarde

- Sem: Praça Cívica (0.26 km), parquinho enferrujado (0.95 km), Praça Marrom Glacê (0.69 km) · juiz 0.6459
- Com: beco qe 20 (0.91 km, 2 no slot), quadra de futvolei (0.93 km, 2 no slot), Praça Ordem e Progresso (1.2 km, 2 no slot) · juiz 0.6459

### J-09: Algum lugar com música ao vivo em Samambaia no sábado à noite

- Sem: Bar da Toinha Rock n Roll (1.64 km), Casa do Reggae (1.61 km), Bar e Buteco (1.2 km) · juiz 0.375
- Com: Bar da Toinha Rock n Roll (1.64 km), Bar e Buteco (1.2 km, 2 no slot), Bar e Buteco (1.23 km, 2 no slot) · juiz 0.4375

### J-10: Quero fazer um piquenique tranquilo num parque perto de mim

- Sem: canteiro central do Parque bosque do Sudoeste. (0.5 km), Bosque do Sudoeste - Parque Urbano (0.47 km), Praça das Motos (1.35 km) · juiz 0.8959
- Com: Praça Imprensa Nacional (1.35 km, 2 no slot), Praça dos Cogumelos (2.6 km, 2 no slot), canteiro central do Parque bosque do Sudoeste. (0.5 km) · juiz 0.9375

### J-11: um cafezinho de tarde

- Sem: lojas boom (2.01 km), Villa Verde Cafeteria e Produtos Naturais (3.87 km), Cafe Du Centre Jardim Botânico (5.9 km) · juiz 0.625
- Com: lojas boom (2.01 km), Villa Verde Cafeteria e Produtos Naturais (3.87 km), Cafe Du Centre Jardim Botânico (5.9 km) · juiz 0.625

### J-12: Jogos de tabuleiro na Asa Norte num lugar acessível, quinta à noite

- Sem: nenhum · juiz None
- Com: nenhum · juiz None

