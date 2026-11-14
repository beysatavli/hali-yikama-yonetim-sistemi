from contextlib import contextmanager

from fastapi import HTTPException
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session


@contextmanager
def vendor_resource_errors(session: Session):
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
        raise HTTPException(status_code=409, detail="Personel, görev veya plaka mevcut kayıtlarla çakışıyor.") from error
    except DBAPIError as error:
        session.rollback()
        if getattr(error.orig, "sqlstate", None) in {"P0001", "40001", "40P01"}:
            raise HTTPException(status_code=409, detail="Kaynak/görev kuralı nedeniyle işlem tamamlanamadı; güncel bilgileri alıp tekrar deneyin.") from error
        raise
