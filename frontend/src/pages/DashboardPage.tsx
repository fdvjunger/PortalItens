import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Alert,
  Box,
  Button,
  Grid,
  Typography,
} from '@mui/material';
import BusinessIcon from '@mui/icons-material/Business';
import LayersIcon from '@mui/icons-material/Layers';
import PeopleIcon from '@mui/icons-material/People';
import ActiveFilterChips from '../components/dashboard/ActiveFilterChips';
import ClientsTable from '../components/dashboard/ClientsTable';
import DashboardCharts from '../components/dashboard/DashboardCharts';
import DashboardFilterAccordion, { emptySpecItemsFilters } from '../components/dashboard/DashboardFilterAccordion';
import KpiCard from '../components/dashboard/KpiCard';
import SectionHeader from '../components/dashboard/SectionHeader';
import EmptyState from '../components/common/EmptyState';
import TableSkeleton from '../components/common/TableSkeleton';
import {
  DashboardStats,
  getApiErrorMessage,
  getDashboardStats,
} from '../api/specItemsApi';
import { SpecItemsFilterValues, filtersToQuery } from '../types/filters';
import { stepTokens } from '../theme/tokens';

export default function DashboardPage() {
  const navigate = useNavigate();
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

  return (
    <Box>
      <Box
        sx={{
          mb: 3,
          p: 3,
          borderRadius: 3,
          color: '#fff',
          background: stepTokens.gradient,
        }}
      >
        <Typography variant="h4" sx={{ color: '#fff' }} component="h1">
          Dashboard
        </Typography>
      </Box>

      {error && (
        <Alert severity="error" sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}

      {loading || !stats ? (
        <Grid container spacing={2} sx={{ mb: 3 }}>
          {Array.from({ length: 3 }).map((_, index) => (
            <Grid item xs={12} sm={6} md={4} key={`kpi-skel-${index}`}>
              <Box sx={{ p: 2, borderRadius: 2, bgcolor: 'background.paper', border: 1, borderColor: 'divider' }}>
                <TableSkeleton columns={1} rows={2} />
              </Box>
            </Grid>
          ))}
        </Grid>
      ) : (
        <>
          <Box
            sx={{
              display: 'grid',
              gap: 2,
              mb: 3,
              gridTemplateColumns: {
                xs: '1fr',
                sm: 'repeat(2, 1fr)',
                lg: 'repeat(3, 1fr)',
              },
            }}
          >
            <KpiCard
              title="Clientes"
              value={stats.unique_clients}
              icon={<PeopleIcon />}
              to="/clientes"
            />
            <KpiCard
              title="Specs"
              value={stats.unique_specs}
              icon={<BusinessIcon />}
              accent="secondary"
              to="/specs"
            />
            <KpiCard
              title="Itens"
              value={stats.total_occurrences}
              icon={<LayersIcon />}
              to="/spec-items"
            />
          </Box>

          <Box sx={{ mb: 3 }}>
            <SectionHeader title="Gráficos principais" subtitle="Distribuições e rankings do escopo produtivo STEP." />
            <DashboardCharts stats={stats} />
          </Box>
        </>
      )}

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

      {stats && (
        <Box sx={{ mb: 3, mt: 3 }}>
          <SectionHeader
            title="Visão por cliente"
            subtitle="Ranking operacional por volume e qualidade."
            action={(
              <Button variant="outlined" onClick={() => navigate('/clientes')}>
                Ver todos os clientes
              </Button>
            )}
          />
          {stats.clients_summary.length ? (
            <ClientsTable rows={stats.clients_summary} />
          ) : (
            <EmptyState title="Nenhum cliente encontrado" />
          )}
        </Box>
      )}
    </Box>
  );
}
