export const damageTypes = {
  tear: 'Yırtık', unravelling: 'Sökülme', burn: 'Yanık', color_fading: 'Renk solması',
  fringe_problem: 'Saçak hasarı', deformation: 'Deformasyon', other: 'Diğer',
}
type ObservationFields = {
  id: number; source: string; inspection_id: number | null; description: string | null
  position_description: string | null
}
export type Stain = ObservationFields & { stain_type_name: string; custom_type_name: string | null; quantity: number }
export type Damage = ObservationFields & { damage_type: keyof typeof damageTypes }
export type EvidenceLink = { photo_id: number; stain_id: number | null; damage_id: number | null }
export type Observation = {
  key: string; source: string; inspectionId: number | null; text: string
  link: { stain_id: number } | { damage_id: number }
}
export type StainType = { id: number; name: string; requires_description: boolean }

export function observations(stains: Stain[], damages: Damage[]): Observation[] {
  return [
    ...stains.map(row => ({
      key: `stain-${row.id}`, link: { stain_id: row.id }, source: row.source, inspectionId: row.inspection_id,
      text: [`Leke · ${row.custom_type_name || row.stain_type_name} · ${row.quantity} adet`, row.position_description, row.description].filter(Boolean).join(' · '),
    })),
    ...damages.map(row => ({
      key: `damage-${row.id}`, link: { damage_id: row.id }, source: row.source, inspectionId: row.inspection_id,
      text: [`Hasar · ${damageTypes[row.damage_type]}`, row.position_description, row.description].filter(Boolean).join(' · '),
    })),
  ]
}

export function linkedObservation(link: EvidenceLink) {
  return link.stain_id == null ? `damage-${link.damage_id}` : `stain-${link.stain_id}`
}
