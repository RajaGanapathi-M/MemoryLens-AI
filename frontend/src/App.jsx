import React, { useMemo, useState } from "react";
import { Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import {
  AppBar, Avatar, Box, Button, CssBaseline, Divider, Drawer, IconButton,
  List, ListItemButton, ListItemIcon, ListItemText, ThemeProvider, Toolbar, Typography,
} from "@mui/material";
import MenuIcon from "@mui/icons-material/Menu";
import DashboardIcon from "@mui/icons-material/Dashboard";
import CollectionsIcon from "@mui/icons-material/Collections";
import TimelineIcon from "@mui/icons-material/Timeline";
import MapIcon from "@mui/icons-material/Map";
import AutoStoriesIcon from "@mui/icons-material/AutoStories";
import DownloadIcon from "@mui/icons-material/Download";
import ShieldIcon from "@mui/icons-material/Shield";
import DarkModeIcon from "@mui/icons-material/DarkMode";
import LightModeIcon from "@mui/icons-material/LightMode";
import LogoutIcon from "@mui/icons-material/Logout";
import { useAuth } from "./context/AuthContext";
import { createMemoryTheme } from "./theme";
import Landing from "./pages/Landing";
import Auth from "./pages/Auth";
import Dashboard from "./pages/Dashboard";
import Album from "./pages/Album";
import TimelinePage from "./pages/TimelinePage";
import MapPage from "./pages/MapPage";
import StoryPage from "./pages/StoryPage";
import Privacy from "./pages/Privacy";
import Admin from "./pages/Admin";

const drawerWidth = 248;

function Shell() {
  const { user, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [dark, setDark] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();
  const theme = useMemo(() => createMemoryTheme(dark), [dark]);

  const items = [
    ["Dashboard", "/dashboard", <DashboardIcon />],
    ["Albums", "/album", <CollectionsIcon />],
    ["Timeline", "/timeline", <TimelineIcon />],
    ["Journey Map", "/map", <MapIcon />],
    ["Story Studio", "/story", <AutoStoriesIcon />],
    ["Privacy", "/privacy", <ShieldIcon />],
  ];
  if (user?.role === "admin") items.push(["Admin", "/admin", <DownloadIcon />]);

  const drawer = (
    <Box sx={{ height: "100%", display: "flex", flexDirection: "column" }}>
      <Toolbar>
        <Box sx={{ width: 36, height: 36, mr: 1.5, borderRadius: 3, bgcolor: "secondary.main", display: "grid", placeItems: "center", color: "#fff", fontWeight: 900 }}>M</Box>
        <Typography variant="h6" fontWeight={800}>MemoryLens</Typography>
      </Toolbar>
      <Divider />
      <List sx={{ px: 1.5, py: 2 }}>
        {items.map(([label, path, icon]) => (
          <ListItemButton key={path} selected={location.pathname === path} onClick={() => { navigate(path); setMobileOpen(false); }} sx={{ mb: .5, borderRadius: 2 }}>
            <ListItemIcon sx={{ minWidth: 40 }}>{icon}</ListItemIcon>
            <ListItemText primary={label} primaryTypographyProps={{ fontWeight: 650 }} />
          </ListItemButton>
        ))}
      </List>
      <Box sx={{ mt: "auto", p: 2 }}>
        <Box sx={{ display: "flex", alignItems: "center", gap: 1.2, mb: 1 }}>
          <Avatar sx={{ bgcolor: "primary.main" }}>{user?.full_name?.[0] || "U"}</Avatar>
          <Box sx={{ minWidth: 0 }}>
            <Typography variant="body2" fontWeight={750} noWrap>{user?.full_name}</Typography>
            <Typography variant="caption" color="text.secondary">{user?.email}</Typography>
          </Box>
        </Box>
        <IconButton onClick={() => setDark((value) => !value)} aria-label="Toggle theme">{dark ? <LightModeIcon /> : <DarkModeIcon />}</IconButton>
        <IconButton onClick={logout} aria-label="Log out"><LogoutIcon /></IconButton>
      </Box>
    </Box>
  );

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <Box sx={{ display: "flex" }}>
        <AppBar position="fixed" elevation={0} sx={{ bgcolor: "background.paper", color: "text.primary", borderBottom: "1px solid", borderColor: "divider", ml: { md: `${drawerWidth}px` }, width: { md: `calc(100% - ${drawerWidth}px)` } }}>
          <Toolbar>
            <IconButton sx={{ display: { md: "none" }, mr: 1 }} onClick={() => setMobileOpen(true)}><MenuIcon /></IconButton>
            <Typography variant="h6" sx={{ fontWeight: 800 }}>Memory workspace</Typography>
          </Toolbar>
        </AppBar>
        <Box component="nav" sx={{ width: { md: drawerWidth }, flexShrink: { md: 0 } }}>
          <Drawer variant="temporary" open={mobileOpen} onClose={() => setMobileOpen(false)} sx={{ display: { xs: "block", md: "none" }, "& .MuiDrawer-paper": { width: drawerWidth } }}>{drawer}</Drawer>
          <Drawer variant="permanent" sx={{ display: { xs: "none", md: "block" }, "& .MuiDrawer-paper": { width: drawerWidth, borderRight: "1px solid", borderColor: "divider" } }} open>{drawer}</Drawer>
        </Box>
        <Box component="main" sx={{ flexGrow: 1, p: { xs: 2, md: 4 }, mt: 8, minHeight: "100vh" }}>
          <Routes>
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/album" element={<Album />} />
            <Route path="/album/:albumId" element={<Album />} />
            <Route path="/timeline" element={<TimelinePage />} />
            <Route path="/map" element={<MapPage />} />
            <Route path="/story" element={<StoryPage />} />
            <Route path="/privacy" element={<Privacy />} />
            <Route path="/admin" element={<Admin />} />
            <Route path="*" element={<Navigate to="/dashboard" replace />} />
          </Routes>
        </Box>
      </Box>
    </ThemeProvider>
  );
}

export default function App() {
  const { user, loading } = useAuth();
  if (loading) return <Box sx={{ minHeight: "100vh", display: "grid", placeItems: "center" }}>Loading MemoryLens...</Box>;
  return (
    <Routes>
      <Route path="/" element={user ? <Navigate to="/dashboard" replace /> : <Landing />} />
      <Route path="/auth" element={user ? <Navigate to="/dashboard" replace /> : <Auth />} />
      <Route path="/*" element={user ? <Shell /> : <Navigate to="/auth" replace />} />
    </Routes>
  );
}
