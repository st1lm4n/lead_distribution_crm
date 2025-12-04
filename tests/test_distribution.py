import sys
import os
import pytest

# Добавляем корневую директорию в путь Python
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app import models, services, schemas

SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

@pytest.fixture(scope="function")
def db():
    """Фикстура для создания тестовой базы данных"""
    engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def setup_test_data(db):
    """Фикстура для настройки тестовых данных"""
    # Создаем операторов
    operator1 = models.Operator(
        name="Оператор 1",
        email="op1@test.com",
        max_load=5,
        current_load=0,
        is_active=True
    )
    operator2 = models.Operator(
        name="Оператор 2",
        email="op2@test.com",
        max_load=5,
        current_load=0,
        is_active=True
    )
    operator3 = models.Operator(
        name="Оператор 3",
        email="op3@test.com",
        max_load=3,
        current_load=3,  # Полная загрузка
        is_active=True
    )

    db.add_all([operator1, operator2, operator3])
    db.commit()

    # Создаем источник
    source = models.Source(name="Telegram Bot", description="Бот в Telegram")
    db.add(source)
    db.commit()

    # Назначаем веса
    weight1 = models.OperatorSourceWeight(
        operator_id=operator1.id,
        source_id=source.id,
        weight=30
    )
    weight2 = models.OperatorSourceWeight(
        operator_id=operator2.id,
        source_id=source.id,
        weight=70
    )
    weight3 = models.OperatorSourceWeight(
        operator_id=operator3.id,
        source_id=source.id,
        weight=50
    )

    db.add_all([weight1, weight2, weight3])
    db.commit()

    return {
        "operators": [operator1, operator2, operator3],
        "source": source,
        "weights": [weight1, weight2, weight3]
    }


def test_lead_creation(db):
    """Тест создания лида"""
    # Создаем лида
    lead = services.DistributionService.find_or_create_lead(
        db,
        phone="+79161234567",
        email="test@example.com",
        name="Test User"
    )

    assert lead.phone == "+79161234567"
    assert lead.email == "test@example.com"
    assert lead.name == "Test User"

    # Пробуем создать лида с тем же номером
    same_lead = services.DistributionService.find_or_create_lead(
        db,
        phone="+79161234567",
        email="another@example.com"
    )

    assert same_lead.id == lead.id  # Должен вернуть существующего лида
    assert same_lead.email == "test@example.com"  # Email не должен измениться


def test_operator_distribution(db, setup_test_data):
    """Тест распределения операторов"""
    source = setup_test_data["source"]

    # Тестируем выбор оператора
    eligible = services.DistributionService.get_eligible_operators(db, source.id)

    # Оператор 3 должен быть исключен, так как у него полная загрузка
    assert len(eligible) == 2

    # Проверяем веса
    operator_ids = [item["operator"].id for item in eligible]
    weights = [item["weight"] for item in eligible]

    assert 1 in operator_ids  # Оператор 1
    assert 2 in operator_ids  # Оператор 2
    assert 3 not in operator_ids  # Оператор 3 не должен быть доступен
    assert 30 in weights
    assert 70 in weights


def test_weighted_selection(db, setup_test_data):
    """Тест взвешенного выбора оператора"""
    source = setup_test_data["source"]

    # Получаем доступных операторов
    eligible = services.DistributionService.get_eligible_operators(db, source.id)

    # Проверяем распределение выборов (статистический тест)
    selections = {1: 0, 2: 0}  # Счетчики для операторов 1 и 2

    for _ in range(1000):
        operator = services.DistributionService.select_operator_by_weight(eligible)
        if operator:
            selections[operator.id] += 1

    # Проверяем, что распределение примерно соответствует весам 30:70
    ratio = selections[1] / selections[2] if selections[2] > 0 else 0
    expected_ratio = 30 / 70  # ≈ 0.428

    # Допускаем погрешность 10%
    assert abs(ratio - expected_ratio) < 0.1, f"Ratio {ratio} is not close to expected {expected_ratio}"


