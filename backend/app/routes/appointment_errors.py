from contextlib import contextmanager

from fastapi import HTTPException
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session


@contextmanager
def appointment_errors(session: Session):
    try:
        yield
    except LookupError as error:
        session.rollback()
        raise HTTPException(status_code=404, detail=str(error)) from error
    except PermissionError as error:
        session.rollback()
        raise HTTPException(status_code=403, detail=str(error)) from error
    except ValueError as error:
        session.rollback()
        raise HTTPException(status_code=409, detail=str(error)) from error
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(status_code=409, detail="Randevu veya saat aralığı mevcut kayıtlarla çakışıyor.") from error
    except DBAPIError as error:
        session.rollback()
        if getattr(error.orig, "sqlstate", None) in {"P0001", "40001", "40P01"}:
            raise HTTPException(status_code=409, detail="Randevu/kapasite kuralı nedeniyle işlem tamamlanamadı; güncel bilgileri alıp tekrar deneyin.") from error
        raise
