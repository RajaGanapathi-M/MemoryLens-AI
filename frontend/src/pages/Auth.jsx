import React, { useState } from "react";
import { Alert, Box, Button, Card, Container, Divider, Stack, TextField, Typography } from "@mui/material";
import { useAuth } from "../context/AuthContext";

export default function Auth() {
  const { login, register } = useAuth();
  const [mode, setMode] = useState("login");
  const [form, setForm] = useState({ email: "", password: "", full_name: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (event) => {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      mode === "login" ? await login(form.email, form.password) : await register(form.email, form.full_name, form.password);
    } catch (exc) {
      setError(exc?.response?.data?.detail || "Authentication failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <Box sx={{ minHeight: "100vh", display: "grid", placeItems: "center", bgcolor: "background.default", p: 2 }}>
      <Container maxWidth="xs">
        <Card sx={{ p: { xs: 3, sm: 4 } }}>
          <Typography variant="h5" fontWeight={850} mb={.5}>MemoryLens AI</Typography>
          <Typography color="text.secondary" mb={3}>{mode === "login" ? "Welcome back" : "Create your private workspace"}</Typography>
          {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
          <form onSubmit={submit}>
            <Stack spacing={2}>
              {mode === "register" && <TextField label="Full name" value={form.full_name} onChange={(event) => setForm({ ...form, full_name: event.target.value })} required />}
              <TextField label="Email" type="email" value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} required />
              <TextField label="Password" type="password" value={form.password} onChange={(event) => setForm({ ...form, password: event.target.value })} required />
              <Button type="submit" variant="contained" size="large" disabled={busy}>{busy ? "Please wait..." : mode === "login" ? "Sign in" : "Create account"}</Button>
            </Stack>
          </form>
          <Divider sx={{ my: 3 }} />
          <Button fullWidth onClick={() => setMode(mode === "login" ? "register" : "login")}>{mode === "login" ? "New to MemoryLens? Create account" : "Already have an account? Sign in"}</Button>
        </Card>
      </Container>
    </Box>
  );
}
