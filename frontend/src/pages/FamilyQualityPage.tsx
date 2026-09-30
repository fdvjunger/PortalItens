import { useCallback, useEffect, useMemo, useState } from 'react';
import { Alert, Box, Typography } from '@mui/material';
import ActiveFilterChips from '../components/dashboard/ActiveFilterChips';
import DashboardFilterAccordion, { emptySpecItemsFilters } from '../components/dashboard/DashboardFilterAccordion';
import CadastralQualityGauge from '../components/dashboard/CadastralQualityGauge';
import DataQualityTable from '../components/dashboard/DataQualityTable';
import EmptyState from '../components/common/EmptyState';
import TableSkeleton from '../components/common/TableSkeleton';
import { DashboardStats, getApiErrorMessage, getDashboardStats } from '../api/specItemsApi';
import { SpecItemsFilterValues, filtersToQuery } from '../types/filters';
import { stepTokens } from '../theme/tokens';
import { buildDataQualitySummary, computeOverallCadastralQuality } from '../utils/dataQualitySummary';

export default function FamilyQualityPage() {
  const [draftFilters, setDraftFilters] = useState<SpecItemsFilterValues>(emptySpecItemsFilters);
  const [appliedFilters, setAppliedFilters] = useState<SpecItemsFilterValues>(emptySpecItemsFilters);
  const [draftIncludeExternal, setDraftIncludeExternal] = useState(false);
  const [includeExternalItems, setIncludeExternalItems] = useState(false);
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const queryParams = useMemo(
    () => ({
      ...filtersToQuery(appliedFilters),
      include_external_items: includeExternalItems ? 'true' : 'false',
    }),
    [appliedFilters, includeExternalItems],
  );

  const loadStats = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getDashboardStats(queryParams);
      setStats(data);
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [queryParams]);

  useEffect(() => {
    loadStats();
  }, [loadStats]);

  const handleFilterChange = (field: keyof SpecItemsFilterValues, value: string) => {
    setDraftFilters((prev) => ({ ...prev, [field]: value }));
  };

  const handleApplyFilters = () => {
    setAppliedFilters(draftFilters);
    setIncludeExternalItems(draftIncludeExternal);
  };

  const handleClearFilters = () => {
    setDraftFilters(emptySpecItemsFilters);
    setAppliedFilters(emptySpecItemsFilters);
    setDraftIncludeExternal(false);
    setIncludeExternalItems(false);
  };

  const qualitySummary = useMemo(
    () => (stats ? buildDataQualitySummary(stats.total_occurrences, stats.distribution) : null),
    [stats],
  );

  const overallQuality = useMemo(
    () => (qualitySummary ? computeOverallCadastralQuality(qualitySummary) : null),
    [qualitySummary],
  );

  return (
    <Box>
      <Box
        sx={{
          mb: 3,
          p: { xs: 2, md: 3 },
          borderRadius: 3,
          color: '#fff',
          background: stepTokens.gradient,
          display: 'flex',
          flexDirection: { xs: 'column', md: 'row' },
          alignItems: { xs: 'stretch', md: 'center' },
          justifyContent: 'space-between',
          gap: { xs: 2, md: 3 },
        }}
      >
        <Box sx={{ flex: 1, minWidth: 0, display: 'flex', alignItems: 'center' }}>
          <Typography variant="h4" sx={{ color: '#fff', fontSize: { xs: '1.25rem', md: '1.75rem' }, fontWeight: 700 }}>
            ÍNDICE DE QUALIDADE DOS CAMPOS DO BANCO
          </Typography>
        </Box>

        <Box
          sx={{
            display: 'flex',
            justifyContent: { xs: 'center', md: 'flex-end' },
            alignItems: 'center',
            flexShrink: 0,
          }}
        >
          {overallQuality !== null ? (
            <CadastralQualityGauge value={overallQuality} size={220} />
          ) : (
            <Box sx={{ width: 220, height: 136, borderRadius: 2, bgcolor: 'rgba(255,255,255,0.08)' }} />
          )}
        </Box>
      </Box>

      <Box sx={{ mb: 2 }}>
        <DashboardFilterAccordion
          values={draftFilters}
          onChange={handleFilterChange}
          onApply={handleApplyFilters}
          onClear={handleClearFilters}
          includeExternalItems={draftIncludeExternal}
          onIncludeExternalItemsChange={setDraftIncludeExternal}
        />
      </Box>

      <ActiveFilterChips
        values={appliedFilters}
        onRemove={(field) => {
          const next = { ...appliedFilters, [field]: '' };
          setAppliedFilters(next);
          setDraftFilters(next);
        }}
      />

      {error && (
        <Alert severity="error" sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}

      {loading ? (
        <TableSkeleton columns={7} rows={12} />
      ) : stats?.quality_by_family.length && qualitySummary ? (
        <DataQualityTable
          rows={stats.quality_by_family}
          summary={qualitySummary}
          maxHeight="none"
          itemTypeLabel="Tipo de item"
          itemTypeShortLabel="Tipo"
          hideSummaryFamilyLabel
          metricMode="complete"
        />
      ) : (
        <EmptyState
          title="Sem dados para qualidade por família"
          description="Ajuste os filtros ou aguarde a carga dos dados."
        />
      )}
    </Box>
  );
}
