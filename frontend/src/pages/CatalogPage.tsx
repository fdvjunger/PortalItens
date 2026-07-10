import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Alert, Box, Button, Paper, Typography } from '@mui/material';
import OpenInNewIcon from '@mui/icons-material/OpenInNew';
import EmptyState from '../components/common/EmptyState';
import TableSkeleton from '../components/common/TableSkeleton';
import { DashboardStats, getApiErrorMessage, getDashboardStats } from '../api/specItemsApi';
import { stepTokens } from '../theme/tokens';
import { PRODUCTIVE_DASHBOARD_NOTE } from '../utils/productiveDashboard';

export default function CatalogPage() {
  const navigate = useNavigate();
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getDashboardStats({ include_external_items: 'false' });
      setStats(data);
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const catalogItemCount = stats?.unique_catalog_items ?? stats?.total_items ?? null;

  return (
    <Box>
      <Box sx={{ mb: 3, p: 3, borderRadius: 3, color: '#fff', background: stepTokens.gradient }}>
        <Typography variant="h4" sx={{ color: '#fff', mb: 1 }}>
          Catálogo
        </Typography>
        <Typography variant="body1" sx={{ color: 'rgba(255,255,255,0.9)', maxWidth: 760 }}>
          Itens cadastrados no catálogo normalizado do portal.
        </Typography>
        <Typography variant="body2" sx={{ color: 'rgba(255,255,255,0.82)', mt: 1 }}>
          {PRODUCTIVE_DASHBOARD_NOTE}
        </Typography>
      </Box>

      {error && (
        <Alert severity="error" sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}

      {loading || !stats ? (
        <TableSkeleton columns={1} rows={2} />
      ) : (
        <Paper sx={{ p: 3, mb: 3, maxWidth: { xs: '100%', sm: 360 } }}>
          <Typography variant="caption" color="text.secondary">
            Itens cadastrados
          </Typography>
          <Typography variant="h4" fontWeight={700}>
            {catalogItemCount?.toLocaleString('pt-BR') ?? '—'}
          </Typography>
        </Paper>
      )}

      <Button
        variant="contained"
        endIcon={<OpenInNewIcon />}
        onClick={() => navigate('/spec-items')}
        disabled={loading}
      >
        Abrir catálogo de itens
      </Button>

      {!loading && stats && catalogItemCount === null && (
        <Box sx={{ mt: 3 }}>
          <EmptyState
            title="Catálogo normalizado indisponível"
            description="Use a listagem de itens para consultar o catálogo."
          />
        </Box>
      )}
    </Box>
  );
}
