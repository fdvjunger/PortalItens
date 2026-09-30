export interface SpecItemsFilterValues {
  global_search: string;
  cliente: string;
  item_type: string;
  short_code: string;
  schedule: string;
  material_description: string;
  mds: string;
  spec_id: string;
  masterlist_id: string;
  has_nace: string;
  rating: string;
  face: string;
  sap: string;
  has_weight: string;
  has_alterdata: string;
  has_paint_area: string;
  has_material: string;
}

export const emptySpecItemsFilters: SpecItemsFilterValues = {
  global_search: '',
  cliente: '',
  item_type: '',
  short_code: '',
  schedule: '',
  material_description: '',
  mds: '',
  spec_id: '',
  masterlist_id: '',
  has_nace: '',
  rating: '',
  face: '',
  sap: '',
  has_weight: '',
  has_alterdata: '',
  has_paint_area: '',
  has_material: '',
};

export const FILTER_LABELS: Record<keyof SpecItemsFilterValues, string> = {
  global_search: 'Busca global',
  cliente: 'Cliente',
  item_type: 'Família / Item Type',
  short_code: 'Short code',
  schedule: 'Schedule',
  material_description: 'Material',
  mds: 'MDS',
  spec_id: 'Spec',
  masterlist_id: 'Masterlist ID',
  has_nace: 'Has NACE',
  rating: 'Rating',
  face: 'Face',
  sap: 'SAP ID / código',
  has_weight: 'Com peso',
  has_alterdata: 'Com AlterDataID',
  has_paint_area: 'Com área de pintura',
  has_material: 'Com material',
};

export const FACE_OPTIONS = [
  { value: '', label: 'Todas' },
  { value: 'FF', label: 'FF - Face plana' },
  { value: 'RF', label: 'RF - Face com ressalto' },
  { value: 'RTJ', label: 'RTJ - Junta de anel' },
] as const;

export function filtersToQuery(filters: SpecItemsFilterValues): Record<string, string | undefined> {
  const query: Record<string, string | undefined> = {};
  (Object.keys(filters) as Array<keyof SpecItemsFilterValues>).forEach((key) => {
    const value = filters[key];
    if (value) query[key] = value;
  });
  return query;
}

export function countActiveFilters(filters: SpecItemsFilterValues): number {
  return (Object.keys(filters) as Array<keyof SpecItemsFilterValues>).filter((key) => Boolean(filters[key])).length;
}