def test_contact_distribution(db, setup_test_data):
    """Тест полного процесса распределения обращения"""
    source = setup_test_data["source"]

    # Создаем обращение
    contact = services.DistributionService.distribute_contact(
        db,
        lead_phone="+79161234567",
        source_id=source.id,
        message="Новое обращение"
    )

    assert contact is not None
    assert contact.lead.phone == "+79161234567"
    assert contact.source_id == source.id
    assert contact.operator_id is not None
    assert contact.is_active == True

    # Проверяем, что нагрузка оператора увеличилась
    operator = db.query(models.Operator).filter(models.Operator.id == contact.operator_id).first()
    assert operator.current_load == 1


def test_no_available_operators(db):
    """Тест случая, когда нет доступных операторов"""
    # Создаем источник без операторов
    source = models.Source(name="Empty Source")
    db.add(source)
    db.commit()

    # Пытаемся распределить обращение
    contact = services.DistributionService.distribute_contact(
        db,
        lead_phone="+79161234567",
        source_id=source.id,
        message="Нет операторов"
    )

    # Изменяем ожидание: обращение должно быть создано, но без оператора
    assert contact is not None
    assert contact.operator_id is None
    assert contact.is_active == False


def test_inactive_operator(db, setup_test_data):
    """Тест с неактивным оператором"""
    source = setup_test_data["source"]
    operators = setup_test_data["operators"]

    # Делаем оператора 1 неактивным
    operators[0].is_active = False
    db.commit()

    # Теперь доступен только оператор 2 (оператор 3 перегружен)
    eligible = services.DistributionService.get_eligible_operators(db, source.id)

    assert len(eligible) == 1
    assert eligible[0]["operator"].id == 2  # Только оператор 2


def test_contact_completion(db, setup_test_data):
    """Тест завершения обращения"""
    source = setup_test_data["source"]

    # Создаем обращение
    contact = services.DistributionService.distribute_contact(
        db,
        lead_phone="+79161234568",
        source_id=source.id,
        message="Обращение для завершения"
    )

    assert contact is not None
    operator_id = contact.operator_id

    # Завершаем обращение
    services.DistributionService.complete_contact(db, contact.id)

    # Проверяем, что обращение стало неактивным
    updated_contact = db.query(models.Contact).filter(models.Contact.id == contact.id).first()
    assert updated_contact.is_active == False

    # Проверяем, что нагрузка оператора уменьшилась
    operator = db.query(models.Operator).filter(models.Operator.id == operator_id).first()
    assert operator.current_load == 0  # Была 1, после завершения должна стать 0


def test_operator_load_limit(db, setup_test_data):
    """Тест ограничения нагрузки оператора"""
    source = setup_test_data["source"]
    operator1 = setup_test_data["operators"][0]  # Оператор 1 с max_load=5

    # Создаем максимальное количество обращений для оператора 1
    # Мы создаем несколько обращений, но понимаем, что распределение случайное
    # Вместо проверки каждого обращения, проверим, что после загрузки
    # оператор не может получить больше обращений

    # Увеличим текущую нагрузку оператора 1 до максимума
    operator1.current_load = operator1.max_load
    db.commit()

    # Теперь следующее обращение должно быть назначено оператору 2
    contact = services.DistributionService.distribute_contact(
        db,
        lead_phone="+79161111111",
        source_id=source.id,
        message="Должно пойти к оператору 2"
    )

    # Проверяем, что обращение назначено оператору 2 (а не оператору 1)
    assert contact.operator_id == setup_test_data["operators"][1].id


def test_schema_validation():
    """Тест валидации схем Pydantic"""
    # Тест схемы оператора
    operator_data = {
        "name": "Test Operator",
        "email": "test@example.com",
        "is_active": True,
        "max_load": 10
    }

    operator = schemas.OperatorCreate(**operator_data)
    assert operator.name == "Test Operator"
    assert operator.email == "test@example.com"

    # Тест с невалидным email
    with pytest.raises(ValueError):
        schemas.OperatorCreate(
            name="Test",
            email="invalid-email",
            max_load=10
        )

    # Тест схемы контакта
    contact_data = {
        "lead_phone": "+79161234567",
        "source_id": 1,
        "message": "Test message"
    }

    contact = schemas.ContactCreate(**contact_data)
    assert contact.lead_phone == "+79161234567"
    assert contact.source_id == 1