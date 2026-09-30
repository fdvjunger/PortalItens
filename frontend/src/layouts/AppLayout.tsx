import { useState } from 'react';
import { NavLink, Outlet } from 'react-router-dom';
import {
  AppBar,
  Box,
  Divider,
  Drawer,
  IconButton,
  List,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  Toolbar,
  Tooltip,
  Typography,
  useMediaQuery,
  useTheme,
} from '@mui/material';
import DashboardIcon from '@mui/icons-material/Dashboard';
import InventoryIcon from '@mui/icons-material/Inventory';
import UploadFileIcon from '@mui/icons-material/UploadFile';
import PeopleIcon from '@mui/icons-material/People';
import DescriptionIcon from '@mui/icons-material/Description';
import CategoryIcon from '@mui/icons-material/Category';
import FactCheckIcon from '@mui/icons-material/FactCheck';
import ChevronLeftIcon from '@mui/icons-material/ChevronLeft';
import ChevronRightIcon from '@mui/icons-material/ChevronRight';
import MenuIcon from '@mui/icons-material/Menu';
import { MODULE_DESCRIPTION, MODULE_NAME } from '../constants/branding';
import { stepTokens } from '../theme/tokens';

const drawerWidthExpanded = 260;
const drawerWidthCollapsed = 72;

const menuItems = [
  { label: 'Dashboard', path: '/dashboard', icon: <DashboardIcon /> },
  { label: 'Qualidade cadastral', path: '/qualidade-familia', icon: <FactCheckIcon /> },
  { label: 'Clientes', path: '/clientes', icon: <PeopleIcon /> },
  { label: 'Specs', path: '/specs', icon: <DescriptionIcon /> },
  { label: 'Catálogo', path: '/catalog-items', icon: <CategoryIcon /> },
  { label: 'Itens', path: '/spec-items', icon: <InventoryIcon /> },
  { label: 'Importar Excel', path: '/import-excel', icon: <UploadFileIcon /> },
];

export default function AppLayout() {
  const theme = useTheme();
  const isMobile = useMediaQuery(theme.breakpoints.down('sm'));
  const [mobileOpen, setMobileOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);

  const drawerWidth = collapsed && !isMobile ? drawerWidthCollapsed : drawerWidthExpanded;
  const showCollapsed = collapsed && !isMobile;

  const drawer = (
    <Box sx={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
      <Toolbar
        sx={{
          px: showCollapsed ? 1 : 2,
          minHeight: { sm: 64 },
          justifyContent: showCollapsed ? 'center' : 'space-between',
        }}
      >
        {!showCollapsed && (
          <Box>
            <Typography variant="subtitle2" sx={{ color: stepTokens.secondary, fontWeight: 700, letterSpacing: 1 }}>
              STEP
            </Typography>
            <Typography variant="h6" noWrap sx={{ fontWeight: 700, lineHeight: 1.1 }}>
              {MODULE_NAME}
            </Typography>
          </Box>
        )}
        {!isMobile && (
          <IconButton
            onClick={() => setCollapsed((prev) => !prev)}
            aria-label={showCollapsed ? 'Expandir menu' : 'Recolher menu'}
            size="small"
            sx={{ color: 'text.secondary' }}
          >
            {showCollapsed ? <ChevronRightIcon /> : <ChevronLeftIcon />}
          </IconButton>
        )}
      </Toolbar>
      <Divider />
      <List sx={{ px: showCollapsed ? 0.5 : 1, py: 1 }}>
        {menuItems.map((item) => (
          <Tooltip key={item.path} title={showCollapsed ? item.label : ''} placement="right" arrow>
            <ListItemButton
              component={NavLink}
              to={item.path}
              onClick={() => setMobileOpen(false)}
              sx={{
                borderRadius: 2,
                mb: 0.5,
                justifyContent: showCollapsed ? 'center' : 'flex-start',
                px: showCollapsed ? 1 : 2,
                '&.active': {
                  background: `${stepTokens.primary}12`,
                  color: stepTokens.primary,
                  '& .MuiListItemIcon-root': { color: stepTokens.primary },
                },
              }}
            >
              <ListItemIcon
                sx={{
                  minWidth: showCollapsed ? 0 : 40,
                  justifyContent: 'center',
                }}
              >
                {item.icon}
              </ListItemIcon>
              {!showCollapsed && <ListItemText primary={item.label} />}
            </ListItemButton>
          </Tooltip>
        ))}
      </List>
      {!showCollapsed && (
        <Box sx={{ mt: 'auto', p: 2 }}>
          <Typography variant="caption" color="text.secondary">
            STEP Integrated Solutions
          </Typography>
        </Box>
      )}
    </Box>
  );

  return (
    <Box sx={{ display: 'flex' }}>
      <AppBar
        position="fixed"
        sx={{
          zIndex: (t) => t.zIndex.drawer + 1,
          width: { sm: `calc(100% - ${drawerWidth}px)` },
          ml: { sm: `${drawerWidth}px` },
          transition: theme.transitions.create(['width', 'margin'], {
            easing: theme.transitions.easing.sharp,
            duration: theme.transitions.duration.leavingScreen,
          }),
        }}
      >
        <Toolbar>
          {isMobile && (
            <IconButton
              color="inherit"
              edge="start"
              onClick={() => setMobileOpen(true)}
              aria-label="Abrir menu"
              sx={{ mr: 1 }}
            >
              <MenuIcon />
            </IconButton>
          )}
          <Typography variant="h6" noWrap component="div" sx={{ fontWeight: 700 }}>
            {MODULE_NAME}
          </Typography>
          <Typography variant="body2" sx={{ ml: 2, opacity: 0.9, display: { xs: 'none', md: 'block' } }}>
            {MODULE_DESCRIPTION}
          </Typography>
        </Toolbar>
      </AppBar>

      <Box component="nav" sx={{ width: { sm: drawerWidth }, flexShrink: { sm: 0 } }}>
        <Drawer
          variant="temporary"
          open={mobileOpen}
          onClose={() => setMobileOpen(false)}
          ModalProps={{ keepMounted: true }}
          sx={{
            display: { xs: 'block', sm: 'none' },
            '& .MuiDrawer-paper': { boxSizing: 'border-box', width: drawerWidthExpanded },
          }}
        >
          {drawer}
        </Drawer>
        <Drawer
          variant="permanent"
          sx={{
            display: { xs: 'none', sm: 'block' },
            '& .MuiDrawer-paper': {
              boxSizing: 'border-box',
              width: drawerWidth,
              transition: theme.transitions.create('width', {
                easing: theme.transitions.easing.sharp,
                duration: theme.transitions.duration.enteringScreen,
              }),
              overflowX: 'hidden',
            },
          }}
          open
        >
          {drawer}
        </Drawer>
      </Box>

      <Box
        component="main"
        sx={{
          flexGrow: 1,
          p: { xs: 2, md: 3 },
          width: { sm: `calc(100% - ${drawerWidth}px)` },
          mt: 8,
          backgroundColor: 'background.default',
          minHeight: '100vh',
          transition: theme.transitions.create(['width', 'margin'], {
            easing: theme.transitions.easing.sharp,
            duration: theme.transitions.duration.leavingScreen,
          }),
        }}
      >
        <Outlet />
      </Box>
    </Box>
  );
}
