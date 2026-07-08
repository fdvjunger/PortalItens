/** Labels amigáveis para colunas da listagem/export de itens. */

export const COLUMN_LABELS: Record<string, string> = {
  id: 'ID',
  cliente: 'Cliente',
  spec_id: 'Spec',
  source_page: 'Página',
  item_type: 'Família / Item Type',
  short_code: 'Short code',
  face: 'Face',
  face_description: 'Descrição da face',
  face_label: 'Face (rótulo)',
  item_description: 'Descrição técnica',
  nps: 'NPS',
  nps_polegadas: 'NPS (polegadas)',
  schedule: 'Schedule',
  geometric_standard: 'Padrão geométrico',
  eds_vds: 'EDS/VDS',
  end_conn_1: 'Conexão 1',
  end_conn_2: 'Conexão 2',
  material_description: 'Material',
  mds: 'MDS',
  rating: 'Rating',
  notes: 'Notas',
  item_key: 'Item key',
  sort_order: 'Ordem',
  is_active: 'Ativo',
  weight: 'Peso',
  weight_unit: 'Unidade de peso',
  weight_basis: 'Base do peso',
  dn_mm: 'DN (mm)',
  od_mm: 'OD (mm)',
  wall_thk_mm: 'Espessura (mm)',
  id_mm: 'ID (mm)',
  alterDataID: 'AlterDataID',
  has_nace: 'NACE',
  dm_ex: 'DM ex',
  area_m2_per_m: 'Área pintura (m²/m)',
  sch_mm: 'Schedule (mm)',
  radius: 'Raio',
  pipe_seam_type: 'Costura',
  created_at: 'Criado em',
  updated_at: 'Atualizado em',
};

/** Colunas virtuais (enrich) — não ordenáveis no banco. */
export const VIRTUAL_COLUMNS = new Set([
  'face',
  'face_description',
  'face_label',
  'item_description',
]);

export function columnLabel(column: string): string {
  return COLUMN_LABELS[column] ?? column;
}
