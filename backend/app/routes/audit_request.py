from typing import Annotated
from uuid import UUID, uuid4

from fastapi import Depends, Response


def audit_request_id(response: Response) -> UUID:
    request_id = uuid4()
    response.headers["X-Request-ID"] = str(request_id)
    return request_id


AuditRequestId = Annotated[UUID, Depends(audit_request_id)]
