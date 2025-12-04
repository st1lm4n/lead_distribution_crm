import random
from typing import List, Optional
from sqlalchemy.orm import Session
from . import models


class DistributionService:
    @staticmethod
    def find_or_create_lead(db: Session, phone: str, email: Optional[str] = None,
                            name: Optional[str] = None) -> models.Lead:
        """Найти существующего лида по телефону или создать нового"""
        lead = db.query(models.Lead).filter(models.Lead.phone == phone).first()

        if not lead:
            lead = models.Lead(
                phone=phone,
                email=email,
                name=name
            )
            db.add(lead)
            db.commit()
            db.refresh(lead)

        return lead

    @staticmethod
    def get_eligible_operators(db: Session, source_id: int) -> List[models.Operator]:
        """Получить доступных операторов для источника с учетом нагрузки"""
        # Находим операторов, назначенных на этот источник
        weights = db.query(models.OperatorSourceWeight).filter(
            models.OperatorSourceWeight.source_id == source_id
        ).all()

        eligible_operators = []

        for weight in weights:
            operator = db.query(models.Operator).filter(
                models.Operator.id == weight.operator_id,
                models.Operator.is_active == True,
                models.Operator.current_load < models.Operator.max_load
            ).first()

            if operator:
                eligible_operators.append({
                    "operator": operator,
                    "weight": weight.weight
                })

        return eligible_operators

    @staticmethod
    def select_operator_by_weight(eligible_operators: List[dict]) -> Optional[models.Operator]:
        """Выбрать оператора с учетом весов"""
        if not eligible_operators:
            return None

        # Создаем взвешенный список
        weighted_list = []
        for item in eligible_operators:
            weighted_list.extend([item["operator"]] * item["weight"])

        # Выбираем случайного оператора с учетом весов
        return random.choice(weighted_list)

    @staticmethod
    def distribute_contact(db: Session, lead_phone: str, source_id: int, message: Optional[str] = None) -> Optional[
        models.Contact]:
        """Распределить новое обращение"""
        # 1. Найти или создать лида
        lead = DistributionService.find_or_create_lead(db, lead_phone)

        # 2. Получить доступных операторов
        eligible = DistributionService.get_eligible_operators(db, source_id)

        # 3. Выбрать оператора
        selected_operator = DistributionService.select_operator_by_weight(eligible)

        # 4. Создать обращение
        contact = models.Contact(
            lead_id=lead.id,
            source_id=source_id,
            operator_id=selected_operator.id if selected_operator else None,
            message=message,
            is_active=True if selected_operator else False
        )

        # 5. Обновить нагрузку оператора
        if selected_operator:
            selected_operator.current_load += 1

        db.add(contact)
        db.commit()
        db.refresh(contact)

        return contact

    @staticmethod
    def complete_contact(db: Session, contact_id: int):
        """Завершить обращение и уменьшить нагрузку оператора"""
        contact = db.query(models.Contact).filter(models.Contact.id == contact_id).first()

        if contact and contact.operator_id and contact.is_active:
            operator = db.query(models.Operator).filter(models.Operator.id == contact.operator_id).first()
            if operator and operator.current_load > 0:
                operator.current_load -= 1

            contact.is_active = False
            db.commit()