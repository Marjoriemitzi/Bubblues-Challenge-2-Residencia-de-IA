# Juiz com e sem slots abertos vizinhos (llm, slot-aberto)

Juiz: `deepseek-flash` · 2026-12-10T17:34 UTC · 12 casos · mesma lista 4/12 · mesmo conjunto 4/12

| Nota | Sem slots | Com slots nos locais 4 a 6 |
|---|---|---|
| `busca_acessibilidade_exigida` | 1.00 | 1.00 |
| `busca_dentro_do_raio` | 0.73 | 0.70 |
| `busca_tem_resultado` | 0.92 | 0.92 |
| `juiz_conjunto` | 0.41 | 0.45 |
| `juiz_intencao` | 0.73 | 0.68 |
| `juiz_media` | 0.58 | 0.61 |
| `juiz_pedido` | 0.54 | 0.59 |
| `juiz_perfil` | 0.64 | 0.70 |
| `juiz_sem_violacao` | 0.45 | 0.42 |

## Por caso

### J-01: Quero um café tranquilo na Asa Sul no sábado à tarde para conversar

- Sem: The Coffee (0.32 km), Magrelas Café (0.26 km), Nosso Quadrado (1.72 km) · juiz 0.9375
- Com: The Coffee (0.32 km), Café da Mata (1.32 km, 2 no slot), Nosso Quadrado (1.72 km, 2 no slot) · juiz 0.9375

### J-02: Uma caminhada num parque perto de casa no domingo de manhã

- Sem: Praça da Pec Comunitaria 1/3 (0.35 km), Praça do Cidadão (0.56 km), Praça dos Eucaliptos (0.75 km) · juiz 0.6875
- Com: Praça da Pec Comunitaria 1/3 (0.35 km), Praça do Trabalhador (0.76 km, 2 no slot), Praça Morro da Fumaça (1.62 km, 2 no slot) · juiz 0.8125

### J-03: Bar animado em Taguatinga pra jogar e tomar uma cerveja na sexta à noite

- Sem: Beta Lounge Bar (0.91 km), Bar dos amigos (1.69 km), Bar e Restaurante do Cabeça (0.2 km) · juiz 0.4583
- Com: Bar dos amigos (1.69 km, 2 no slot), Adega da Cachaça (0.93 km, 2 no slot), Bar do Galego (2.05 km, 2 no slot) · juiz 0.5625

### J-04: Um lugar calmo e acessível pra cadeira de rodas para tomar café

- Sem: Cheirin Bão - DF Plaza (4.05 km), Starbucks (4.09 km), Casa de Biscoitos Mineiros (5.57 km) · juiz 0.4583
- Com: Cheirin Bão - DF Plaza (4.05 km), Starbucks (4.09 km), Casa de Biscoitos Mineiros (5.57 km) · juiz 0.4583

### J-05: Quero ver uma exposição ou algo cultural no Plano Piloto no sábado à tarde

- Sem: Espaço Cultural Alexandre Innecco (5.16 km), studiozin e Buraco TT (5.23 km), Parque nacional de Brasília (2.83 km) · juiz 0.625
- Com: Espaço Cultural Alexandre Innecco (5.16 km), studiozin e Buraco TT (5.23 km), Teatro Eva Hertz (5.54 km) · juiz 0.5834

### J-06: Almoço num restaurante no Gama com o pessoal

- Sem: Nova Opção (0.46 km), Armazém 21 (0.94 km), WM Buffet Eventos (0.5 km) · juiz 0.3959
- Com: Nova Opção (0.46 km), Café com Leite (0.59 km, 2 no slot), Restaurante Comunitário do Gama (0.62 km, 2 no slot) · juiz 0.4375

### J-07: Um lugar silencioso para um clube de leitura

- Sem: nenhum · juiz None
- Com: nenhum · juiz None

### J-08: Parque no Guará onde dê pra levar cachorro no fim da tarde

- Sem: area verde na qe 20 (0.71 km), Praça Marrom Glacê (0.84 km), Praça Cívica (1.02 km) · juiz 0.6875
- Com: Praça Marrom Glacê (0.84 km), beco qe 20 (0.64 km, 2 no slot), parquinho enferrujado (1.7 km, 2 no slot) · juiz 0.5416

### J-09: Algum lugar com música ao vivo em Samambaia no sábado à noite

- Sem: Bar da Toinha Rock n Roll (1.2 km), Toinha Rock Pub (1.2 km), Zeus Lounge Bar (0.53 km) · juiz 0.375
- Com: Bar da Toinha Rock n Roll (0.95 km), Toinha Rock Pub (0.94 km), Casa do Reggae (2.22 km) · juiz 0.4375

### J-10: Quero fazer um piquenique tranquilo num parque perto de mim

- Sem: Bosque do Sudoeste - Parque Urbano (0.6 km), canteiro central do Parque bosque do Sudoeste. (0.61 km), Praça das Motos (1.48 km) · juiz 0.75
- Com: canteiro central do Parque bosque do Sudoeste. (0.61 km), Praça da Paroquia Santa Teresinha (1.19 km, 2 no slot), Praça das Motos (1.48 km, 2 no slot) · juiz 0.8959

### J-11: um cafezinho de tarde

- Sem: lojas boom (2.01 km), Villa Verde Cafeteria e Produtos Naturais (3.87 km), Cafe Du Centre Jardim Botânico (5.9 km) · juiz 0.625
- Com: lojas boom (2.01 km), Villa Verde Cafeteria e Produtos Naturais (3.87 km), Cafe Du Centre Jardim Botânico (5.9 km, 2 no slot) · juiz 0.625

### J-12: Jogos de tabuleiro na Asa Norte num lugar acessível, quinta à noite

- Sem: Biblioteca Central da UnB (1.73 km), SESI Lab (3.71 km), Caixa Cultural (4.55 km) · juiz 0.375
- Com: Biblioteca Central da UnB (1.73 km), SESI Lab (3.71 km), Caixa Cultural (4.55 km) · juiz 0.375

