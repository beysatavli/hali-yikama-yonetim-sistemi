export const money = new Intl.NumberFormat('tr-TR', { style: 'currency', currency: 'TRY' })

export function normalizePrice(text: string) {
  const value = text.trim().replace(',', '.')
  return /^\d{1,10}(?:\.\d{1,2})?$/.test(value) ? value : null
}
