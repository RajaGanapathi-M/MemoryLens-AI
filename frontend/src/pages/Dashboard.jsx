import React, { useEffect, useState } from "react";
import { Box, Button, Card, CardContent, Grid, Skeleton, Stack, Typography } from "@mui/material";
import AddIcon from "@mui/icons-material/Add";
import CollectionsIcon from "@mui/icons-material/Collections";
import PhotoLibraryIcon from "@mui/icons-material/PhotoLibrary";
import AutoAwesomeIcon from "@mui/icons-material/AutoAwesome";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";

export default function Dashboard() {
  const [albums, setAlbums] = useState(null);
  const navigate = useNavigate();
  useEffect(() => { api.get("/api/albums").then(({ data }) => setAlbums(data)).catch(() => setAlbums([])); }, []);
  const statCards = [
    ["Memory albums", albums?.length ?? 0, <CollectionsIcon />],
    ["Uploaded media", "--", <PhotoLibraryIcon />],
    ["AI jobs", "--", <AutoAwesomeIcon />],
  ];
  return (
    <Box>
      <Stack direction={{ xs: "column", sm: "row" }} justifyContent="space-between" alignItems={{ xs: "stretch", sm: "center" }} mb={3}>
        <Box><Typography variant="h4">Good to see you</Typography><Typography color="text.secondary">Continue rebuilding the moments that matter.</Typography></Box>
        <Button variant="contained" startIcon={<AddIcon />} onClick={() => navigate("/album")} sx={{ mt: { xs: 2, sm: 0 } }}>New album</Button>
      </Stack>
      <Grid container spacing={2} mb={4}>
        {statCards.map(([label, value, icon]) => (
          <Grid size={{ xs: 12, sm: 4 }} key={label}><Card><CardContent><Stack direction="row" justifyContent="space-between" alignItems="center"><Box><Typography color="text.secondary">{label}</Typography><Typography variant="h4" mt={.5}>{value}</Typography></Box><Box sx={{ bgcolor: "secondary.main", color: "white", borderRadius: 3, p: 1.5, display: "grid" }}>{icon}</Box></Stack></CardContent></Card></Grid>
        ))}
      </Grid>
      <Typography variant="h5" mb={2}>Recent albums</Typography>
      {!albums ? <Skeleton variant="rounded" height={180} /> : albums.length === 0 ? (
        <Card sx={{ p: 5, textAlign: "center" }}><CollectionsIcon sx={{ fontSize: 48, color: "text.secondary" }} /><Typography variant="h6" mt={1}>No memories yet</Typography><Typography color="text.secondary" mb={2}>Create an album and upload your first batch.</Typography><Button variant="contained" onClick={() => navigate("/album")}>Create album</Button></Card>
      ) : (
        <Grid container spacing={2}>{albums.map((album) => <Grid size={{ xs: 12, sm: 6, md: 4 }} key={album.id}><Card sx={{ cursor: "pointer" }} onClick={() => navigate(`/album/${album.id}`)}><CardContent><Typography variant="h6" fontWeight={800}>{album.title}</Typography><Typography color="text.secondary" noWrap>{album.description || "Private memory album"}</Typography></CardContent></Card></Grid>)}</Grid>
      )}
    </Box>
  );
}
