import React, { useEffect, useState } from "react";
import { Alert, Card, CardContent, Grid, Typography } from "@mui/material";
import { api } from "../api/client";

export default function Admin() {
  const [stats, setStats] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => { api.get("/api/admin/stats").then(({ data }) => setStats(data)).catch((exc) => setError(exc?.response?.data?.detail || "Administrator access required")); }, []);
  if (error) return <Alert severity="error">{error}</Alert>;
  if (!stats) return <Typography>Loading system statistics...</Typography>;
  return (
    <>
      <Typography variant="h4" mb={3}>Administrator dashboard</Typography>
      <Grid container spacing={2}>{Object.entries(stats).map(([label, value]) => <Grid size={{ xs: 12, sm: 6, md: 4 }} key={label}><Card><CardContent><Typography color="text.secondary" sx={{ textTransform: "capitalize" }}>{label.replaceAll("_", " ")}</Typography><Typography variant="h4" mt={.5}>{value}</Typography></CardContent></Card></Grid>)}</Grid>
    </>
  );
}
