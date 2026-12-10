export type NoiseLevel = 'baixo' | 'moderado' | 'alto'
export type NoiseTolerance = 'baixo' | 'moderado' | 'indiferente'
export type Sociability = 'introvertido' | 'extrovertido' | 'ambivertido'
export type ConversationStyle = 'profundas' | 'leves' | 'tanto_faz'
export type MeetingFrequency = 'semanal' | 'mensal' | 'ocasional'

export interface Coordinates {
  latitude: number
  longitude: number
}

export interface ScoreDecomposition {
  vector: number
  distance: number
  reputation: number
  compatibility: number
  total: number
}

export interface VerifiedVenue {
  placeId: string
  name: string
  amenity: string
  kind: string
  region: string
  address: string
  distanceKm: number
  distanceLabel: string
  time: string
  dateDay: string
  dateMonth: string
  dateWeekday: string
  hoursRange: string
  openUntil: string
  rating: string
  googleRating: number
  appRating: number
  groupSize: number
  tone: 'orange' | 'yellow' | 'brown'
  tag: string
  vibe: string
  noiseLevel: NoiseLevel
  wheelchair: 'yes' | 'limited' | 'no'
  isPublicVerified: true
  osmUrl: string
  osmLabel: string
  matchReason: string
  icebreakers: [string, string, string]
  categories: string[]
  scoreDecomposition: ScoreDecomposition
  /** Pessoas já no slot em formação deste local, no dia e turno do card (ausente: nenhum slot aberto). */
  openSlotMembers?: number | null
}

/** Resposta de POST /api/recommendations/v2 (Group_Agent + Communication_Agent). */
export interface RecommendationsResult {
  venues: VerifiedVenue[]
  /** Texto do agente de comunicação: só fatos auditados, avisos e a frase sobre o grupo. */
  message?: string | null
  /** Card com mais chance de formar grupo (um dos `venues`) e o porquê. */
  highlightPlaceId?: string | null
  highlightReason?: string | null
}

export interface InterpretedIntent {
  status: 'VALID' | 'OUT_OF_SCOPE' | 'NO_RESULTS'
  reason?: string
  activity: string
  vibe: string
  noiseTolerance: NoiseTolerance
  when: string
  region: string
  maxRadiusKm: number
  wheelchairRequired: boolean
  targetCategory: string
}

export interface MemberProfile {
  name: string
  initials: string
  since: string
  region: string
  maxRadiusKm: number
  interests: string[]
  sociability: Sociability
  conversationStyle: ConversationStyle
  frequency: MeetingFrequency
  wheelchairRequired: boolean
  noiseTolerance: NoiseTolerance
  largeText: boolean
  commitmentPoints: number
  noShowCount: number
  accountStatus: 'ativo' | 'alerta' | 'suspenso_temporario'
}

export interface ScheduledMeeting {
  id: string
  venue: VerifiedVenue
  activity: string
  status: 'em_formacao' | 'confirmado' | 'concluido' | 'cancelado' | 'cancelado_quorum'
  slotMembersCount: number
  confirmedCheckinCount: number
  checkedIn: boolean
  groupInterests: string[]
  /** Pauta do grupo: vazia até `icebreakersReleaseAt` (30 min antes do encontro). */
  icebreakers?: string[]
  icebreakersReleaseAt?: string | null
  satisfaction?: number
  safety?: number
  safetyIncident?: string
}

export const EMPTY_MEMBER_PROFILE: MemberProfile = {
  name: '',
  initials: 'MB',
  since: 'Membro Bubbles',
  region: 'Asa Sul',
  maxRadiusKm: 5,
  interests: [],
  sociability: 'ambivertido',
  conversationStyle: 'leves',
  frequency: 'semanal',
  wheelchairRequired: false,
  noiseTolerance: 'baixo',
  largeText: false,
  commitmentPoints: 100,
  noShowCount: 0,
  accountStatus: 'ativo',
}

export function makeInitials(fullName: string): string {
  const parts = fullName.trim().split(/\s+/).filter(Boolean)
  if (parts.length === 0) return 'MB'
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase()
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase()
}

export function formatWheelchairLabel(wheelchair: VerifiedVenue['wheelchair']): string {
  if (wheelchair === 'yes') return 'Acesso plano (PCD)'
  if (wheelchair === 'limited') return 'Acesso parcial'
  return 'Sem acesso plano'
}

/** Quantas pessoas já estão no Slot de Pareamento deste card. Só a contagem: nunca quem são. */
export function formatOpenSlotLabel(members: number | null | undefined): string | null {
  if (!members || members < 1) return null
  return members === 1 ? '1 pessoa já entrou' : `${members} pessoas já entraram`
}

/** Pauta Quebra-Gelo do grupo: só existe a partir de 30 min antes do encontro (`icebreakersReleaseAt`). */
export function icebreakerState(meeting: ScheduledMeeting): {
  released: boolean
  topics: string[]
  releaseAt: Date | null
  releaseLabel: string | null
} {
  const releaseAt = meeting.icebreakersReleaseAt ? new Date(meeting.icebreakersReleaseAt) : null
  // Cliente novo com API antiga (sem os campos): mostra a pauta do local, como antes.
  const topics = meeting.icebreakers ?? (meeting.icebreakersReleaseAt === undefined ? [...meeting.venue.icebreakers] : [])
  const releaseLabel = releaseAt
    ? releaseAt.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit', timeZone: 'America/Sao_Paulo' })
    : null
  return { released: topics.length > 0, topics, releaseAt, releaseLabel }
}
