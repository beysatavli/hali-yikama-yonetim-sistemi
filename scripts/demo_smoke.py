#!/usr/bin/env python3
"""Çalışan yerel demoya bir kurgusal sipariş ekleyerek alım akışını doğrular."""
import json
import sys
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8010"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def request(path, token=None, method="GET", body=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(BASE + path, method=method, headers=headers,
                                 data=json.dumps(body).encode() if body is not None else None)
    try:
        with OPENER.open(req, timeout=15) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        detail = json.loads(error.read()).get("detail", str(error.code))
        raise RuntimeError(f"{method} {path}: {detail}") from error


def login(phone):
    return request("/api/auth/login", method="POST", body={"phone_number": phone, "password": "Demo12345!"})


def main():
    request("/api/health")
    customer, owner, courier = [login(phone) for phone in ("5552000001", "5552000002", "5552000003")]
    ct, ot, dt = [account["access_token"] for account in (customer, owner, courier)]
    vendor = request("/api/vendors/me", ot)
    vendor_id = vendor["id"]
    carpets = request(f'/api/carpets/customer/{customer["user"]["id"]}', ct)
    slots = request(f"/api/vendor-time-slots/vendor/{vendor_id}?slot_type=pickup", ct)
    options = request(f"/api/transport-tasks/vendor/{vendor_id}/assignment-options", ot)
    memberships = request('/api/vendor-staff/me', dt)
    driver_ids = {member['id'] for member in memberships if member['vendor_id'] == vendor_id}
    driver = next((staff for staff in options["staff"] if staff["staff_id"] in driver_ids), None)
    if not carpets or not slots or not driver or not options["vehicles"]:
        raise RuntimeError("Demo halısı, uygun saat, aktif demo kuryesi ve araç gerekiyor.")
    address = {"recipient_name": "Demo Müşteri", "recipient_phone": "5552000001", "city_name": "İstanbul",
               "district_name": "Kadıköy", "neighborhood": "Moda", "address_line": "Demo Sokak No: 1, Daire: 1"}
    cities = request("/api/locations/cities")
    city = next(city for city in cities if city["plate_code"] == "34")
    districts = request(f'/api/locations/cities/{city["id"]}/districts')
    district = next(district for district in districts if district["name"] == address["district_name"])
    body = {"vendor_id": vendor_id, "pickup_district_id": district["id"], "delivery_district_id": district["id"],
            "pickup_address": address, "delivery_address": address, "items": [{"carpet_id": carpets[0]["id"]}],
            "customer_note": "Demo 0.1 otomatik akış kontrolü — kurgusal kayıt."}
    preview = request("/api/orders/preview", ct, "POST", body)
    checkout = request("/api/orders/with-estimate", ct, "POST", {**body, "preview_token": preview["preview_token"]})
    order = checkout["order"]
    estimate = checkout["estimate"]
    if estimate["quote_type"] != "estimate" or estimate["status"] != "sent":
        raise RuntimeError("Onaylanan ön fiyat siparişle kaydedilmedi.")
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


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, AssertionError, KeyError, StopIteration) as error:
        print(f"Demo kontrolü tamamlanamadı: {error}", file=sys.stderr)
        sys.exit(1)
