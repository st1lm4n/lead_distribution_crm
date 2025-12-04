from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
import uvicorn

from . import crud, schemas, services, models
from .database import SessionLocal, engine, get_db

# Создаем таблицы
models.Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Lead Distribution CRM",
    description="Мини-CRM для распределения лидов между операторами",
    version="1.0.0"
)


# Управление операторами
@app.post("/operators/", response_model=schemas.Operator)
def create_operator(operator: schemas.OperatorCreate, db: Session = Depends(get_db)):
    return crud.create_operator(db, operator)


@app.get("/operators/", response_model=List[schemas.Operator])
def read_operators(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.get_operators(db, skip=skip, limit=limit)


@app.patch("/operators/{operator_id}")
def update_operator(
        operator_id: int,
        max_load: int = None,
        is_active: bool = None,
        db: Session = Depends(get_db)
):
    return crud.update_operator_load(db, operator_id, max_load, is_active)


# Управление источниками
@app.post("/sources/", response_model=schemas.Source)
def create_source(source: schemas.SourceCreate, db: Session = Depends(get_db)):
    return crud.create_source(db, source)


@app.get("/sources/", response_model=List[schemas.Source])
def read_sources(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.get_sources(db, skip=skip, limit=limit)


# Настройка распределения
@app.post("/weights/", response_model=schemas.OperatorSourceWeight)
def set_weight(weight: schemas.OperatorSourceWeightCreate, db: Session = Depends(get_db)):
    return crud.set_operator_weight(db, weight)


@app.get("/weights/{source_id}", response_model=List[schemas.OperatorSourceWeight])
def get_weights(source_id: int, db: Session = Depends(get_db)):
    return crud.get_source_weights(db, source_id)


# Регистрация обращения
@app.post("/contacts/", response_model=schemas.Contact)
def create_contact(contact: schemas.ContactCreate, db: Session = Depends(get_db)):
    try:
        result = services.DistributionService.distribute_contact(
            db,
            contact.lead_phone,
            contact.source_id,
            contact.message
        )

        if not result:
            raise HTTPException(
                status_code=400,
                detail="Не удалось распределить обращение. Возможно, нет доступных операторов."
            )

        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/contacts/{contact_id}/complete")
def complete_contact(contact_id: int, db: Session = Depends(get_db)):
    services.DistributionService.complete_contact(db, contact_id)
    return {"message": "Обращение завершено"}


# Просмотр состояния
@app.get("/leads/", response_model=List[schemas.Lead])
def read_leads(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.get_leads(db, skip=skip, limit=limit)


@app.get("/leads/{lead_id}/contacts")
def read_lead_contacts(lead_id: int, db: Session = Depends(get_db)):
    contacts = crud.get_lead_contacts(db, lead_id)
    return contacts


@app.get("/contacts/", response_model=List[schemas.Contact])
def read_contacts(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.get_contacts(db, skip=skip, limit=limit)


@app.get("/stats/distribution/{source_id}")
def get_distribution_stats(source_id: int, db: Session = Depends(get_db)):
    return crud.get_distribution_stats(db, source_id)


@app.get("/stats/load")
def get_current_load(db: Session = Depends(get_db)):
    """Текущая нагрузка операторов"""
    operators = crud.get_operators(db)
    return [
        {
            "operator_id": op.id,
            "name": op.name,
            "max_load": op.max_load,
            "current_load": op.current_load,
            "available": op.max_load - op.current_load
        }
        for op in operators
    ]


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)