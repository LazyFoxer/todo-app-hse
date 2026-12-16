from statistics import mean

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.db.database import SessionLocal
from app.models import Category, Task, TaskCategory
from app.schemas import TaskRead


def owned(db, model, user, item_id):
    item = db.scalar(
        select(model).where(model.id == item_id, model.user_id == user)
    )
    if item is None:
        raise HTTPException(404, "Object not found")
    return item


def category_list(user):
    with SessionLocal() as db:
        return list(
            db.scalars(
                select(Category)
                .where(Category.user_id == user)
                .order_by(Category.id)
            )
        )


def category_write(user, data, item_id=None):
    with SessionLocal() as db:
        item = (
            Category(user_id=user, name=data.name)
            if item_id is None
            else owned(db, Category, user, item_id)
        )
        item.name = data.name
        db.add(item)
        try:
            db.commit()
        except IntegrityError:
            raise HTTPException(409, "Category already exists")
        return item


def remove(model, user, item_id):
    with SessionLocal() as db:
        db.delete(owned(db, model, user, item_id))
        db.commit()


def get(model, user, item_id):
    with SessionLocal() as db:
        return owned(db, model, user, item_id)


def task_write(user, data, item_id=None):
    with SessionLocal() as db:
        values = data.model_dump(
            exclude_unset=item_id is not None, mode="json"
        )
        if values.get("category_id") is not None:
            owned(db, Category, user, values["category_id"])
        change_category = "category_id" in values
        category_id = values.pop("category_id", None)
        if item_id is None:
            item = Task(user_id=user, **values)
            db.add(item)
        else:
            item = owned(db, Task, user, item_id)
            for key, value in values.items():
                setattr(item, key, value)
        if change_category:
            db.flush()
            link = db.get(TaskCategory, item.id)
            if category_id is not None:
                db.merge(
                    TaskCategory(task_id=item.id, category_id=category_id)
                )
            elif link:
                db.delete(link)
        db.commit()
        db.refresh(item)
        return item


def task_list(user, completed, category_id, page, page_size, sort, direction):
    with SessionLocal() as db:
        query = select(Task).where(Task.user_id == user)
        if completed is not None:
            query = query.where(Task.completed == completed)
        if category_id is not None:
            query = query.where(Task.category_id == category_id)
        total = db.scalar(select(func.count()).select_from(query.subquery()))
        column = {
            "priority": Task.priority,
            # Strip UTC suffix so whole seconds precede fractions.
            "due_at": func.rtrim(Task.due_at, "Z"),
            "id": Task.id,
        }[sort]
        ordering = column.desc() if direction == "desc" else column.asc()
        items = db.scalars(
            query.order_by(ordering.nulls_last(), Task.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return {
            "items": [TaskRead.model_validate(item) for item in items],
            "total": total,
            "page": page,
            "page_size": page_size,
        }


def status(user, item_id, data):
    with SessionLocal() as db:
        item = owned(db, Task, user, item_id)
        item.duration_minutes = data.duration_minutes
        db.commit()
        db.refresh(item)
        return item


def predict(user, category_id):
    # Personal historical mean; prefer the selected category when available.
    with SessionLocal() as db:
        query = select(Task.duration_minutes).where(
            Task.user_id == user,
            Task.duration_minutes.is_not(None),
        )
        values = []
        if category_id is not None:
            owned(db, Category, user, category_id)
            values = list(
                db.scalars(query.where(Task.category_id == category_id))
            )
        source = "category" if values else "user_history"
        if not values:
            values = list(db.scalars(query))
        return {
            "predicted_minutes": round(mean(values), 1) if values else None,
            "sample_size": len(values),
            "source": source if values else "insufficient_data",
        }
