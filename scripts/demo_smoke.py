#!/usr/bin/env python3
"""Yerel demoda kurgusal sipariş, teslimat ve fotoğraf analizi akışlarını doğrular."""
import argparse
import asyncio
from datetime import datetime, timedelta, timezone
import json
import os
import sys
import urllib.error
import urllib.request
from urllib.parse import urlencode
from uuid import uuid4

import demo

BASE = demo.API_URL
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def request(path, token=None, method="GET", body=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(BASE + path, method=method, headers=headers,
                                 data=json.dumps(body).encode() if body is not None else None)
    try:
        with OPENER.open(req, timeout=15) as response:
            return None if response.status == 204 else json.load(response)
    except urllib.error.HTTPError as error:
        detail = json.loads(error.read()).get("detail", str(error.code))
        raise RuntimeError(f"{method} {path}: {detail}") from error


def login(phone):
    return request("/api/auth/login", method="POST", body={"phone_number": phone, "password": "Demo12345!"})


def create_demo_order(vendor_id, carpet_id, customer_token):
    address = {"recipient_name": "Demo Müşteri", "recipient_phone": "5552000001", "city_name": "İstanbul",
               "district_name": "Kadıköy", "neighborhood": "Moda", "address_line": "Demo Sokak No: 1, Daire: 1"}
    cities = request("/api/locations/cities")
    city = next(city for city in cities if city["plate_code"] == "34")
    districts = request(f'/api/locations/cities/{city["id"]}/districts')
    district = next(district for district in districts if district["name"] == address["district_name"])
    body = {"vendor_id": vendor_id, "pickup_district_id": district["id"], "delivery_district_id": district["id"],
            "pickup_address": address, "delivery_address": address, "items": [{"carpet_id": carpet_id}],
            "customer_note": "Demo 0.1 otomatik akış kontrolü — kurgusal kayıt."}
    preview = request("/api/orders/preview", customer_token, "POST", body)
    checkout = request("/api/orders/with-estimate", customer_token, "POST", {**body, "preview_token": preview["preview_token"]})
    order = checkout["order"]
    estimate = checkout["estimate"]
    if estimate["quote_type"] != "estimate" or estimate["status"] != "sent":
        raise RuntimeError("Onaylanan ön fiyat siparişle kaydedilmedi.")
    return order


def main(scenario="pickup"):
    if not demo.own_process(demo.process_ids().get("api", 0)):
        raise RuntimeError("Önce bu kopyanın yerel demo API'sini başlatın.")
    request("/api/health")
    customer, owner = [login(phone) for phone in ("5552000001", "5552000002")]
    ct, ot = [account["access_token"] for account in (customer, owner)]
    vendor = request("/api/vendors/me", ot)
    vendor_id = vendor["id"]
    carpets = request(f'/api/carpets/customer/{customer["user"]["id"]}', ct)
    if not carpets:
        raise RuntimeError("Demo müşterisinin kayıtlı halısı gerekiyor.")
    if scenario in {"photo-analysis", "gemini-photo-analysis"}:
        prepare_demo_backend()
        live_gemini = scenario == "gemini-photo-analysis"
        if live_gemini:
            from app.services.carpet_analysis_provider import GeminiPhotoAnalyzer, configured_analyzer

            if not isinstance(configured_analyzer(), GeminiPhotoAnalyzer):
                raise RuntimeError("Canlı prova için CARPET_ANALYSIS_PROVIDER=gemini ayarlayın.")
        order = create_demo_order(vendor_id, carpets[0]["id"], ct)
        asyncio.run(demo_photo_analysis(order, ct, ot, live_gemini=live_gemini))
        return

    dt = login("5552000003")["access_token"]
    slots = request(f"/api/vendor-time-slots/vendor/{vendor_id}?slot_type=pickup", ct)
    options = request(f"/api/transport-tasks/vendor/{vendor_id}/assignment-options", ot)
    memberships = request('/api/vendor-staff/me', dt)
    driver_ids = {member['id'] for member in memberships if member['vendor_id'] == vendor_id}
    driver = next((staff for staff in options["staff"] if staff["staff_id"] in driver_ids), None)
    if not slots or not driver or not options["vehicles"]:
        raise RuntimeError("Uygun saat, aktif demo kuryesi ve araç gerekiyor.")
    order = create_demo_order(vendor_id, carpets[0]["id"], ct)
    order_id = order["id"]
    print(f"Sipariş #{order_id} oluşturuldu. Sonraki adım hata verirse aynı kayıt panelden sürdürülebilir.", flush=True)
    appointment = request("/api/appointments/", ct, "POST", {
        "order_id": order_id, "appointment_type": "pickup", "time_slot_id": slots[0]["id"],
    })
    request(f'/api/appointments/{appointment["id"]}/status', ot, "PATCH", {"status": "confirmed"})
    request(f"/api/orders/{order_id}/status?new_status=pickup_scheduled", ot, "PATCH")
    task = request("/api/transport-tasks/", ot, "POST", {
        "appointment_id": appointment["id"], "staff_id": driver["staff_id"], "vehicle_id": options["vehicles"][0]["vehicle_id"],
    })
    task_id = task["id"]
    context = request(f"/api/transport-tasks/{task_id}/context", dt)
    assert context["order_id"] == order_id
    request(f"/api/transport-tasks/{task_id}/status", dt, "PATCH", {"status": "in_progress"})
    result = request(f"/api/transport-tasks/{task_id}/complete-pickup", dt, "POST")
    final = request(f"/api/orders/{order_id}", ct)
    final_appointment = request(f'/api/appointments/{appointment["id"]}', ct)
    history = request(f"/api/transport-tasks/{task_id}/history", dt)
    if result["status"] != "completed" or final["status"] != "picked_up" or final_appointment["status"] != "completed":
        raise RuntimeError("Görev, randevu ve müşteri sipariş durumu eşleşmedi.")
    if [row["new_status"] for row in history] != ["assigned", "in_progress", "completed"]:
        raise RuntimeError("Görev durum geçmişi beklenen üç geçişi içermiyor.")
    print(f"BAŞARILI: Sipariş #{order_id} → picked_up; görev #{task_id} ve randevu → completed; geçmiş 3 kayıt. Kayıt demoda korundu.")
    if scenario == "pickup":
        return
    quote_path = send_final_quote(order, ot)
    if scenario == "return":
        request(quote_path + "/decision", ct, "POST", {"decision": "rejected"})
        assert request(f"/api/orders/{order_id}", ct)["status"] == "price_rejected"
    else:
        produce_order(order, quote_path, customer, ot)
    complete_handoff(order, vendor_id, driver["staff_id"], options["vehicles"][0]["vehicle_id"], ct, ot, dt, scenario)


def prepare_demo_backend():
    os.environ.update(demo.environment())
    sys.path.insert(0, str(demo.ROOT / "backend"))
    from app.scripts.seed_demo import require_demo_database

    require_demo_database()


async def demo_photo_analysis(order, customer_token, owner_token, *, live_gemini=False):
    from contextlib import nullcontext
    from io import BytesIO
    from types import SimpleNamespace
    from unittest.mock import patch

    import httpx
    from PIL import Image, ImageDraw

    from app.main import app
    from app.schemas.carpet_analysis import FindingResult
    from app.services.carpet_analysis_provider import AnalysisFailed, analysis_photo

    image = Image.new("RGB", (320, 200), "#dabe94")
    pattern = ImageDraw.Draw(image)
    pattern.rectangle((10, 8, 309, 191), outline="#5f4336", width=8)
    for x in range(28, 302, 22):
        pattern.line((x, 21, x, 178), fill="#9a755e", width=2)
    pattern.ellipse((186, 74, 240, 120), fill="#694b40")
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    sample = buffer.getvalue()
    expected_photo = analysis_photo(sample)
    finding = FindingResult.model_validate({
        "image_usable": True,
        "findings": [{
            "kind": "stain", "label": "Simüle leke bulgusu", "confidence": 0.85,
            "region": {"left": 186 / 320, "top": 74 / 200, "right": 241 / 320, "bottom": 121 / 200},
        }],
    })

    def analyze_fixture(content):
        if content != expected_photo:
            raise AnalysisFailed("Simülasyon yalnızca üretilen kurgusal örneği kabul eder.")
        return finding

    def checked(response, expected):
        if response.status_code != expected:
            raise RuntimeError(f"{response.request.method} {response.request.url.path}: {response.status_code} {response.text}")
        return None if expected == 204 else response.json()

    order_path = f'/api/orders/{order["id"]}'
    policies = request(order_path + "/policies", customer_token)
    photo_consent = {"version": policies["photo_storage"]["version"], "decision": "granted"}
    ai_consent = {"version": policies["ai_analysis"]["version"], "decision": "granted"}
    request(order_path + "/photo-consent", customer_token, "PUT", photo_consent)

    customer = {"Authorization": "Bearer " + customer_token}
    owner = {"Authorization": "Bearer " + owner_token}
    item_id = order["items"][0]["id"]
    analyzer = SimpleNamespace(name="demo-simulated-photo-analysis", version="fixture-v1", analyze=analyze_fixture)
    transport = None if live_gemini else httpx.ASGITransport(app=app)
    simulation = nullcontext() if live_gemini else patch(
        "app.services.carpet_analysis_service.configured_analyzer", return_value=analyzer,
    )
    async with httpx.AsyncClient(transport=transport, base_url=demo.API_URL, timeout=45, trust_env=False) as client:
        upload = await client.post(
            f"/api/evidence/order-item/{item_id}/photos", headers=customer,
            data={"phase": "customer", "caption": "Sunum için kurgusal halı görseli"},
            files={"file": ("demo-hali.png", sample, "image/png")},
        )
        photo = checked(upload, 201)
        analysis_path = f'/api/evidence/photos/{photo["id"]}/analyses'
        with simulation as provider:
            checked(await client.post(analysis_path, headers=owner), 403)
            if provider is not None:
                provider.assert_not_called()
            checked(await client.put(order_path + "/ai-consent", headers=customer, json=ai_consent), 204)
            try:
                saved = checked(await client.post(analysis_path, headers=owner), 201)
                if saved["status"] != "succeeded":
                    raise RuntimeError(saved["error_message"] or "Fotoğraf analizi başarısız oldu.")
                if live_gemini and not saved["model_version"].startswith("gemini-v1/"):
                    raise RuntimeError("Çalışan API Gemini sağlayıcısıyla başlatılmamış.")
                repeated = checked(await client.post(analysis_path, headers=owner), 200)
                assert repeated["id"] == saved["id"]
            finally:
                checked(await client.put(order_path + "/ai-consent", headers=customer,
                                   json=ai_consent | {"decision": "withdrawn"}), 204)
            checked(await client.post(analysis_path, headers=owner), 403)

    history = request(analysis_path, owner_token)
    assert [entry["id"] for entry in history["items"]] == [saved["id"]]
    print(json.dumps({
        "mode": "gemini" if live_gemini else "simulation", "order_id": order["id"], "photo_id": photo["id"],
        "history_path": analysis_path, "analysis": saved,
        "permission_check": {"before_consent": 403, "granted": 201, "after_withdrawal": 403},
    }, ensure_ascii=False, indent=2))


def demo_payment(order_id, customer_id):
    # The payment provider is simulated by calling the internal verified-result service.
    prepare_demo_backend()

    from app.database import SessionLocal
    from app.schemas.payment import ProviderPaymentBinding, VerifiedPaymentResult
    from app.services.payment_service import PaymentService

    with SessionLocal() as session:
        payment = PaymentService.begin(session, customer_id, order_id, "demo_rehearsal")
        receipt_id = f"demo_receipt_{payment.id}"
        binding = ProviderPaymentBinding(provider=payment.provider, attempt_key=payment.idempotency_key,
                                         provider_payment_id=receipt_id)
        result = VerifiedPaymentResult(
            provider=payment.provider, attempt_key=payment.idempotency_key, provider_payment_id=receipt_id,
            provider_event_id=f"demo_{uuid4().hex}", status="succeeded",
            amount=payment.amount, currency=payment.currency, paid_at=datetime.now(timezone.utc),
        )
    with SessionLocal() as session:
        PaymentService.bind_provider_payment(session, binding)
    with SessionLocal() as session:
        PaymentService.apply_verified_result(session, result)


def send_final_quote(order, owner_token):
    order_id = order["id"]
    order_path = f"/api/orders/{order_id}"
    for stage in ("at_facility", "under_inspection"):
        request(f"{order_path}/status?new_status={stage}", owner_token, "PATCH")

    inspections = []
    for item in order["items"]:
        inspections.append(request(f"/api/inspections/order-item/{item['id']}", owner_token, "POST", {
            "carpet_type_id": item["declared_carpet_type_id"], "length_m": item["declared_length_m"],
            "width_m": item["declared_width_m"], "has_stains": False, "condition_description": "Demo fiziksel kontrolü",
        }))
    quote = request("/api/quotes/", owner_token, "POST", {"order_id": order_id, "quote_type": "final"})
    quote_path = f"/api/quotes/{quote['id']}"
    for inspection in inspections:
        request(quote_path + "/items", owner_token, "POST", {
            "line_type": "washing", "description": "Demo halı yıkama", "pricing_unit": "per_sqm",
            "quantity": inspection["sqm"], "unit_price": "140.00", "order_item_id": inspection["order_item_id"],
            "inspection_id": inspection["id"],
        })
    request(quote_path + "/send", owner_token, "PATCH", {})
    return quote_path


def produce_order(order, quote_path, customer, owner_token):
    customer_token = customer["access_token"]
    order_id = order["id"]
    order_path = f"/api/orders/{order_id}"
    terms = request(order_path + "/policies", customer_token)["terms"]["version"]
    request(quote_path + "/decision", customer_token, "POST", {"decision": "accepted", "terms_version": terms})
    assert request(order_path, customer_token)["status"] == "awaiting_payment"
    demo_payment(order_id, customer["user"]["id"])
    assert request(order_path + "/payment", customer_token)["status"] == "succeeded"

    for stage in ("washing", "washed", "drying", "quality_control"):
        request(f"{order_path}/status?new_status={stage}", owner_token, "PATCH")
    for item in order["items"]:
        request(f"/api/order-items/{item['id']}/quality-checks", owner_token, "POST", {
            "overall_result": "passed", "odor_result": "acceptable", "moisture_result": "dry",
            "physical_condition_result": "unchanged",
        })
    for stage in ("packaged", "ready_for_delivery"):
        request(f"{order_path}/status?new_status={stage}", owner_token, "PATCH")


def complete_handoff(order, vendor_id, staff_id, vehicle_id, customer_token, owner_token, courier_token, kind):
    order_id = order["id"]
    order_path = f"/api/orders/{order_id}"
    start = datetime.now(timezone.utc) + timedelta(days=10)
    slot = request(f"/api/vendor-time-slots/vendor/{vendor_id}", owner_token, "POST", {
        "slot_type": kind, "starts_at": start.isoformat(),
        "ends_at": (start + timedelta(hours=2)).isoformat(), "max_appointments": 1,
    })
    appointment = request("/api/appointments/", customer_token, "POST", {
        "order_id": order_id, "appointment_type": kind, "time_slot_id": slot["id"],
    })
    appointment_path = f"/api/appointments/{appointment['id']}"
    request(appointment_path + "/status", owner_token, "PATCH", {"status": "confirmed"})
    task = request("/api/transport-tasks/", owner_token, "POST", {
        "appointment_id": appointment["id"], "staff_id": staff_id, "vehicle_id": vehicle_id,
    })
    task_path = f"/api/transport-tasks/{task['id']}"
    request(task_path + "/status", courier_token, "PATCH", {"status": "in_progress"})
    for item in order["items"]:
        code = request(f"/api/order-items/{item['id']}/delivery-qr", customer_token, "POST")
        confirmation = request(task_path + "/delivery-confirmations", courier_token, "POST", {"qr_payload": code["qr_payload"]})
        assert confirmation["delivery_type"] == kind
    request(task_path + "/status", courier_token, "PATCH", {"status": "completed"})
    assert request(appointment_path, customer_token)["status"] == "completed"
    expected_status = "returned" if kind == "return" else "delivered"
    assert request(order_path + "/receipt", customer_token, "PUT")["status"] == expected_status

    admin_token = login("5552000099")["access_token"]
    detail = request(f"/api/admin/orders/{order_id}", admin_token)
    assert detail["status"] == expected_status
    if kind == "return":
        payments = request("/api/admin/payments?" + urlencode({"q": detail["order_number"]}), admin_token)
        assert payments["summary"]["attempt_count"] == 0
        history = request(order_path + "/history", customer_token)
        statuses = {entry["new_status"] for entry in history["items"]}
        assert {"price_rejected", "return_scheduled", "returning", "returned"} <= statuses
        assert statuses.isdisjoint({"paid", "washing", "quality_control"})
        print(f"BAŞARILI: Sipariş #{order_id} → returned. Teklif reddi sonrası QR ve müşteri onayı doğrulandı.")
    else:
        request(order_path + "/review", customer_token, "POST", {"rating": 5, "review_text": "Demo teslimat tamamlandı."})
        print(f"BAŞARILI: Sipariş #{order_id} → delivered. Kalite kontrol, QR ve müşteri onayı doğrulandı.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    scenarios = parser.add_mutually_exclusive_group()
    scenarios.add_argument("--through-delivery", dest="scenario", action="store_const", const="delivery",
                           help="Test ödemesi ve QR teslimiyle akışı tamamla")
    scenarios.add_argument("--through-return", dest="scenario", action="store_const", const="return",
                           help="Kesin teklifi reddedip QR ile halıyı geri teslim et")
    scenarios.add_argument("--photo-analysis", dest="scenario", action="store_const", const="photo-analysis",
                           help="Kurgusal halı görseliyle izin ve simüle analiz akışını göster")
    scenarios.add_argument("--gemini-photo-analysis", dest="scenario", action="store_const", const="gemini-photo-analysis",
                           help="Kurgusal halı görseliyle çalışan API üzerinden gerçek Gemini analizi yap")
    parser.set_defaults(scenario="pickup")
    args = parser.parse_args()
    try:
        main(args.scenario)
    except (RuntimeError, OSError, AssertionError, KeyError, StopIteration) as error:
        print(f"Demo kontrolü tamamlanamadı: {error}", file=sys.stderr)
        sys.exit(1)
