from fastapi import FastAPI

from app.routes.users import router as users_router
from app.routes.auth import router as auth_router
from app.routes.vendor import router as vendor_router
from app.routes.vendor_services import router as vendor_services_router
from app.routes.carpet import router as carpet_router
from app.routes.stain import router as stain_router
from app.routes.extra_services import router as extra_services_router
from app.routes.orders import router as orders_router

app = FastAPI(
    title="Akıllı Halı Yıkama API",
    description="Halı Yıkama Hizmet Platformu Backend API",
    version="1.0.0"
)

app.include_router(users_router)
app.include_router(auth_router)
app.include_router(vendor_router)
app.include_router(vendor_services_router)
app.include_router(carpet_router)
app.include_router(stain_router)
app.include_router(extra_services_router)
app.include_router(orders_router)

@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "message": "Backend çalışıyor"
    }