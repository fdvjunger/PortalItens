import { useMemo, useState } from 'react';
import {
  Paper,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  TableSortLabel,
  Typography,
  useMediaQuery,
  useTheme,
} from '@mui/material';
import { FamilyQualityRow } from '../../api/specItemsApi';
import PercentIndicator from './PercentIndicator';
import { DataQualitySummary } from '../../utils/dataQualitySummary';
import { stepTokens } from '../../theme/tokens';

type SortColumn =
  | 'item_type'
  | 'total'
  | 'pct_without_weight'
  | 'pct_without_paint_area'
  | 'pct_without_material'
  | 'pct_without_alterdata'
  | 'pct_without_sap_id';

interface DataQualityTableProps {
  rows: FamilyQualityRow[];
  summary?: DataQualitySummary;
  maxHeight?: number | 'none';
  defaultSortBy?: SortColumn;
  defaultSortDir?: 'asc' | 'desc';
  itemTypeLabel?: string;
  itemTypeShortLabel?: string;
  hideSummaryFamilyLabel?: boolean;
  metricMode?: 'missing' | 'complete';
}

const COLUMNS_MISSING: Array<{ id: SortColumn; label: string; shortLabel: string; align?: 'right' }> = [
  { id: 'item_type', label: 'Família / Item Type', shortLabel: 'Família' },
  { id: 'total', label: 'Itens', shortLabel: 'Itens', align: 'right' },
  { id: 'pct_without_weight', label: '% sem peso', shortLabel: '% peso' },
  { id: 'pct_without_paint_area', label: '% sem área pintura', shortLabel: '% pintura' },
  { id: 'pct_without_material', label: '% sem material', shortLabel: '% material' },
  { id: 'pct_without_alterdata', label: '% sem AlterDataID', shortLabel: '% AlterData' },
  { id: 'pct_without_sap_id', label: '% sem SAP ID', shortLabel: '% SAP' },
];

const COLUMNS_COMPLETE: Array<{ id: SortColumn; label: string; shortLabel: string; align?: 'right' }> = [
  { id: 'item_type', label: 'Família / Item Type', shortLabel: 'Família' },
  { id: 'total', label: 'Itens', shortLabel: 'Itens', align: 'right' },
  { id: 'pct_without_weight', label: 'Peso', shortLabel: 'Peso' },
  { id: 'pct_without_paint_area', label: 'Área pintura', shortLabel: 'Pintura' },
  { id: 'pct_without_material', label: 'Material', shortLabel: 'Material' },
  { id: 'pct_without_alterdata', label: 'AlterDataID', shortLabel: 'AlterData' },
  { id: 'pct_without_sap_id', label: 'SAP ID', shortLabel: 'SAP' },
];

function toCompletePercent(missingPercent: number): number {
  return Math.round((100 - missingPercent) * 10) / 10;
}

function compareRows(
  a: FamilyQualityRow,
  b: FamilyQualityRow,
  sortBy: SortColumn,
  sortDir: 'asc' | 'desc',
  metricMode: 'missing' | 'complete',
) {
  const dir = sortDir === 'asc' ? 1 : -1;
  if (sortBy === 'item_type') {
    return a.item_type.localeCompare(b.item_type, 'pt-BR') * dir;
  }
  let aVal = a[sortBy] as number;
  let bVal = b[sortBy] as number;
  if (metricMode === 'complete' && sortBy.startsWith('pct_without_')) {
    aVal = toCompletePercent(aVal);
    bVal = toCompletePercent(bVal);
  }
  return (aVal - bVal) * dir;
}

function stickyFamilyCellSx(isSummary = false) {
  return {
    position: 'sticky' as const,
    left: 0,
    zIndex: isSummary ? 3 : 1,
    bgcolor: isSummary ? `${stepTokens.primary}10` : 'background.paper',
    borderRight: `1px solid ${stepTokens.border}`,
    minWidth: { xs: 120, sm: 160, md: 200 },
    maxWidth: { xs: 160, sm: 220, md: 280 },
    whiteSpace: 'nowrap' as const,
    overflow: 'hidden',
    textOverflow: 'ellipsis',
  };
}

