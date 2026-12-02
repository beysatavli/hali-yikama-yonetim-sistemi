import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.request_logging import RequestLoggingMiddleware
from app.routes.admin_audit_logs import router as admin_audit_logs_router
from app.routes.admin_catalog import router as admin_catalog_router
from app.routes.admin_finance import router as admin_finance_router
from app.routes.admin_orders import router as admin_orders_router
from app.routes.admin_overview import router as admin_overview_router
from app.routes.admin_payments import router as admin_payments_router
from app.routes.admin_refunds import router as admin_refunds_router
from app.routes.admin_reports import router as admin_reports_router
from app.routes.admin_users import router as admin_users_router
from app.routes.system_parameters import router as system_parameters_router
from app.routes.system_parameters import public_router as platform_settings_router
from app.routes.addresses import router as addresses_router
from app.routes.users import router as users_router
from app.routes.auth import router as auth_router
from app.routes.vendor import router as vendor_router
from app.routes.vendor_finance import router as vendor_finance_router
from app.routes.vendor_documents import router as vendor_documents_router
from app.routes.vendor_services import router as vendor_services_router
from app.routes.carpet import router as carpet_router
from app.routes.carpet_types import router as carpet_types_router
from app.routes.stain import router as stain_router
from app.routes.subscriptions import router as subscriptions_router
from app.routes.extra_services import router as extra_services_router
from app.routes.orders import router as orders_router
from app.routes.order_policy import router as order_policy_router
from app.routes.customer_feedback import router as customer_feedback_router
from app.routes.campaigns import router as campaigns_router
from app.routes.quotes import router as quotes_router
from app.routes.inspections import router as inspections_router
from app.routes.quality_control import router as quality_control_router
from app.routes.transport_tasks import router as transport_tasks_router
from app.routes.delivery_confirmations import router as delivery_confirmations_router
from app.routes.appointments import router as appointments_router
from app.routes.vendor_time_slots import router as vendor_time_slots_router
from app.routes.vendor_staff import router as vendor_staff_router
from app.routes.vehicles import router as vehicles_router
from app.routes.evidence import router as evidence_router
from app.routes.tracking import router as tracking_router
from app.routes.locations import router as locations_router
from app.routes.notification_delivery import router as notification_delivery_router
from app.routes.notification_templates import router as notification_templates_router
from app.routes.status_history import router as status_history_router
from app.routes.vendor_service_areas import router as vendor_service_areas_router
from app.routes.vendor_pricing import router as vendor_pricing_router
from app.routes.order_estimates import router as order_estimates_router

app = FastAPI(
    title="Akıllı Halı Yıkama API",
    description="Halı Yıkama Hizmet Platformu Backend API",
    version="1.0.0"
)

# CORS: React panelleri (ve Flutter web) tarayıcıdan API'yi çağırabilsin.
# - localhost / 127.0.0.1 üzerindeki herhangi bir port geliştirme için her zaman izinlidir.
# - Canlı ortamda ek adresler .env içindeki CORS_ORIGINS ile verilir (virgülle ayrılmış),
#   örn: CORS_ORIGINS=https://panel.ornek.com,https://admin.ornek.com
# Kimlik doğrulama çerez değil Bearer token ile yapıldığı için allow_credentials kapalıdır.
cors_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "").split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RequestLoggingMiddleware)

app.include_router(users_router)
app.include_router(admin_audit_logs_router)
app.include_router(admin_catalog_router)
app.include_router(notification_templates_router)
app.include_router(notification_delivery_router)
app.include_router(status_history_router)
app.include_router(admin_orders_router)
app.include_router(admin_finance_router)
app.include_router(admin_overview_router)
app.include_router(admin_payments_router)
app.include_router(admin_refunds_router)
app.include_router(admin_reports_router)
app.include_router(admin_users_router)
app.include_router(system_parameters_router)
app.include_router(platform_settings_router)
app.include_router(addresses_router)
app.include_router(auth_router)
app.include_router(vendor_router)
app.include_router(vendor_finance_router)
app.include_router(subscriptions_router)
app.include_router(vendor_documents_router)
app.include_router(vendor_services_router)
app.include_router(carpet_router)
app.include_router(carpet_types_router)
app.include_router(stain_router)
app.include_router(extra_services_router)
app.include_router(orders_router)
app.include_router(order_policy_router)
app.include_router(customer_feedback_router)
app.include_router(campaigns_router)
app.include_router(quotes_router)
app.include_router(inspections_router)
app.include_router(quality_control_router)
app.include_router(transport_tasks_router)
app.include_router(delivery_confirmations_router)
app.include_router(appointments_router)
app.include_router(vendor_time_slots_router)
app.include_router(vendor_staff_router)
app.include_router(vehicles_router)
app.include_router(evidence_router)
app.include_router(tracking_router)
app.include_router(locations_router)
app.include_router(vendor_service_areas_router)
app.include_router(vendor_pricing_router)
app.include_router(order_estimates_router)

@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "message": "Backend çalışıyor"
    }
