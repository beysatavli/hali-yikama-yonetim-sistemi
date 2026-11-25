import { useState } from 'react'
import FirmaAraclari from './FirmaAraclari'
import FirmaTasimaGorevleri from './FirmaTasimaGorevleri'

export default function AracTeslimatYonetimi(props: { token: string; vendorId: number }) {
  const [section, setSection] = useState<'vehicles' | 'tasks'>('vehicles')
  return <section className="content-card">
    <nav className="operation-tools" aria-label="Araç ve taşıma bölümleri">
      <button aria-pressed={section === 'vehicles'} onClick={() => setSection('vehicles')}>Araçlar</button>
      <button aria-pressed={section === 'tasks'} onClick={() => setSection('tasks')}>Taşıma Görevleri</button>
    </nav>
    {section === 'vehicles' ? <FirmaAraclari {...props} /> : <FirmaTasimaGorevleri {...props} />}
  </section>
}
