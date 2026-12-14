from app.db import engine
from app.models import Base


def create_schema() -> None:
    Base.metadata.create_all(engine)


if __name__ == "__main__":
    create_schema()
    print("Схема БД создана")
