import {
  Paper,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TablePagination,
  TableRow,
} from '@mui/material';
import { CatalogQualityItem } from '../../api/specItemsApi';
import EmptyState from '../common/EmptyState';
import { columnLabel } from '../../utils/columnLabels';

const COLUMNS = [
  'catalog_item_id',
  'item_type',
  'short_code',
  'schedule',
  'material_description',
  'rating',
  'sap_label',
] as const;

function formatCell(value: unknown, column: string): string {
  if (value === null || value === undefined || value === '') {
    if (column === 'sap_label') return 'Não vinculado';
    return '—';
  }
  return String(value);
}

interface CatalogQualityTableProps {
  rows: CatalogQualityItem[];
  total: number;
  page: number;
  pageSize: number;
  onPageChange: (page: number) => void;
  onPageSizeChange: (pageSize: number) => void;
}

export default function CatalogQualityTable({
  rows,
  total,
  page,
  pageSize,
  onPageChange,
  onPageSizeChange,
}: CatalogQualityTableProps) {
  if (!rows.length) {
    return <EmptyState title="Nenhum item de catálogo encontrado" description="Ajuste os filtros ou refine a busca." />;
  }

  return (
    <Paper elevation={0} sx={{ border: 1, borderColor: 'divider', overflow: 'hidden' }}>
      <TableContainer sx={{ maxHeight: '70vh', overflowX: 'auto' }}>
        <Table stickyHeader size="small" sx={{ minWidth: 960 }}>
          <TableHead>
            <TableRow>
              {COLUMNS.map((column) => (
                <TableCell key={column} sx={{ whiteSpace: 'nowrap' }}>
                  {columnLabel(column)}
                </TableCell>
              ))}
            </TableRow>
          </TableHead>
          <TableBody>
            {rows.map((row) => (
              <TableRow key={row.catalog_item_id} hover>
                {COLUMNS.map((column) => (
                  <TableCell key={`${row.catalog_item_id}-${column}`}>
                    {formatCell(row[column as keyof CatalogQualityItem], column)}
                  </TableCell>
                ))}
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
      <TablePagination
        component="div"
        count={total}
        page={page}
        onPageChange={(_, newPage) => onPageChange(newPage)}
        rowsPerPage={pageSize}
        onRowsPerPageChange={(e) => onPageSizeChange(parseInt(e.target.value, 10))}
        rowsPerPageOptions={[25, 50, 100]}
        labelRowsPerPage="Linhas por página"
      />
    </Paper>
  );
}
