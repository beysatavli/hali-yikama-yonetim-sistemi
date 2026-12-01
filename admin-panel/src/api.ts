export const API_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/, '')

export async function request<T>(path: string, token: string, method = 'GET', body?: unknown): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, {
    method, headers: { ...(token ? { Authorization: `Bearer ${token}` } : {}), ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}) },
    ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
  })
  if (!response.ok) {
    let message = `İşlem tamamlanamadı (${response.status}).`
    try {
      const data = await response.json()
      if (typeof data.detail === 'string') message = data.detail
      if (Array.isArray(data.detail)) {
        const issue = data.detail.find((entry: { msg?: unknown }) => typeof entry?.msg === 'string')
        if (issue) message = issue.msg.replace(/^Value error, /, '')
      }
    } catch { /* JSON olmayan hata */ }
    if (response.status === 401) message = 'Oturumunuz sona erdi. Çıkış yapıp yeniden giriş yapın.'
    throw new Error(message)
  }
  return response.status === 204 ? undefined as T : response.json()
}
