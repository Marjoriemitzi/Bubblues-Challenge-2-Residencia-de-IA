"""Serviço e repositórios de domínio para Slots de Pareamento, Encontros e Reputação."""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Protocol, Tuple

from psycopg.types.json import Jsonb

from ..config import ensure_repo_paths
from ..db import get_connection
from ..schemas.discovery import CoordinatesSchema, ScoreDecompositionSchema, VerifiedVenueSchema
from ..schemas.meetings import (
    FeedbackRequest,
    FeedbackResponse,
    MeetingStatusType,
    ScheduledMeetingSchema,
)

ensure_repo_paths()

import encontro as _encontro_mod  # noqa: E402

logger = logging.getLogger("bubbles.meetings")

DEFAULT_GUEST_ID = "00000000-0000-0000-0000-000000000001"


def _gerar_pauta(interesses: List[str]) -> List[str]:
    fn = getattr(_encontro_mod, "_gerar_pauta_quebra_gelo", None)
    if callable(fn):
        topics = list(fn(interesses))
        if len(topics) >= 3:
            return topics[:3]
    base = [i for i in interesses if i] or ["convivência", "Brasília", "cultura"]
    return [
        f"O que vocês mais gostam de fazer no tempo livre sobre {base[0]}?",
        f"Qual lugar em Brasília combina melhor com {base[min(1, len(base) - 1)]}?",
        "Qual foi uma boa descoberta recente na cidade que vale compartilhar?",
    ]


def _reputacao_local(nota_google: Optional[float], nota_app: Optional[float]) -> float:
    fn = getattr(_encontro_mod, "calcular_reputacao_local", None)
    if callable(fn):
        return round(float(fn(nota_google, nota_app)), 2)
    g = float(nota_google) if nota_google is not None else float(nota_app or 4.7)
    a = float(nota_app) if nota_app is not None else g
    return round((0.4 * g) + (0.6 * a), 2)


class AccountSuspendedError(Exception):
    """Membro com suspensão temporária ativa por reincidência de No-Show (ADR-0003)."""


class MeetingNotFoundError(Exception):
    """Encontro ou Slot de Pareamento não encontrado."""


class MeetingRepository(Protocol):
    def get_member_state(self, member_id: Optional[str]) -> Dict[str, Any]: ...

    def lookup_venue_from_db(self, place_id: str) -> Optional[VerifiedVenueSchema]: ...

    def list_meetings(self, member_id: Optional[str]) -> List[ScheduledMeetingSchema]: ...

    def join_slot(
        self,
        member_id: Optional[str],
        place_id: str,
        activity: str,
        venue_hint: Optional[VerifiedVenueSchema] = None,
    ) -> ScheduledMeetingSchema: ...

    def confirm_checkin(
        self,
        member_id: Optional[str],
        meeting_id: str,
        coordinates: Optional[CoordinatesSchema] = None,
    ) -> ScheduledMeetingSchema: ...

    def cancel_early(
        self,
        member_id: Optional[str],
        meeting_id: str,
    ) -> ScheduledMeetingSchema: ...

    def submit_feedback(
        self,
        member_id: Optional[str],
        meeting_id: str,
        payload: FeedbackRequest,
    ) -> FeedbackResponse: ...


def _fallback_venue(place_id: str, activity: str) -> VerifiedVenueSchema:
    now_br = datetime.now(timezone.utc) - timedelta(hours=3)
    target = now_br + timedelta(days=2)
    months = ("JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ")
    weekdays = ("SEG", "TER", "QUA", "QUI", "SEX", "SÁB", "DOM")
    topics = _gerar_pauta([activity, "convivência local", "Brasília"])
    return VerifiedVenueSchema(
        placeId=str(place_id),
        name=f"Espaço Público Verificado #{place_id}",
        amenity="cafe",
        kind="Espaço público verificado",
        region="Asa Sul",
        address="Asa Sul, Brasília - DF",
        distanceKm=1.5,
        distanceLabel="1.5 km de distância",
        time="Sábado à tarde · 15:00 — 17:00",
        dateDay=f"{target.day:02d}",
        dateMonth=months[target.month - 1],
        dateWeekday=weekdays[target.weekday()],
        hoursRange="15:00 — 17:00",
        openUntil="20:00",
        rating="4.7",
        googleRating=4.7,
        appRating=4.8,
        groupSize=3,
        tone="orange",
        tag="Local verificado",
        vibe=activity,
        noiseLevel="baixo",
        wheelchair="yes",
        isPublicVerified=True,
        osmUrl=f"https://www.openstreetmap.org/node/{place_id}" if str(place_id).isdigit() else "https://www.openstreetmap.org",
        osmLabel=f"OSM node/{place_id}" if str(place_id).isdigit() else "OpenStreetMap DF",
        matchReason="Espaço público verificado no Distrito Federal para encontros de 3 a 8 pessoas.",
        icebreakers=(topics[0], topics[1], topics[2]),
        categories=["cafe"],
        scoreDecomposition=ScoreDecompositionSchema(
            vector=0.32,
            distance=0.20,
            reputation=0.14,
            compatibility=0.14,
            total=0.80,
        ),
    )