function summaryCellSx(align?: 'right') {
  return {
    bgcolor: `${stepTokens.primary}10`,
    borderBottom: `2px solid ${stepTokens.border}`,
    whiteSpace: 'nowrap' as const,
    verticalAlign: 'bottom' as const,
    py: { xs: 1, sm: 1.5 },
    px: { xs: 1, sm: 2 },
    fontSize: { xs: '0.75rem', sm: '0.875rem' },
    ...(align && { textAlign: align }),
  };
}

function headerCellSx(colId: SortColumn) {
  return {
    bgcolor: 'background.paper',
    whiteSpace: 'nowrap' as const,
    borderBottom: 1,
    borderColor: 'divider',
    py: { xs: 1, sm: 1.5 },
    px: { xs: 1, sm: 2 },
    fontSize: { xs: '0.7rem', sm: '0.8rem' },
    ...(colId !== 'item_type' && { minWidth: { xs: 88, sm: 110, md: 130 } }),
    ...(colId === 'total' && { minWidth: { xs: 64, sm: 80 } }),
  };
}

export default function DataQualityTable({
  rows,
  summary,
  maxHeight = 480,
  defaultSortBy = 'total',
  defaultSortDir = 'desc',
  itemTypeLabel = 'Família / Item Type',
  itemTypeShortLabel = 'Família',
  hideSummaryFamilyLabel = false,
  metricMode = 'missing',
}: DataQualityTableProps) {
  const theme = useTheme();
  const isCompact = useMediaQuery(theme.breakpoints.down('md'));
  const columns = metricMode === 'complete' ? COLUMNS_COMPLETE : COLUMNS_MISSING;
  const showComplete = metricMode === 'complete';
  const [sortBy, setSortBy] = useState<SortColumn>(defaultSortBy);
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>(defaultSortDir);

  const sortedRows = useMemo(
    () => [...rows].sort((a, b) => compareRows(a, b, sortBy, sortDir, metricMode)),
    [rows, sortBy, sortDir, metricMode],
  );

  const columnLabel = (col: (typeof columns)[number]) => {
    if (col.id === 'item_type') {
      return isCompact ? itemTypeShortLabel : itemTypeLabel;
    }
    return isCompact ? col.shortLabel : col.label;
  };

  const metricValue = (missingPercent: number) => (
    showComplete ? toCompletePercent(missingPercent) : missingPercent
  );

  const handleSort = (column: SortColumn) => {
    if (sortBy === column) {
      setSortDir((prev) => (prev === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortBy(column);
      setSortDir(column === 'item_type' ? 'asc' : 'desc');
    }
  };

  return (
    <Paper
      elevation={0}
      sx={{
        border: 1,
        borderColor: 'divider',
        overflow: 'hidden',
        width: '100%',
      }}
    >
      <TableContainer
        sx={{
          overflowX: 'auto',
          WebkitOverflowScrolling: 'touch',
          width: '100%',
          ...(maxHeight !== 'none' && summary && { maxHeight: maxHeight + 72 }),
          ...(maxHeight !== 'none' && !summary && { maxHeight }),
        }}
      >
        <Table
          size="small"
          stickyHeader
          sx={{
            minWidth: { xs: 640, sm: 760, md: '100%' },
            tableLayout: { md: 'auto' },
          }}
        >
          {summary && (
            <TableHead>
              <TableRow>
                <TableCell sx={{ ...summaryCellSx(), ...stickyFamilyCellSx(true) }}>
                  {!hideSummaryFamilyLabel && (
                    <>
                      <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 0.5 }}>
                        Total geral
                      </Typography>
                      <Typography variant="body2" fontWeight={700} color="text.secondary" noWrap>
                        Todas as famílias
                      </Typography>
                    </>
                  )}
                </TableCell>
                <TableCell align="right" sx={summaryCellSx('right')}>
                  <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 0.5 }}>
                    Itens
                  </Typography>
                  <Typography
                    variant={isCompact ? 'body1' : 'h6'}
                    fontWeight={700}
                    sx={{ color: stepTokens.neutral900, lineHeight: 1.2 }}
                  >
                    {summary.totalItems.toLocaleString('pt-BR')}
                  </Typography>
                </TableCell>
                <TableCell sx={summaryCellSx()}>
                  <PercentIndicator
                    value={metricValue(summary.pctWithoutWeight)}
                    label={isCompact ? undefined : 'Geral'}
                    compact={isCompact}
                    invertSeverity={showComplete}
                  />
                </TableCell>
                <TableCell sx={summaryCellSx()}>
                  <PercentIndicator
                    value={metricValue(summary.pctWithoutPaintArea)}
                    label={isCompact ? undefined : 'Geral'}
                    compact={isCompact}
                    invertSeverity={showComplete}
                  />
                </TableCell>
                <TableCell sx={summaryCellSx()}>
                  <PercentIndicator
                    value={metricValue(summary.pctWithoutMaterial)}
                    label={isCompact ? undefined : 'Geral'}
                    compact={isCompact}
                    invertSeverity={showComplete}
                  />
                </TableCell>
                <TableCell sx={summaryCellSx()}>
                  <PercentIndicator
                    value={metricValue(summary.pctWithoutAlterdata)}
                    label={isCompact ? undefined : 'Geral'}
                    compact={isCompact}
                    invertSeverity={showComplete}
                  />
                </TableCell>
                <TableCell sx={summaryCellSx()}>
                  <PercentIndicator
                    value={metricValue(summary.pctWithoutSapId)}
                    label={isCompact ? undefined : 'Geral'}
                    compact={isCompact}
                    invertSeverity={showComplete}
                  />
                </TableCell>
              </TableRow>
            </TableHead>
          )}

          <TableHead>
            <TableRow>
              {columns.map((col) => (
                <TableCell
                  key={col.id}
                  align={col.align}
                  sx={{
                    ...headerCellSx(col.id),
                    ...(col.id === 'item_type' ? stickyFamilyCellSx() : {}),
                  }}
                >
                  <TableSortLabel
                    active={sortBy === col.id}
                    direction={sortBy === col.id ? sortDir : 'asc'}
                    onClick={() => handleSort(col.id)}
                    sx={{ '& .MuiTableSortLabel-icon': { fontSize: { xs: '1rem', sm: '1.25rem' } } }}
                  >
                    {columnLabel(col)}
                  </TableSortLabel>
                </TableCell>
              ))}
            </TableRow>
          </TableHead>

          <TableBody>
            {sortedRows.map((row) => (
              <TableRow key={row.item_type} hover>
                <TableCell sx={{ ...stickyFamilyCellSx(), fontWeight: 600 }} title={row.item_type}>
                  {row.item_type}
                </TableCell>
                <TableCell align="right" sx={{ px: { xs: 1, sm: 2 }, whiteSpace: 'nowrap' }}>
                  {row.total.toLocaleString('pt-BR')}
                </TableCell>
                <TableCell sx={{ px: { xs: 1, sm: 2 } }}>
                  <PercentIndicator
                    value={metricValue(row.pct_without_weight)}
                    compact={isCompact}
                    invertSeverity={showComplete}
                  />
                </TableCell>
                <TableCell sx={{ px: { xs: 1, sm: 2 } }}>
                  <PercentIndicator
                    value={metricValue(row.pct_without_paint_area)}
                    compact={isCompact}
                    invertSeverity={showComplete}
                  />
                </TableCell>
                <TableCell sx={{ px: { xs: 1, sm: 2 } }}>
                  <PercentIndicator
                    value={metricValue(row.pct_without_material)}
                    compact={isCompact}
                    invertSeverity={showComplete}
                  />
                </TableCell>
                <TableCell sx={{ px: { xs: 1, sm: 2 } }}>
                  <PercentIndicator
                    value={metricValue(row.pct_without_alterdata)}
                    compact={isCompact}
                    invertSeverity={showComplete}
                  />
                </TableCell>
                <TableCell sx={{ px: { xs: 1, sm: 2 } }}>
                  <PercentIndicator
                    value={metricValue(row.pct_without_sap_id ?? 0)}
                    compact={isCompact}
                    invertSeverity={showComplete}
                  />
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
    </Paper>
  );
}
