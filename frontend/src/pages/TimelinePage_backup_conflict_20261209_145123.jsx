import { Button as DateSaveButton, TextField as DateField } from "@mui/material";

import React, { useEffect, useRef, useState } from "react";

import {
  Alert,
  Box,
  Card,
  Chip,
  FormControl,
  InputLabel,
  MenuItem,
  Select,
  Stack,
  Typography
} from "@mui/material";

import { DataSet, Timeline } from "vis-timeline/standalone";
import { api } from "../api/client";


function captureDate(item) {

  const trusted =
    item.timestamp_source === "verified_exif" ||
    item.timestamp_source === "user_confirmed";

  if (!trusted || !item.original_timestamp) {
    return null;
  }

  const value = String(item.original_timestamp);
  const date = value.slice(0, 10);

  if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) {
    return null;
  }

  const parsed = new Date(date + "T00:00:00");

  return Number.isNaN(parsed.getTime()) ? null : date;
}


function candidateDate(item) {

  const match = String(item.ocr_text || "").match(
    /^visible_date:\s*([^\r\n]+?)\s*\(unverified image text\)/im
  );

  return match ? match[1].trim() : null;
}



function DateCorrection({ albumId, media, onSaved }) {

  const [mediaId, setMediaId] = useState("");
  const [date, setDate] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [failed, setFailed] = useState(false);

  async function saveDate() {

    if (!mediaId || !date || busy) return;

    setBusy(true);
    setMessage("");
    setFailed(false);

    try {

      const { data } = await api.patch(
        `/api/albums/${albumId}/media/${mediaId}/capture-date`,
        { capture_date: date }
      );

      onSaved(data);
      setMessage("Capture date confirmed successfully.");

    } catch (error) {

      setFailed(true);
      setMessage(
        error?.response?.data?.detail ||
        "Could not save capture date"
      );

    } finally {
      setBusy(false);
    }
  }

  return (

    <Card sx={{ p: 3, mb: 3 }}>

      <Typography variant="h6" fontWeight={700}>
        Review and Confirm Capture Date
      </Typography>

      <Alert severity="info" sx={{ my: 2 }}>
        Only confirm a date if you know when the original
        photograph was captured. Screenshot dates and
        displayed dates may be different.
      </Alert>

      <Stack spacing={2}>

        <FormControl fullWidth>

          <InputLabel>Select memory</InputLabel>

          <Select
            label="Select memory"
            value={mediaId}
            disabled={busy}
            onChange={e => {
              const id = e.target.value;

              setMediaId(id);
              setMessage("");

              const item = media.find(m => m.id === id);
              setDate(item ? captureDate(item) || "" : "");
            }}
          >
            {media.map(item => (
              <MenuItem key={item.id} value={item.id}>
                {item.filename}
              </MenuItem>
            ))}
          </Select>

        </FormControl>

        <DateField
          type="date"
          label="Actual capture date"
          value={date}
          disabled={busy}
          onChange={e => setDate(e.target.value)}
          InputLabelProps={{ shrink: true }}
          fullWidth
        />

        <DateSaveButton
          variant="contained"
          disabled={!mediaId || !date || busy}
          onClick={saveDate}
        >
          {busy ? "Saving..." : "Confirm capture date"}
        </DateSaveButton>

        {message && (
          <Alert severity={failed ? "error" : "success"}>
            {message}
          </Alert>
        )}

      </Stack>

    </Card>

  );
}