def _row_to_venue(row: Dict[str, Any], activity: str = "encontro") -> VerifiedVenueSchema:
    tags = row.get("tags") or {}
    if isinstance(tags, str):
        tags = json.loads(tags)
    amenity = row.get("categoria") or "cafe"
    region = tags.get("addr:suburb") or "Brasília"
    street = tags.get("addr:street")
    address = f"{street}, {region}, Brasília - DF" if street else f"{region}, Brasília - DF"
    osm_type = row.get("osm_type") or "node"
    osm_id = row.get("osm_id") or 0
    dist_m = float(row.get("distancia_m") or 1200.0)
    dist_km = round(dist_m / 1000.0, 2)
    wc_raw = str(tags.get("wheelchair", "limited")).lower()
    wheelchair = wc_raw if wc_raw in ("yes", "limited", "no") else "limited"
    noise_raw = str(tags.get("noise_level") or tags.get("nivel_ruido") or "baixo").lower()
    noise = noise_raw if noise_raw in ("baixo", "moderado", "alto") else "baixo"
    g_rating = float(row.get("nota_google") if row.get("nota_google") is not None else 4.7)
    a_rating = float(row.get("nota_app") if row.get("nota_app") is not None else 4.8)
    reputation = _reputacao_local(g_rating, a_rating)
    topics = _gerar_pauta([amenity, activity, region])

    return VerifiedVenueSchema(
        placeId=str(row["place_id"]),
        name=str(row["nome"]),
        amenity=amenity,
        kind=amenity.replace("_", " ").title(),
        region=region,
        address=address,
        distanceKm=dist_km,
        distanceLabel=f"{dist_km:.1f} km de distância",
        time="Sábado à tarde · 15:00 — 17:00",
        dateDay="05",
        dateMonth="DEZ",
        dateWeekday="SÁB",
        hoursRange="15:00 — 17:00",
        openUntil=str(tags.get("opening_hours") or "20:00")[:22],
        rating=f"{reputation:.1f}",
        googleRating=g_rating,
        appRating=a_rating,
        groupSize=3,
        tone="orange",
        tag="Local verificado",
        vibe=activity,
        noiseLevel=noise,  # type: ignore[arg-type]
        wheelchair=wheelchair,  # type: ignore[arg-type]
        isPublicVerified=True,
        osmUrl=f"https://www.openstreetmap.org/{osm_type}/{osm_id}",
        osmLabel=f"OSM {osm_type}/{osm_id}",
        matchReason="Local público verificado na base OpenStreetMap do Distrito Federal.",
        icebreakers=(topics[0], topics[1], topics[2]),
        categories=[amenity],
        scoreDecomposition=ScoreDecompositionSchema(
            vector=0.32,
            distance=0.20,
            reputation=round(min(1.0, reputation / 5.0 * 0.15), 4),
            compatibility=0.15,
            total=0.82,
        ),
    )


