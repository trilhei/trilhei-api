from typing import Literal

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class ApiModel(BaseModel):
    """Base de toda entrada e saída: camelCase no JSON, e campo desconhecido é recusado."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="forbid")


class Health(ApiModel):
    status: Literal["ok"] = "ok"


class FieldProblem(ApiModel):
    field: str
    code: str


class Problem(ApiModel):
    """Erro no formato do RFC 9457. O app decide pelo `code`, e o `request_id` acha o registro."""

    type: str = "about:blank"
    title: str
    status: int
    code: str
    request_id: str
    errors: list[FieldProblem] | None = None
