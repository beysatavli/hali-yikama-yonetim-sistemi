import { useState } from 'react'
import GirisEkrani from './GirisEkrani'
import DemoWorkspace from './DemoWorkspace'
import type { Session } from './api'
import './App.css'

const SESSION_KEY = 'hali-firma-demo-session'
function savedSession(): Session | null {
  try {
    const value = JSON.parse(sessionStorage.getItem(SESSION_KEY) || 'null')
    return value?.token && value?.user?.roles ? value : null
  } catch { return null }
}
export default function App() {
  const [session, setSession] = useState<Session | null>(savedSession)
  if (!session) return <GirisEkrani onGirisBasarili={data => {
    const next = { token: data.access_token, user: data.user }
    sessionStorage.setItem(SESSION_KEY, JSON.stringify(next)); setSession(next)
  }} />
  return <DemoWorkspace session={session} onLogout={() => { sessionStorage.removeItem(SESSION_KEY); setSession(null) }} />
}