class PostgresMeetingRepository:
    """Persistência oficial de Slots de Pareamento, Check-in, Desistência e Feedback no PostgreSQL."""

    def get_member_state(self, member_id: Optional[str]) -> Dict[str, Any]:
        if not member_id:
            return {
                "member_id": None,
                "interests": [],
                "commitment_points": 100,
                "no_show_count": 0,
                "account_status": "ativo",
            }
        try:
            with get_connection(autocommit=True, dict_cursor=True) as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        SELECT member_id, interests, commitment_points, no_show_count, account_status
                        FROM members
                        WHERE member_id = %s
                        """,
                        (member_id,),
                    )
                    row = cur.fetchone()
                    if row:
                        return dict(row)
        except Exception as exc:
            logger.debug("Não foi possível ler estado do membro (%s); usando padrão.", type(exc).__name__)
        return {
            "member_id": member_id,
            "interests": [],
            "commitment_points": 100,
            "no_show_count": 0,
            "account_status": "ativo",
        }

    def lookup_venue_from_db(self, place_id: str) -> Optional[VerifiedVenueSchema]:
        try:
            pid = int(place_id)
        except ValueError:
            return None
        try:
            with get_connection(autocommit=True, dict_cursor=True) as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        SELECT place_id, nome, categoria, tipo_categoria, osm_id, osm_type,
                               tags, nota_google, nota_app
                        FROM places
                        WHERE place_id = %s
                        """,
                        (pid,),
                    )
                    row = cur.fetchone()
                    return _row_to_venue(dict(row)) if row else None
        except Exception:
            return None

    def _assemble_meeting(
        self,
        slot_row: Dict[str, Any],
        member_row: Optional[Dict[str, Any]],
        feedback_row: Optional[Dict[str, Any]],
    ) -> ScheduledMeetingSchema:
        snap = slot_row.get("venue_snapshot") or {}
        if isinstance(snap, str):
            snap = json.loads(snap)
        venue = VerifiedVenueSchema.model_validate(snap)

        group_interests = slot_row.get("group_interests") or []
        if isinstance(group_interests, str):
            group_interests = json.loads(group_interests)

        checked_in = bool(member_row.get("checked_in", False)) if member_row else False
        status_val: MeetingStatusType = slot_row["status"]
        if member_row and member_row.get("participation_status") == "desistencia_previa":
            status_val = "cancelado"

        return ScheduledMeetingSchema(
            id=str(slot_row["slot_id"]),
            venue=venue,
            activity=str(slot_row["activity"]),
            status=status_val,
            slotMembersCount=int(slot_row.get("slot_members_count", 3)),
            confirmedCheckinCount=int(slot_row.get("confirmed_checkin_count", 0)),
            checkedIn=checked_in,
            groupInterests=list(group_interests),
            satisfaction=int(feedback_row["satisfaction"]) if feedback_row else None,
            safety=int(feedback_row["safety"]) if feedback_row else None,
            safetyIncident=feedback_row.get("incident") if feedback_row else None,
        )

    def _slot_counts(self, cur: Any, slot_id: str) -> Tuple[int, int]:
        cur.execute(
            """
            SELECT
                COUNT(*) FILTER (WHERE participation_status != 'desistencia_previa') AS active_members,
                COUNT(*) FILTER (WHERE checked_in = TRUE AND participation_status != 'desistencia_previa') AS checked_in_count
            FROM slot_members
            WHERE slot_id = %s
            """,
            (slot_id,),
        )
        counts = cur.fetchone() or {}
        active_members = int(counts.get("active_members", 1))
        checked_in_count = int(counts.get("checked_in_count", 0))
        slot_display = max(3, active_members) if active_members >= 3 else active_members
        return slot_display, checked_in_count

    def list_meetings(self, member_id: Optional[str]) -> List[ScheduledMeetingSchema]:
        target_member = member_id or DEFAULT_GUEST_ID
        with get_connection(autocommit=True, dict_cursor=True) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT
                        ps.*,
                        sm.participation_status,
                        sm.checked_in,
                        mf.satisfaction,
                        mf.safety,
                        mf.incident
                    FROM pairing_slots ps
                    JOIN slot_members sm
                      ON sm.slot_id = ps.slot_id
                     AND sm.member_id = %s::uuid
                    LEFT JOIN meeting_feedbacks mf
                      ON mf.slot_id = ps.slot_id
                     AND mf.member_id = %s::uuid
                    ORDER BY ps.scheduled_at ASC, ps.created_at DESC
                    """,
                    (target_member, target_member),
                )
                rows = cur.fetchall()

        results: List[ScheduledMeetingSchema] = []
        for r in rows:
            row_dict = dict(r)
            snap = row_dict.get("venue_snapshot") or {}
            if isinstance(snap, str):
                snap = json.loads(snap)
            venue = VerifiedVenueSchema.model_validate(snap)
            interests = row_dict.get("group_interests") or []
            if isinstance(interests, str):
                interests = json.loads(interests)
            status_val: MeetingStatusType = row_dict["status"]
            if row_dict.get("participation_status") == "desistencia_previa":
                status_val = "cancelado"
            results.append(
                ScheduledMeetingSchema(
                    id=str(row_dict["slot_id"]),
                    venue=venue,
                    activity=str(row_dict["activity"]),
                    status=status_val,
                    slotMembersCount=max(3, int(venue.group_size)),
                    confirmedCheckinCount=1 if row_dict.get("checked_in") else 0,
                    checkedIn=bool(row_dict.get("checked_in", False)),
                    groupInterests=list(interests),
                    satisfaction=row_dict.get("satisfaction"),
                    safety=row_dict.get("safety"),
                    safetyIncident=row_dict.get("incident"),
                )
            )
        return results

    def join_slot(
        self,
        member_id: Optional[str],
        place_id: str,
        activity: str,
        venue_hint: Optional[VerifiedVenueSchema] = None,
    ) -> ScheduledMeetingSchema:
        member_state = self.get_member_state(member_id)
        if member_state.get("account_status") == "suspenso_temporario":
            raise AccountSuspendedError("Conta temporariamente suspensa por No-Show.")

        venue = venue_hint or self.lookup_venue_from_db(place_id) or _fallback_venue(place_id, activity)
        interests = list(dict.fromkeys([*(member_state.get("interests") or []), venue.kind, venue.vibe]))[:4]
        target_member = member_id or DEFAULT_GUEST_ID

        now = datetime.now(timezone.utc)
        scheduled_at = now + timedelta(days=2)
        checkin_opens_at = scheduled_at - timedelta(minutes=60)
        checkin_closes_at = scheduled_at - timedelta(minutes=30)
        slot_id = str(uuid.uuid4())

        initial_status: MeetingStatusType = "em_formacao"
        slot_members_count = 3

        with get_connection() as conn:
            with conn.cursor() as cur:
                if not member_id:
                    cur.execute(
                        """
                        INSERT INTO members (member_id, name, email, password_hash)
                        VALUES (%s::uuid, 'Visitante Bubbles', 'guest@bubbles.local', 'guest-no-login')
                        ON CONFLICT (member_id) DO NOTHING
                        """,
                        (DEFAULT_GUEST_ID,),
                    )

                cur.execute(
                    """
                    INSERT INTO pairing_slots (
                        slot_id, place_id, osm_type, osm_id, activity, turno,
                        scheduled_at, checkin_opens_at, checkin_closes_at,
                        status, min_quorum, max_members, group_interests, icebreakers, venue_snapshot
                    )
                    VALUES (
                        %s::uuid, %s, %s, %s, %s, %s,
                        %s, %s, %s,
                        %s, 3, 8, %s, %s, %s
                    )
                    RETURNING *
                    """,
                    (
                        slot_id,
                        str(venue.place_id),
                        venue.osm_label.split()[1].split("/")[0] if "/" in venue.osm_label else "node",
                        int(venue.osm_label.split("/")[1]) if "/" in venue.osm_label and venue.osm_label.split("/")[1].isdigit() else None,
                        activity.strip(),
                        "tarde",
                        scheduled_at,
                        checkin_opens_at,
                        checkin_closes_at,
                        initial_status,
                        Jsonb(interests),
                        Jsonb(list(venue.icebreakers)),
                        Jsonb(venue.model_dump(by_alias=True)),
                    ),
                )
                slot_row = dict(cur.fetchone())

                cur.execute(
                    """
                    INSERT INTO slot_members (slot_id, member_id, participation_status)
                    VALUES (%s::uuid, %s::uuid, 'alocado')
                    ON CONFLICT (slot_id, member_id) DO NOTHING
                    RETURNING *
                    """,
                    (slot_id, target_member),
                )
                member_row = dict(cur.fetchone() or {})
            conn.commit()

        slot_row["slot_members_count"] = slot_members_count
        slot_row["confirmed_checkin_count"] = 0
        return self._assemble_meeting(slot_row, member_row, None)

    def confirm_checkin(
        self,
        member_id: Optional[str],
        meeting_id: str,
        coordinates: Optional[CoordinatesSchema] = None,
    ) -> ScheduledMeetingSchema:
        target_member = member_id or DEFAULT_GUEST_ID
        now = datetime.now(timezone.utc)
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM pairing_slots WHERE slot_id = %s::uuid", (meeting_id,))
                slot = cur.fetchone()
                if not slot:
                    raise MeetingNotFoundError(f"Encontro '{meeting_id}' não encontrado.")

                cur.execute(
                    """
                    INSERT INTO slot_members (
                        slot_id, member_id, participation_status, checked_in,
                        checked_in_at, checkin_latitude, checkin_longitude
                    )
                    VALUES (%s::uuid, %s::uuid, 'confirmado_checkin', TRUE, %s, %s, %s)
                    ON CONFLICT (slot_id, member_id) DO UPDATE
                    SET participation_status = 'confirmado_checkin',
                        checked_in = TRUE,
                        checked_in_at = EXCLUDED.checked_in_at,
                        checkin_latitude = COALESCE(EXCLUDED.checkin_latitude, slot_members.checkin_latitude),
                        checkin_longitude = COALESCE(EXCLUDED.checkin_longitude, slot_members.checkin_longitude)
                    RETURNING *
                    """,
                    (
                        meeting_id,
                        target_member,
                        now,
                        coordinates.latitude if coordinates else None,
                        coordinates.longitude if coordinates else None,
                    ),
                )
                member_row = dict(cur.fetchone())
                slot_display, checked_in_count = self._slot_counts(cur, meeting_id)
            conn.commit()

        slot_dict = dict(slot)
        slot_dict["slot_members_count"] = slot_display
        slot_dict["confirmed_checkin_count"] = max(1, checked_in_count)
        return self._assemble_meeting(slot_dict, member_row, None)

    def cancel_early(self, member_id: Optional[str], meeting_id: str) -> ScheduledMeetingSchema:
        target_member = member_id or DEFAULT_GUEST_ID
        now = datetime.now(timezone.utc)
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM pairing_slots WHERE slot_id = %s::uuid", (meeting_id,))
                slot = cur.fetchone()
                if not slot:
                    raise MeetingNotFoundError(f"Encontro '{meeting_id}' não encontrado.")

                cur.execute(
                    """
                    UPDATE slot_members
                    SET participation_status = 'desistencia_previa',
                        checked_in = FALSE,
                        cancelled_early_at = %s
                    WHERE slot_id = %s::uuid AND member_id = %s::uuid
                    RETURNING *
                    """,
                    (now, meeting_id, target_member),
                )
                member_row = cur.fetchone()
            conn.commit()

        slot_dict = dict(slot)
        slot_dict["status"] = "cancelado"
        return self._assemble_meeting(slot_dict, dict(member_row) if member_row else None, None)

    def submit_feedback(
        self,
        member_id: Optional[str],
        meeting_id: str,
        payload: FeedbackRequest,
    ) -> FeedbackResponse:
        target_member = member_id or DEFAULT_GUEST_ID
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM pairing_slots WHERE slot_id = %s::uuid", (meeting_id,))
                slot = cur.fetchone()
                if not slot:
                    raise MeetingNotFoundError(f"Encontro '{meeting_id}' não encontrado.")

                feedback_id = str(uuid.uuid4())
                cur.execute(
                    """
                    INSERT INTO meeting_feedbacks (
                        feedback_id, slot_id, member_id, place_id, osm_type, osm_id,
                        satisfaction, safety, attended_count, incident, comment, meet_again
                    )
                    VALUES (%s::uuid, %s::uuid, %s::uuid, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (slot_id, member_id) DO UPDATE
                    SET satisfaction = EXCLUDED.satisfaction,
                        safety = EXCLUDED.safety,
                        attended_count = EXCLUDED.attended_count,
                        incident = EXCLUDED.incident,
                        comment = EXCLUDED.comment,
                        meet_again = EXCLUDED.meet_again
                    RETURNING *
                    """,
                    (
                        feedback_id,
                        meeting_id,
                        target_member,
                        slot["place_id"],
                        slot.get("osm_type"),
                        slot.get("osm_id"),
                        payload.satisfaction,
                        payload.safety,
                        payload.attended_count,
                        payload.incident,
                        payload.comment,
                        payload.meet_again,
                    ),
                )
                fb_row = dict(cur.fetchone())

                cur.execute(
                    "UPDATE pairing_slots SET status = 'concluido', updated_at = NOW() WHERE slot_id = %s::uuid RETURNING *",
                    (meeting_id,),
                )
                slot_dict = dict(cur.fetchone())

                updated_app_rating: Optional[float] = None
                try:
                    pid_int = int(slot["place_id"])
                    cur.execute(
                        "SELECT AVG(satisfaction::float) AS avg_sat FROM meeting_feedbacks WHERE place_id = %s",
                        (str(pid_int),),
                    )
                    avg_row = cur.fetchone()
                    if avg_row and avg_row.get("avg_sat") is not None:
                        updated_app_rating = round(float(avg_row["avg_sat"]), 2)
                        cur.execute(
                            "UPDATE places SET nota_app = %s WHERE place_id = %s",
                            (updated_app_rating, pid_int),
                        )
                except ValueError:
                    pass

                member_state = self.get_member_state(member_id)
            conn.commit()

        meeting_schema = self._assemble_meeting(slot_dict, None, fb_row)
        return FeedbackResponse(
            message="Avaliação registrada com sucesso.",
            meeting=meeting_schema,
            updatedAppRating=updated_app_rating,
            commitmentPoints=int(member_state.get("commitment_points", 100)),
            accountStatus=member_state.get("account_status", "ativo"),
        )


class InMemoryMeetingRepository:
    """Repositório em memória para testes unitários rápidos."""

    def __init__(self, member_repo: Optional[Any] = None) -> None:
        self._member_repo = member_repo
        self.meetings: Dict[str, ScheduledMeetingSchema] = {}
        self.feedbacks: List[Dict[str, Any]] = []

    def _member_profile(self, member_id: Optional[str]) -> Dict[str, Any]:
        if member_id and self._member_repo is not None:
            row = self._member_repo.get_by_id(member_id)
            if row:
                return row
        return {
            "interests": ["Cafés & conversas", "Livros & leitura"],
            "commitment_points": 100,
            "no_show_count": 0,
            "account_status": "ativo",
        }

    def list_meetings(self, member_id: Optional[str]) -> List[ScheduledMeetingSchema]:
        return list(self.meetings.values())

    def join_slot(
        self,
        member_id: Optional[str],
        place_id: str,
        activity: str,
        venue_hint: Optional[VerifiedVenueSchema] = None,
    ) -> ScheduledMeetingSchema:
        prof = self._member_profile(member_id)
        if prof.get("account_status") == "suspenso_temporario":
            raise AccountSuspendedError("Conta temporariamente suspensa por No-Show.")

        venue = venue_hint or _fallback_venue(place_id, activity)
        interests = list(dict.fromkeys([*(prof.get("interests") or []), venue.kind, venue.vibe]))[:4]
        meeting_id = f"slot-{uuid.uuid4().hex[:8]}"
        meeting = ScheduledMeetingSchema(
            id=meeting_id,
            venue=venue,
            activity=activity.strip(),
            status="em_formacao",
            slotMembersCount=3,
            confirmedCheckinCount=0,
            checkedIn=False,
            groupInterests=interests,
        )
        self.meetings[meeting_id] = meeting
        return meeting

    def confirm_checkin(
        self,
        member_id: Optional[str],
        meeting_id: str,
        coordinates: Optional[CoordinatesSchema] = None,
    ) -> ScheduledMeetingSchema:
        current = self.meetings.get(meeting_id)
        if not current:
            raise MeetingNotFoundError(f"Encontro '{meeting_id}' não encontrado.")
        next_checked = not current.checked_in
        next_count = max(1, current.confirmed_checkin_count + (1 if next_checked else -1))
        updated = current.model_copy(
            update={
                "checked_in": next_checked,
                "confirmed_checkin_count": next_count,
                "status": "confirmado" if next_checked else current.status,
            }
        )
        self.meetings[meeting_id] = updated
        return updated

    def cancel_early(self, member_id: Optional[str], meeting_id: str) -> ScheduledMeetingSchema:
        current = self.meetings.get(meeting_id)
        if not current:
            raise MeetingNotFoundError(f"Encontro '{meeting_id}' não encontrado.")
        updated = current.model_copy(update={"status": "cancelado", "checked_in": False})
        self.meetings[meeting_id] = updated
        return updated

    def submit_feedback(
        self,
        member_id: Optional[str],
        meeting_id: str,
        payload: FeedbackRequest,
    ) -> FeedbackResponse:
        current = self.meetings.get(meeting_id)
        if not current:
            raise MeetingNotFoundError(f"Encontro '{meeting_id}' não encontrado.")

        updated = current.model_copy(
            update={
                "status": "concluido",
                "satisfaction": payload.satisfaction,
                "safety": payload.safety,
                "safety_incident": payload.incident,
            }
        )
        self.meetings[meeting_id] = updated
        self.feedbacks.append({"meeting_id": meeting_id, "member_id": member_id, **payload.model_dump()})

        prof = self._member_profile(member_id)
        current_app = float(current.venue.app_rating)
        new_app = round((current_app * 0.7) + (float(payload.satisfaction) * 0.3), 2)

        return FeedbackResponse(
            message="Avaliação registrada com sucesso.",
            meeting=updated,
            updatedAppRating=new_app,
            commitmentPoints=int(prof.get("commitment_points", 100)),
            accountStatus=prof.get("account_status", "ativo"),
        )


_default_meeting_repo = PostgresMeetingRepository()


def get_meeting_repository() -> MeetingRepository:
    return _default_meeting_repo
