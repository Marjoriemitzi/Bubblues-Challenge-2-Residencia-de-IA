/**
 * Regiões do DF sugeridas no Perfil Base e no pedido: bairros do Plano Piloto mais citados e as 35 Regiões
 * Administrativas oficiais (nomes iguais aos da tabela `regioes`). Mesma lista de backend/app/regions.py e de frontend/src/data/regioes.ts,
 * conferida pelo teste backend/tests/test_regions.py.
 */
export const REGIOES_SUGERIDAS: readonly string[] = [
  'Asa Sul', 'Asa Norte', 'Setor Noroeste', 'Vila Planalto',
  'Água Quente', 'Águas Claras', 'Arapoanga', 'Arniqueira', 'Brazlândia', 'Candangolândia', 'Ceilândia',
  'Cruzeiro', 'Fercal', 'Gama', 'Guará', 'Itapoã', 'Jardim Botânico', 'Lago Norte', 'Lago Sul',
  'Núcleo Bandeirante', 'Paranoá', 'Park Way', 'Planaltina', 'Plano Piloto', 'Recanto das Emas',
  'Riacho Fundo', 'Riacho Fundo II', 'Samambaia', 'Santa Maria', 'São Sebastião', 'SCIA', 'SIA',
  'Sobradinho', 'Sobradinho II', 'Sol Nascente/Pôr do Sol', 'Sudoeste e Octogonal', 'Taguatinga',
  'Varjão', 'Vicente Pires',
]

export function normalizarRegiao(texto: string): string {
  return texto
    .normalize('NFKD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, ' ')
    .trim()
}

/** Regiões cujo nome contém o termo buscado (sem acento e sem diferenciar maiúsculas). */
export function filtrarRegioes(termo: string, regioes: readonly string[] = REGIOES_SUGERIDAS): string[] {
  const chave = normalizarRegiao(termo)
  if (!chave) return [...regioes]
  return regioes.filter((r) => normalizarRegiao(r).includes(chave))
}
