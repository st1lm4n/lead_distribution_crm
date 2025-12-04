from sqlalchemy.orm import Session
from . import models, schemas
from typing import List, Optional
from sqlalchemy.exc import IntegrityError
from fastapi import HTTPException

# Операторы
def create_operator(db: Session, operator: schemas.OperatorCreate) -> models.Operator:
    try:
        db_operator = models.Operator(**operator.model_dump())
        db.add(db_operator)
        db.commit()
        db.refresh(db_operator)
        return db_operator
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Оператор с таким email уже существует"
        )


def get_operators(db: Session, skip: int = 0, limit: int = 100) -> List[models.Operator]:
    return db.query(models.Operator).offset(skip).limit(limit).all()


def update_operator_load(db: Session, operator_id: int, max_load: int, is_active: bool) -> Optional[models.Operator]:
    operator = db.query(models.Operator).filter(models.Operator.id == operator_id).first()
    if operator:
        operator.max_load = max_load
        operator.is_active = is_active
        db.commit()
        db.refresh(operator)
    return operator


# Источники
def create_source(db: Session, source: schemas.SourceCreate) -> models.Source:
    try:
        db_source = models.Source(**source.model_dump())
        db.add(db_source)
        db.commit()
        db.refresh(db_source)
        return db_source
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Источник с таким именем уже существует"
        )


def get_sources(db: Session, skip: int = 0, limit: int = 100) -> List[models.Source]:
    return db.query(models.Source).offset(skip).limit(limit).all()


# Веса операторов
def set_operator_weight(db: Session, weight: schemas.OperatorSourceWeightCreate) -> models.OperatorSourceWeight:
    # Проверяем, существует ли уже запись
    existing = db.query(models.OperatorSourceWeight).filter(
        models.OperatorSourceWeight.operator_id == weight.operator_id,
        models.OperatorSourceWeight.source_id == weight.source_id
    ).first()

    if existing:
        existing.weight = weight.weight
        db.commit()
        db.refresh(existing)
        return existing
    else:
        db_weight = models.OperatorSourceWeight(**weight.dict())
        db.add(db_weight)
        db.commit()
        db.refresh(db_weight)
        return db_weight


def get_source_weights(db: Session, source_id: int) -> List[models.OperatorSourceWeight]:
    return db.query(models.OperatorSourceWeight).filter(
        models.OperatorSourceWeight.source_id == source_id
    ).all()


# Лиды
def get_leads(db: Session, skip: int = 0, limit: int = 100) -> List[models.Lead]:
    return db.query(models.Lead).offset(skip).limit(limit).all()


def get_lead_contacts(db: Session, lead_id: int) -> List[models.Contact]:
    return db.query(models.Contact).filter(models.Contact.lead_id == lead_id).all()


# Обращения
def get_contacts(db: Session, skip: int = 0, limit: int = 100) -> List[models.Contact]:
    return db.query(models.Contact).offset(skip).limit(limit).all()


def get_contacts_by_operator(db: Session, operator_id: int) -> List[models.Contact]:
    return db.query(models.Contact).filter(models.Contact.operator_id == operator_id).all()


def get_contacts_by_source(db: Session, source_id: int) -> List[models.Contact]:
    return db.query(models.Contact).filter(models.Contact.source_id == source_id).all()


# Статистика
def get_distribution_stats(db: Session, source_id: int) -> List[dict]:
    """Получить статистику распределения по источникам"""
    stats = []

    weights = db.query(models.OperatorSourceWeight).filter(
        models.OperatorSourceWeight.source_id == source_id
    ).all()

    for weight in weights:
        assigned_count = db.query(models.Contact).filter(
            models.Contact.source_id == source_id,
            models.Contact.operator_id == weight.operator_id
        ).count()

        total_contacts = db.query(models.Contact).filter(
            models.Contact.source_id == source_id
        ).count()

        percentage = (assigned_count / total_contacts * 100) if total_contacts > 0 else 0

        stats.append({
            "source_id": source_id,
            "operator_id": weight.operator_id,
            "weight": weight.weight,
            "assigned_count": assigned_count,
            "percentage": round(percentage, 2)
        })

    return stats