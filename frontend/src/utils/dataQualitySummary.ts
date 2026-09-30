import { DashboardStats } from '../api/specItemsApi';

export interface DataQualitySummary {
  totalItems: number;
  pctWithoutWeight: number;
  pctWithoutPaintArea: number;
  pctWithoutMaterial: number;
  pctWithoutAlterdata: number;
  pctWithoutSapId: number;
}

export function buildDataQualitySummary(
  totalItems: number,
  distribution: DashboardStats['distribution'],
): DataQualitySummary {
  const pct = (count: number) => (totalItems > 0 ? Math.round((count / totalItems) * 1000) / 10 : 0);

  return {
    totalItems,
    pctWithoutWeight: pct(distribution.without_weight),
    pctWithoutPaintArea: pct(distribution.without_paint_area),
    pctWithoutMaterial: pct(distribution.without_material),
    pctWithoutAlterdata: pct(distribution.without_alterdata_id),
    pctWithoutSapId: pct(distribution.without_sap_id ?? 0),
  };
}

export function toCompletePercent(missingPercent: number): number {
  return Math.round((100 - missingPercent) * 10) / 10;
}

/** Média da completude dos 5 indicadores gerais da qualidade cadastral. */
export function computeOverallCadastralQuality(summary: DataQualitySummary): number {
  const values = [
    toCompletePercent(summary.pctWithoutWeight),
    toCompletePercent(summary.pctWithoutPaintArea),
    toCompletePercent(summary.pctWithoutMaterial),
    toCompletePercent(summary.pctWithoutAlterdata),
    toCompletePercent(summary.pctWithoutSapId),
  ];
  const avg = values.reduce((acc, value) => acc + value, 0) / values.length;
  return Math.round(avg * 10) / 10;
}
