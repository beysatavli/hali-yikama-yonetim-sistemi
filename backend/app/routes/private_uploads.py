from contextlib import asynccontextmanager

from fastapi import HTTPException, Request


PRIVATE_HEADERS = {"Cache-Control": "private, no-store"}


@asynccontextmanager
async def bounded_multipart(request: Request, *, limit: int, max_fields: int, label: str):
    header = request.headers.get("content-length")
    if header is not None:
        try:
            length = int(header)
        except ValueError as error:
            raise HTTPException(400, "Geçersiz istek uzunluğu.") from error
        if length < 0:
            raise HTTPException(400, "Geçersiz istek uzunluğu.")
        if length > limit:
            raise HTTPException(413, f"{label} isteği boyut sınırını aşıyor.")
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "multipart/form-data":
        raise HTTPException(415, f"{label} yüklemesi multipart/form-data olmalıdır.")

    received = 0

    async def receive():
        nonlocal received
        message = await request.receive()
        received += len(message.get("body", b""))
        if received > limit:
            raise HTTPException(413, f"{label} isteği boyut sınırını aşıyor.")
        return message

    bounded = Request(request.scope, receive=receive)
    async with bounded.form(max_files=1, max_fields=max_fields, max_part_size=16 * 1024):
        yield bounded
