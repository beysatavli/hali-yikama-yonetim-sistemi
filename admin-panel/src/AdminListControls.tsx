import { pageSize } from './adminData'

export function LoadState({ loading, error, retry }: { loading: boolean; error?: string; retry: () => void }) {
  if (loading) return <p role="status">Yükleniyor…</p>
  return error ? <div><p role="alert">{error}</p><button onClick={retry}>Tekrar Dene</button></div> : null
}

export function PageNav({ offset, more, onChange }: { offset: number; more: boolean; onChange: (value: number) => void }) {
  return <nav className="api-controls" aria-label="Sayfalar">
    <button disabled={offset === 0} onClick={() => onChange(Math.max(0, offset - pageSize))}>Önceki</button>
    <span>Sayfa {Math.floor(offset / pageSize) + 1}</span>
    <button disabled={!more} onClick={() => onChange(offset + pageSize)}>Sonraki</button>
  </nav>
}
