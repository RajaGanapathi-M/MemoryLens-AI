import React from "react";
import { Box, Button, Container, Stack, Typography, Chip } from "@mui/material";
import { useNavigate } from "react-router-dom";

export default function Landing() {
  const navigate = useNavigate();
  return (
    <Box sx={{ minHeight: "100vh", bgcolor: "#102A43", color: "white", backgroundImage: "radial-gradient(circle at 80% 20%, rgba(21,152,149,.28), transparent 28%)" }}>
      <Container maxWidth="lg" sx={{ py: { xs: 3, md: 5 } }}>
        <Stack direction="row" justifyContent="space-between" alignItems="center">
          <Typography variant="h5" fontWeight={900}>MemoryLens AI</Typography>
          <Button variant="contained" color="secondary" onClick={() => navigate("/auth")}>Open workspace</Button>
        </Stack>
        <Stack direction={{ xs: "column", md: "row" }} alignItems="center" sx={{ minHeight: "78vh", gap: 6 }}>
          <Box sx={{ flex: 1 }}>
            <Chip label="AI-powered memory reconstruction" sx={{ mb: 3, bgcolor: "rgba(255,255,255,.12)", color: "white" }} />
            <Typography variant="h2" sx={{ fontWeight: 850, lineHeight: 1.05, mb: 3, fontSize: { xs: 44, md: 68 } }}>Turn scattered moments into a story.</Typography>
            <Typography variant="h6" sx={{ color: "rgba(255,255,255,.72)", maxWidth: 620, mb: 4 }}>Upload photos and videos. MemoryLens reconstructs events, timelines, locations, and narratives while keeping review and privacy in your control.</Typography>
            <Button size="large" variant="contained" color="secondary" onClick={() => navigate("/auth")} sx={{ px: 4, py: 1.5 }}>Create your first memory album</Button>
          </Box>
          <Box sx={{ flex: 1, width: "100%" }}>
            <Box sx={{ aspectRatio: "4/3", borderRadius: 5, p: 2, bgcolor: "rgba(255,255,255,.08)", border: "1px solid rgba(255,255,255,.16)" }}>
              <Box sx={{ height: "100%", borderRadius: 4, bgcolor: "#F5F7FA", p: 3, color: "#102A43" }}>
                <Typography fontWeight={850}>Summer Journey</Typography>
                <Box sx={{ mt: 2, height: 8, width: "55%", bgcolor: "#159895", borderRadius: 4 }} />
                <Box sx={{ mt: 3, display: "grid", gridTemplateColumns: "repeat(3,1fr)", gap: 1.5 }}>
                  {[0,1,2,3,4,5].map((item) => <Box key={item} sx={{ aspectRatio: "1", borderRadius: 2, bgcolor: item % 2 ? "#BCD9D7" : "#CBD5E1" }} />)}
                </Box>
              </Box>
            </Box>
          </Box>
        </Stack>
      </Container>
    </Box>
  );
}
