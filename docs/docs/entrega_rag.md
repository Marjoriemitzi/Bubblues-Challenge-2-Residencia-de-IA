Base de conhecimento: Aplicável, por meio de uma tabela de locais do DF (OSM), limpa, sem duplicatas, com colunas padronizadas, medidas geométricas, vetor de dimensões, e data lineage, acompanhando um dicionário desses dados.

Mínimo de 20 documentos: Aplicável, mas de outra forma; Cada local é um "documento", um registro com origem rastreável (tipo e id do OSM + data do extrato). Dentro desses, é bom ter um conjunto de referência (espécie de golden dataset, para evals), que o grupo vai validar à mão.

Estratégia de chunking: Não aplica (falar com Jefferson). Não temos texto para dividir, mas no lugar podemos falar da definição da unidade de recuperação, ex: o que conta como um local, como unir ponto e polígono do mesmo estabelecimento, como tratar parques com vários elementos e as etiquetas que entram.

Estratégia de embedding: Aplicável, mas de outra forma. O vetor do local vai ser numérico, nas dimensões de interesse, calculado por uma tabela de regras versionada. Ex: um parque tem 0.8 de natureza (pois nem todo parque é arborizado), e 0.2 de esporte (pois alguns parques tem quadra). Isso vira um vetor, e aí podemos descrever dimensões, regras, como normalizar, qual a métrica utilizada (distancia do cosseno, por exemplo), e como o pedido do usuário pode ser um vetor no mesmo espaço.

Banco vetorial: Aplicável, pois usaremos PostgreSQL com PostGIS e pgvector. Uma coluna vetorial por local no pgvector.

Consulta submetida: Aplicável, vai ser o texto livre interpretado pela LLM em estrutura validada

Recuperação dos mais relevantes: Aplicável, vai ser a consulta que vai unir diferentes filtros (raio, tipo, horário) com similaridade entre vetores, devolvendo os top-k com decomposição do score deles (para entendermos o tanto que cada fator contribuiu para a pontuação final).

Resposta fundamentada: Aplicável, a explicação vai ser a partir apenas dos registros recuperados e se abstém quando faltam dados.

Evidência de fontes: Registro por resposta, com o link de cada local no OSM. Aqui, a gente pode fazer assim: - A cconsulta original e a estrutura interpretada; - Os locais recuperados, cada um com tipo e id do OSM (e o link pro OSM), data do extrato, atributos utilizados para a busca (chave=valor), versão da tabela de regras, vetor, score e a decomposição do score.

Diagrama de arquitetura: Aplicável, podemos dividir em três camadas: - Camada de ingestão offline, com download do extrato OSM baseado no recorte do geofabrik do DF -> limpeza (dedupl. e união) -> vetores (regras e clusters) -> carga (tabela curada). - Tudo isso vai pro nosso banco (PostgreSQL, PostGIS, pgvector) -> tabela curada de locais, com data lineage. - Consulta online, por pedido em texto livre -> interpretação da LLM (text to json) -> busca (código, sem LLM) -> resposta (LLM + evidências).

Pipeline de ingestão: Aplicável, por meio do pipeline do OSM (extrato -> recorte -> importação -> limpeza e dedup -> medidas -> vetores -> carga no banco) e do (talvez, se der tempo agora) pipeline do TripAdvisor (a desenhar ainda).
