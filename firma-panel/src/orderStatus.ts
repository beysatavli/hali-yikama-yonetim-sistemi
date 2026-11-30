export const durumEtiketleri: Record<string, string> = {
  pending: 'Talep Alındı',
  pickup_scheduled: 'Randevu Onaylandı',
  picked_up: 'Teslim Alındı',
  at_facility: 'Tesiste',
  under_inspection: 'Fiziksel Kontrol',
  awaiting_price_approval: 'Müşteri Onayı Bekleniyor',
  price_rejected: 'Fiyat Reddedildi',
  return_scheduled: 'İade Planlandı',
  returning: 'İade Yolunda',
  returned: 'İade Edildi',
  awaiting_payment: 'Ödeme Bekleniyor',
  paid: 'Ödeme Alındı',
  washing: 'Yıkamada',
  stain_treatment: 'Leke İşleminde',
  washed: 'Yıkandı',
  drying: 'Kurutmada',
  quality_control: 'Kalite Kontrol',
  rework: 'Yeniden İşlem',
  packaged: 'Paketlendi',
  ready_for_delivery: 'Teslime Hazır',
  out_for_delivery: 'Dağıtımda',
  delivered: 'Teslim Edildi',
  cancelled: 'İptal Edildi',
}

// Görünen seçenekler backend'in mevcut durum geçişlerine göre sınırlanır.
// İşlem ve firma yetkisini her zaman API yeniden doğrular.
const sonrakiDurumlar: Record<string, string[]> = {
  pending: ['pickup_scheduled', 'cancelled'],
  pickup_scheduled: ['picked_up', 'cancelled'],
  picked_up: ['at_facility'],
  at_facility: ['under_inspection'],
  under_inspection: [],
  awaiting_price_approval: [],
  price_rejected: ['return_scheduled'],
  return_scheduled: ['returning', 'cancelled'],
  returning: ['returned'],
  returned: [],
  awaiting_payment: [],
  paid: ['washing'],
  washing: ['stain_treatment', 'washed'],
  stain_treatment: ['washed'],
  washed: ['drying'],
  drying: ['quality_control'],
  quality_control: ['rework', 'packaged'],
  rework: ['washing', 'stain_treatment'],
  packaged: ['ready_for_delivery'],
  ready_for_delivery: ['out_for_delivery'],
  out_for_delivery: ['delivered'],
  delivered: [],
  cancelled: [],
}

const personelDurumlari: Record<string, string[]> = {
  operations_staff: ['at_facility', 'under_inspection', 'washing', 'stain_treatment', 'washed', 'drying', 'packaged', 'ready_for_delivery'],
  courier: ['picked_up', 'returning', 'returned', 'out_for_delivery', 'delivered'],
  quality_control: ['under_inspection', 'quality_control', 'rework'],
}

export function durumEtiketi(code: string) {
  return durumEtiketleri[code] ?? `Bilinmeyen durum (${code})`
}

export function durumSecenekleri(code: string, roles: string[]) {
  const next = sonrakiDurumlar[code] ?? []
  if (roles.some((role) => ['vendor_owner', 'vendor_manager'].includes(role))) return next
  return next.filter((status) => roles.some((role) => personelDurumlari[role]?.includes(status)))
}
