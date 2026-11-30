from contextlib import contextmanager

from fastapi import HTTPException
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session


@contextmanager
def financial_errors(session: Session):
    try:
        yield
    except LookupError as error:
        session.rollback()
        raise HTTPException(404, detail=str(error)) from error
    except ValueError as error:
        session.rollback()
        raise HTTPException(409, detail=str(error)) from error
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(409, detail="İşlem anahtarı mevcut bir finans kaydıyla çakışıyor.") from error
    except DBAPIError as error:
        session.rollback()
        if getattr(error.orig, "sqlstate", None) in {"P0001", "40001", "40P01"}:
            raise HTTPException(409, detail="İşlem ödeme veya iade kurallarıyla çakışıyor.") from error
        raise