export default function TimelinePage() {

  const target = useRef(null);

  const [albums, setAlbums] = useState([]);
  const [selected, setSelected] = useState("");
  const [media, setMedia] = useState([]);
  const [events, setEvents] = useState([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {

    let active = true;

    api.get("/api/albums")
      .then(({ data }) => {
        if (!active) return;

        setAlbums(data);

        if (data.length) {
          setSelected(data[0].id);
        }
      })
      .catch(() => {
        if (active) setError("Could not load albums");
      });

    return () => { active = false; };

  }, []);


  useEffect(() => {

    if (!selected) return;

    let active = true;

    setLoading(true);
    setError("");
    setMedia([]);
    setEvents([]);

    api.get(`/api/albums/${selected}`)
      .then(({ data }) => {

        if (!active) return;

        setMedia(data.media || []);
        setEvents(data.events || []);

      })
      .catch(() => {
        if (active) setError("Could not load memories");
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => { active = false; };

  }, [selected]);


  const dated = media
    .filter(item => captureDate(item))
    .sort((a, b) =>
      captureDate(a).localeCompare(captureDate(b))
    );

  const undated = media.filter(
    item => !captureDate(item)
  );

  const candidates = undated.filter(
    item => candidateDate(item)
  );

  const unknown = undated.filter(
    item => !candidateDate(item)
  );


  useEffect(() => {

    if (!target.current || !dated.length) return;

    const items = new DataSet(
      dated.map(item => {

        const content = document.createElement("span");

        const event = events.find(
          event => event.id === item.event_id
        );

        content.textContent =
          captureDate(item) + " | " + item.filename;

        return {
          id: item.id,
          content,
          start: new Date(
            captureDate(item) + "T00:00:00"
          )
        };

      })
    );

    const timeline = new Timeline(
      target.current,
      items,
      {
        stack: true,
        zoomable: true,
        moveable: true,
        showCurrentTime: false,
        zoomMin: 86400000,
        zoomMax: 86400000 * 365 * 500
      }
    );

    timeline.fit({ animation: false });

    return () => timeline.destroy();

  }, [media, events]);


  return (

    <Box>

      <Typography variant="h4" fontWeight={800} mb={1}>
        Memory Timeline
      </Typography>

      <Typography color="text.secondary" mb={3}>
        Explore dated memories and review uncertain dates.
      </Typography>

      {error && (
        <Alert severity="error" sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}

      <FormControl sx={{ minWidth: 260, mb: 3 }}>

        <InputLabel>Album</InputLabel>

        <Select
          value={selected}
          label="Album"
          onChange={e => setSelected(e.target.value)}
        >

          {albums.map(album => (
            <MenuItem key={album.id} value={album.id}>
              {album.title}
            </MenuItem>
          ))}

        </Select>

      </FormControl>

      {loading && (
        <Alert severity="info" sx={{ mb: 2 }}>
          Loading memories...
        </Alert>
      )}

      <Box sx={{
        display: "grid",
        gridTemplateColumns: {
          xs: "1fr",
          md: "repeat(3, 1fr)"
        },
        gap: 2,
        mb: 3
      }}>

        {[
          ["Total memories", media.length],
          ["Known capture dates", dated.length],
          ["Needs review", undated.length]
        ].map(([label, value]) => (

          <Card key={label} sx={{ p: 3 }}>

            <Typography color="text.secondary">
              {label}
            </Typography>

            <Typography variant="h3" fontWeight={700}>
              {value}
            </Typography>

          </Card>

        ))}

      </Box>

      <Typography variant="h6" mb={2}>
        Chronological timeline
      </Typography>

      {dated.length > 0 ? (

        <Card sx={{ p: 2, mb: 3 }}>
          <div ref={target} style={{ height: 350 }} />
        </Card>

      ) : (

        <Alert severity="info" sx={{ mb: 3 }}>
          No confirmed capture dates available.
          Undated memories are not assigned today's date.
        </Alert>

      )}



      {dated.length > 0 && (
        <Card sx={{ p: 3, mb: 3 }}>

          <Typography variant="h6" fontWeight={700} mb={2}>
            Chronological Memory List
          </Typography>

          <Stack spacing={2}>

            {dated.map((item, index) => (

              <Box
                key={item.id}
                sx={{
                  borderLeft: "3px solid #0d9488",
                  pl: 2,
                  py: 1
                }}
              >

                <Typography fontWeight={700}>
                  {index + 1}. {captureDate(item)}
                </Typography>

                <Typography color="text.secondary">
                  {item.filename}
                </Typography>

                <Typography
                  sx={{ whiteSpace: "pre-line", mt: 1 }}
                >
                  {item.caption || "Description unavailable"}
                </Typography>

                <Chip
                  size="small"
                  color="success"
                  label={
                    item.timestamp_source === "user_confirmed"
                      ? "User-confirmed date"
                      : "EXIF recorded date"
                  }
                  sx={{ mt: 1 }}
                />

              </Box>

            ))}

          </Stack>

        </Card>
      )}

      {selected && !loading && media.length > 0 && (
        <DateCorrection
          key={selected}
          albumId={selected}
          media={media}
          onSaved={updated => {
            setMedia(previous =>
              previous.map(item =>
                item.id === updated.id
                  ? { ...item, ...updated }
                  : item
              )
            );
          }}
        />
      )}

      <Typography variant="h6" mb={2}>
        Candidate dates
      </Typography>

      <Stack spacing={2} mb={4}>

        {candidates.length === 0 && (
          <Typography color="text.secondary">
            No extracted date candidates.
          </Typography>
        )}

        {candidates.map(item => (

          <Card key={item.id} sx={{ p: 2 }}>

            <Typography fontWeight={700}>
              {item.filename}
            </Typography>

            <Typography mt={1}>
              Displayed date: {candidateDate(item)}
            </Typography>

            <Chip
              label="Unverified date"
              color="warning"
              size="small"
              sx={{ mt: 1 }}
            />

          </Card>

        ))}

      </Stack>

      <Typography variant="h6" mb={2}>
        Undated memories
      </Typography>

      <Stack spacing={2}>

        {unknown.length === 0 && (
          <Typography color="text.secondary">
            No additional undated memories.
          </Typography>
        )}

        {unknown.map(item => (

          <Card key={item.id} sx={{ p: 2 }}>

            <Typography fontWeight={700}>
              {item.filename}
            </Typography>

            <Chip
              label="Capture date unknown"
              size="small"
              sx={{ mt: 1 }}
            />

            <Typography color="text.secondary" mt={1}>
              Metadata confidence: Not assessed
            </Typography>

          </Card>

        ))}

      </Stack>

    </Box>

  );

}
