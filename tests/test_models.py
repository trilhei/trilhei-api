from sqlalchemy import CheckConstraint, ForeignKey, Index, MetaData, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from src.models import Base


def test_constraints_have_predictable_names() -> None:
    # Outra base com a mesma regra, para a tabela de exemplo não entrar nas migrações
    class Example(DeclarativeBase):
        metadata = MetaData(naming_convention=Base.metadata.naming_convention)

    class Task(Example):
        __tablename__ = "task"
        __table_args__ = (
            CheckConstraint("title <> ''", name="title_filled"),
            Index(None, "account", "title"),
        )
        id: Mapped[int] = mapped_column(primary_key=True)
        title: Mapped[str] = mapped_column(String(80), unique=True)
        account: Mapped[int] = mapped_column(ForeignKey("task.id"))

    table = Example.metadata.tables["task"]
    names = {str(item.name) for item in table.constraints}
    names |= {str(item.name) for item in table.indexes}

    assert names == {
        "task_pkey",
        "task_title_key",
        "task_account_fkey",
        "task_account_title_idx",
        "task_title_filled_check",
    }
