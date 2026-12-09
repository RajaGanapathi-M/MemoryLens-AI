import React, { useEffect, useState } from "react";
import { Alert, Box, Button, Card, CardContent, FormControlLabel, Switch, Typography } from "@mui/material";
import { useAuth } from "../context/AuthContext";
import { api } from "../api/client";

export default function Privacy() {
  const { user, setUser } = useAuth();
  const [values, setValues] = useState({ cloud_ai: false, gps: false, face_grouping: false });
  const [message, setMessage] = useState("");
  useEffect(() => {
    if (user) setValues({ cloud_ai: user.cloud_ai_consent, gps: user.gps_consent, face_grouping: user.face_consent });
  }, [user]);
  const save = async () => {
    try {
      const { data } = await api.put("/api/privacy/consents", values);
      setUser(data);
      setMessage("Privacy preferences saved");
    } catch (exc) { setMessage(exc?.response?.data?.detail || "Could not save preferences"); }
  };
  return (
    <Box>
      <Typography variant="h4" mb={3}>Privacy & consent</Typography>
      {message && <Alert severity="success" sx={{ mb: 2 }}>{message}</Alert>}
      <Card><CardContent>
        <Typography variant="h6" mb={1}>External processing</Typography>
        <FormControlLabel control={<Switch checked={values.cloud_ai} onChange={(e) => setValues({ ...values, cloud_ai: e.target.checked })} />} label="Send approved media text and metadata to hosted AI providers" />
        <Typography variant="body2" color="text.secondary" mb={2}>Required for hosted BLIP, Whisper, embedding, and story features.</Typography>
        <FormControlLabel control={<Switch checked={values.gps} onChange={(e) => setValues({ ...values, gps: e.target.checked })} />} label="Allow GPS metadata processing and reverse geocoding" />
        <Typography variant="body2" color="text.secondary" mb={2}>GPS is treated as sensitive personal information.</Typography>
        <FormControlLabel control={<Switch checked={values.face_grouping} onChange={(e) => setValues({ ...values, face_grouping: e.target.checked })} />} label="Enable optional face grouping" />
        <Typography variant="body2" color="text.secondary" mb={3}>Disabled by default. MemoryLens never identifies people by name through facial recognition.</Typography>
        <Button variant="contained" onClick={save}>Save preferences</Button>
      </CardContent></Card>
    </Box>
  );
}
