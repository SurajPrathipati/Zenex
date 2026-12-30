from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.discovery.models import Skill

DEFAULT_SKILLS: list[tuple[str, str, str]] = [
    ("c-programming", "C Programming", "Computer Science"),
    ("data-structures", "Data Structures", "Computer Science"),
    ("algorithms", "Algorithms", "Computer Science"),
    ("operating-systems", "Operating Systems", "Computer Science"),
    ("python", "Python", "Computer Science"),
    ("web-development", "Web Development", "Computer Science"),
    ("dbms", "DBMS", "Computer Science"),
    ("computer-networks", "Computer Networks", "Computer Science"),
    ("thermodynamics", "Thermodynamics", "Mechanical Engineering"),
    ("fluid-mechanics", "Fluid Mechanics", "Mechanical Engineering"),
    ("machine-design", "Machine Design", "Mechanical Engineering"),
    ("digital-electronics", "Digital Electronics", "Electronics & Communication"),
    ("microprocessors", "Microprocessors", "Electronics & Communication"),
    ("circuit-theory", "Circuit Theory", "Electrical Engineering"),
    ("structural-analysis", "Structural Analysis", "Civil Engineering"),
    ("upsc", "UPSC", "Government Services"),
    ("nta", "NTA Exams", "Government Services"),
]


def seed_default_skills(db: Session) -> int:
    """Idempotently insert canonical Zenex skills."""
    existing = set(db.scalars(select(Skill.slug)).all())
    added = 0
    for slug, name, category in DEFAULT_SKILLS:
        if slug not in existing:
            db.add(Skill(slug=slug, name=name, category=category))
            added += 1
    if added:
        db.commit()
    return added
