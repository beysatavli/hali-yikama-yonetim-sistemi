export function LoadFeedback({ loading, error }: { loading: boolean; error?: string }) {
  if (loading) return <p role="status">Kayıtlar yükleniyor…</p>
  return error ? <p role="alert">{error}</p> : null
}

export function ActionFeedback({ error, message }: { error: string; message: string }) {
  return <>{error && <p role="alert">{error}</p>}{message && <p role="status">{message}</p>}</>
}
