"""
CRUD operations for all models.
"""

from typing import List, Optional, Sequence
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.models.statute import Statute
from app.models.judgment import Judgment
from app.models.citation import StatuteJudgmentCitation, JudgmentJudgmentCitation
from app.models.procedure import ProceduralGuide
from app.models.document_template import DocumentTemplate
from app.core.security import hash_password


# ── Users ────────────────────────────────────────────────────────────────────

async def get_user_by_id(db: AsyncSession, user_id: int) -> Optional[User]:
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


async def get_user_by_email(db: AsyncSession, email: str) -> Optional[User]:
    result = await db.execute(select(User).where(User.email == email))
    return result.scalar_one_or_none()


async def create_user(db: AsyncSession, email: str, password: str, full_name: str = "") -> User:
    user = User(email=email, hashed_password=hash_password(password), full_name=full_name)
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


# ── Statutes ─────────────────────────────────────────────────────────────────

async def get_statute(db: AsyncSession, statute_id: int) -> Optional[Statute]:
    result = await db.execute(select(Statute).where(Statute.id == statute_id))
    return result.scalar_one_or_none()


async def get_statutes(
    db: AsyncSession,
    skip: int = 0,
    limit: int = 50,
    category: Optional[str] = None,
) -> Sequence[Statute]:
    query = select(Statute).where(Statute.is_active == True)
    if category:
        query = query.where(Statute.category == category)
    query = query.offset(skip).limit(limit).order_by(Statute.enactment_year.desc())
    result = await db.execute(query)
    return result.scalars().all()


async def create_statute(db: AsyncSession, **kwargs) -> Statute:
    statute = Statute(**kwargs)
    db.add(statute)
    await db.commit()
    await db.refresh(statute)
    return statute


async def get_statutes_not_indexed(db: AsyncSession, limit: int = 100) -> Sequence[Statute]:
    result = await db.execute(
        select(Statute).where(Statute.vector_indexed == False).limit(limit)
    )
    return result.scalars().all()


async def mark_statute_indexed(db: AsyncSession, statute_id: int) -> None:
    statute = await get_statute(db, statute_id)
    if statute:
        statute.vector_indexed = True
        await db.commit()


# ── Judgments ─────────────────────────────────────────────────────────────────

async def get_judgment(db: AsyncSession, judgment_id: int) -> Optional[Judgment]:
    result = await db.execute(select(Judgment).where(Judgment.id == judgment_id))
    return result.scalar_one_or_none()


async def get_judgment_by_citation(db: AsyncSession, citation: str) -> Optional[Judgment]:
    result = await db.execute(select(Judgment).where(Judgment.citation == citation))
    return result.scalar_one_or_none()


async def get_judgments(
    db: AsyncSession,
    skip: int = 0,
    limit: int = 50,
    court: Optional[str] = None,
    year: Optional[int] = None,
) -> Sequence[Judgment]:
    query = select(Judgment)
    if court:
        query = query.where(Judgment.court == court)
    if year:
        query = query.where(Judgment.year == year)
    query = query.offset(skip).limit(limit).order_by(Judgment.year.desc())
    result = await db.execute(query)
    return result.scalars().all()


async def create_judgment(db: AsyncSession, **kwargs) -> Judgment:
    judgment = Judgment(**kwargs)
    db.add(judgment)
    await db.commit()
    await db.refresh(judgment)
    return judgment


# ── Citations ─────────────────────────────────────────────────────────────────

async def get_judgments_citing_statute(
    db: AsyncSession, statute_id: int
) -> Sequence[StatuteJudgmentCitation]:
    result = await db.execute(
        select(StatuteJudgmentCitation).where(
            StatuteJudgmentCitation.statute_id == statute_id
        )
    )
    return result.scalars().all()


async def get_statutes_cited_by_judgment(
    db: AsyncSession, judgment_id: int
) -> Sequence[StatuteJudgmentCitation]:
    result = await db.execute(
        select(StatuteJudgmentCitation).where(
            StatuteJudgmentCitation.judgment_id == judgment_id
        )
    )
    return result.scalars().all()


async def create_statute_judgment_citation(
    db: AsyncSession,
    judgment_id: int,
    statute_id: int,
    citation_type: str,
    section_reference: str = "",
) -> StatuteJudgmentCitation:
    cit = StatuteJudgmentCitation(
        judgment_id=judgment_id,
        statute_id=statute_id,
        citation_type=citation_type,
        section_reference=section_reference,
    )
    db.add(cit)
    await db.commit()
    await db.refresh(cit)
    return cit


# ── Procedural Guides ─────────────────────────────────────────────────────────

async def get_all_procedures(db: AsyncSession) -> Sequence[ProceduralGuide]:
    result = await db.execute(select(ProceduralGuide).order_by(ProceduralGuide.action_type))
    return result.scalars().all()


async def get_procedure_by_type(
    db: AsyncSession, action_type: str
) -> Optional[ProceduralGuide]:
    result = await db.execute(
        select(ProceduralGuide).where(ProceduralGuide.action_type == action_type)
    )
    return result.scalar_one_or_none()


async def create_procedure(db: AsyncSession, **kwargs) -> ProceduralGuide:
    guide = ProceduralGuide(**kwargs)
    db.add(guide)
    await db.commit()
    await db.refresh(guide)
    return guide


# ── Document Templates ────────────────────────────────────────────────────────

async def get_all_document_templates(db: AsyncSession) -> Sequence[DocumentTemplate]:
    result = await db.execute(
        select(DocumentTemplate).where(DocumentTemplate.is_active == True)
    )
    return result.scalars().all()


async def get_document_template(
    db: AsyncSession, doc_type: str
) -> Optional[DocumentTemplate]:
    result = await db.execute(
        select(DocumentTemplate).where(DocumentTemplate.document_type == doc_type)
    )
    return result.scalar_one_or_none()


async def create_document_template(db: AsyncSession, **kwargs) -> DocumentTemplate:
    template = DocumentTemplate(**kwargs)
    db.add(template)
    await db.commit()
    await db.refresh(template)
    return template
