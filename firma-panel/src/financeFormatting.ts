export function financeMoney(amount: string, currency: string) {
  // The API returns nonnegative decimal strings with up to two fractional digits.
  const [whole, fraction = ''] = amount.split('.')
  return new Intl.NumberFormat('tr-TR', { style: 'currency', currency, minimumFractionDigits: 2, maximumFractionDigits: 2 })
    .formatToParts(BigInt(whole))
    .map((part) => part.type === 'fraction' ? fraction.padEnd(2, '0') : part.value)
    .join('')
}
