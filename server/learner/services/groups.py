"""Study groups: a teacher creates a group and an invite code, a student
joins with the code, the teacher reads the group report (ПР-1, ФТ-9).

Ownership is checked on every call: a teacher sees only groups where
``teacher_id`` is theirs, and any other group answers 404, so its existence
is not told. The invite code is shown once and stored only as a hash.
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from ...core.errors import ApiError
from ...core.models import UserAccount
from ..models.personal import LessonProgress
from ..models.workspace import GroupInvite, GroupMember, StudyGroup
from .progress import error_stats, last_activity

# No 0/O, 1/I/L: the code is read aloud in class and typed by hand.
ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 8


def _hash(code: str) -> str:
    return hashlib.sha256(code.strip().upper().encode()).hexdigest()


def _own_group(session: Session, teacher: UserAccount, group_id: int) -> StudyGroup:
    group = session.get(StudyGroup, group_id)
    # An archived group behaves as gone: no codes, no report, no changes.
    if group is None or group.teacher_id != teacher.id or not group.is_active:
        raise ApiError(404, "group_not_found", "Group not found.")
    return group


def _member_count(session: Session, group_id: int) -> int:
    return session.scalar(
        select(func.count()).select_from(GroupMember)
        .where(GroupMember.study_group_id == group_id, GroupMember.status == "active")
    ) or 0


def create(session: Session, teacher: UserAccount, name: str) -> StudyGroup:
    name = name.strip()
    exists = session.scalar(select(StudyGroup.id).where(StudyGroup.teacher_id == teacher.id, StudyGroup.name == name))
    if exists:
        raise ApiError(409, "group_exists", "You already have a group with this name.")
    group = StudyGroup(teacher_id=teacher.id, name=name)
    session.add(group)
    session.flush()
    return group


def list_for_teacher(session: Session, teacher: UserAccount) -> list[dict[str, Any]]:
    groups = session.scalars(
        select(StudyGroup).where(StudyGroup.teacher_id == teacher.id, StudyGroup.is_active).order_by(StudyGroup.name)
    ).all()
    return [{"id": g.id, "name": g.name, "members": _member_count(session, g.id)} for g in groups]


def create_invite(session: Session, teacher: UserAccount, group_id: int, max_uses: int, days: int) -> dict[str, Any]:
    group = _own_group(session, teacher, group_id)
    code = "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))
    expires = datetime.now(UTC) + timedelta(days=days)
    # Application clock, like the end of a membership: the two are compared in join().
    session.add(GroupInvite(study_group_id=group.id, created_by=teacher.id, token_hash=_hash(code),
                            max_uses=max_uses, expires_at=expires, created_at=datetime.now(UTC)))
    session.flush()
    return {"code": code, "group_id": group.id, "max_uses": max_uses, "expires_at": expires}


def join(session: Session, student: UserAccount, code: str) -> dict[str, Any]:
    invalid = ApiError(404, "invite_invalid", "The code is wrong, expired or used up.")
    token = _hash(code)
    invite = session.scalars(select(GroupInvite).where(GroupInvite.token_hash == token)).first()
    if invite is None:
        raise invalid
    member = session.get(GroupMember, (invite.study_group_id, student.id))
    group = session.get(StudyGroup, invite.study_group_id)
    if member is not None and member.status == "active":
        return {"group_id": group.id, "name": group.name, "already_member": True}
    # Whoever left or was removed needs a code issued after that moment:
    # an old code in a class chat must not undo the teacher's decision.
    if member is not None and invite.created_at <= member.updated_at:
        raise invalid
    # Atomic: twenty students using the code in the same minute cannot exceed max_uses.
    used = session.execute(text(
        "UPDATE group_invite SET uses_count = uses_count + 1 "
        "WHERE token_hash = :t AND is_active AND uses_count < max_uses "
        "AND (expires_at IS NULL OR expires_at > now()) RETURNING study_group_id"
    ), {"t": token}).first()
    if used is None or not group.is_active:
        raise invalid
    if member is None:
        session.add(GroupMember(study_group_id=group.id, user_id=student.id, status="active",
                                joined_at=datetime.now(UTC)))
    else:
        member.status, member.joined_at = "active", datetime.now(UTC)
    session.flush()
    return {"group_id": group.id, "name": group.name, "already_member": False}


def list_for_student(session: Session, student: UserAccount) -> list[dict[str, Any]]:
    rows = session.execute(
        select(StudyGroup, UserAccount.full_name)
        .join(GroupMember, GroupMember.study_group_id == StudyGroup.id)
        .join(UserAccount, UserAccount.id == StudyGroup.teacher_id)
        .where(GroupMember.user_id == student.id, GroupMember.status == "active", StudyGroup.is_active)
        .order_by(StudyGroup.name)
    ).all()
    return [{"id": g.id, "name": g.name, "teacher": teacher} for g, teacher in rows]


def report(session: Session, teacher: UserAccount, group_id: int) -> dict[str, Any]:
    group = _own_group(session, teacher, group_id)
    members = session.execute(
        select(UserAccount)
        .join(GroupMember, GroupMember.user_id == UserAccount.id)
        .where(GroupMember.study_group_id == group.id, GroupMember.status == "active")
        .order_by(UserAccount.full_name)
    ).scalars().all()
    ids = [m.id for m in members]
    done: dict[int, list[int]] = {i: [] for i in ids}
    for row in session.scalars(select(LessonProgress).where(LessonProgress.user_id.in_(ids), LessonProgress.status == "completed")) if ids else []:
        done[row.user_id].append(row.score or 0)
    activity = last_activity(session, ids)
    students = [{
        "id": m.id, "name": m.full_name, "native_lang": m.native_lang,
        "completed_lessons": len(done[m.id]),
        "average_score": round(sum(done[m.id]) / len(done[m.id])) if done[m.id] else None,
        "last_activity": activity.get(m.id),
    } for m in members]
    return {
        "id": group.id, "name": group.name, "students": students,
        "active_last_7_days": sum(1 for s in students if s["last_activity"] and s["last_activity"] > datetime.now(UTC) - timedelta(days=7)),
        "errors": error_stats(session, ids, explain_lang="ru"),
    }


def _end_membership(session: Session, group_id: int, user_id: int) -> None:
    """Membership ends, the record stays: attempts and progress belong to the
    student and are not touched; the teacher simply stops seeing them."""
    member = session.get(GroupMember, (group_id, user_id))
    if member is None or member.status != "active":
        raise ApiError(404, "member_not_found", "This student is not in the group.")
    member.status, member.updated_at = "removed", datetime.now(UTC)
    session.flush()


def remove_member(session: Session, teacher: UserAccount, group_id: int, user_id: int) -> None:
    _own_group(session, teacher, group_id)
    _end_membership(session, group_id, user_id)


def leave(session: Session, student: UserAccount, group_id: int) -> None:
    group = session.get(StudyGroup, group_id)
    if group is None or not group.is_active:
        raise ApiError(404, "member_not_found", "You are not in this group.")
    _end_membership(session, group_id, student.id)


def archive(session: Session, teacher: UserAccount, group_id: int) -> None:
    """Archived, not deleted: assignments and history keep their group. The
    name gets a suffix so the teacher can open a new group with the same name."""
    group = _own_group(session, teacher, group_id)
    group.is_active = False
    group.name = f"{group.name} (архив {group.id})"
    session.execute(text("UPDATE group_invite SET is_active = false WHERE study_group_id = :g"), {"g": group.id})
    session.flush()
