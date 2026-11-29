import { useState } from 'react'
import CampaignManagement from './CampaignManagement'
import NotificationTemplates from './NotificationTemplates'

export default function KampanyaBildirimYonetimi({ token }: { token: string }) {
  const [tab, setTab] = useState<'campaigns' | 'templates'>('campaigns')
  return <section className="content-card">
    <h2>Kampanyalar ve Bildirim Şablonları</h2>
    <nav className="api-controls finance-tabs" aria-label="Kampanya ve şablon bölümleri">
      <button aria-pressed={tab === 'campaigns'} onClick={() => setTab('campaigns')}>Kampanyalar</button>
      <button aria-pressed={tab === 'templates'} onClick={() => setTab('templates')}>Bildirim Şablonları</button>
    </nav>
    {tab === 'campaigns' ? <CampaignManagement token={token} /> : <NotificationTemplates token={token} />}
  </section>
}
