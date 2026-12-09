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



function normalizeCandidateDate(value) {

  if (!value) return null;

  const text = String(value).trim();

  let year, month, day;

  const months = [
    "jan", "feb", "mar", "apr",
    "may", "jun", "jul", "aug",
    "sep", "oct", "nov", "dec"
  ];

  let match = text.match(
    /^(\d{4})-(\d{2})-(\d{2})$/
  );

  if (match) {

    year = Number(match[1]);
    month = Number(match[2]);
    day = Number(match[3]);

  } else {

    match = text.match(
      /^(\d{1,2})[/-](\d{1,2})[/-](\d{4})$/
    );

    if (match) {

      const first = Number(match[1]);
      const second = Number(match[2]);

      // Do not guess ambiguous numeric dates.
      if (first <= 12 && second <= 12) {
        return null;
      }

      year = Number(match[3]);

      if (first > 12) {
        day = first;
        month = second;
      } else {
        month = first;
        day = second;
      }

    } else {

      match = text.match(
        /^(\d{1,2})\s+([a-z]+)\s+(\d{4})$/i
      );

      if (!match) return null;

      day = Number(match[1]);

      month = months.indexOf(
        match[2].slice(0, 3).toLowerCase()
      ) + 1;

      year = Number(match[3]);
    }
  }

  if (
    year < 1000 ||
    year > 9999 ||
    month < 1 ||
    month > 12 ||
    day < 1 ||
    day > 31
  ) {
    return null;
  }

  const date = new Date(
    Date.UTC(year, month - 1, day)
  );

  if (
    date.getUTCFullYear() !== year ||
    date.getUTCMonth() !== month - 1 ||
    date.getUTCDate() !== day
  ) {
    return null;
  }

  return date.toISOString().slice(0, 10);
}


function hasDateConflict(item) {

  const recorded = captureDate(item);

  const displayed = normalizeCandidateDate(
    candidateDate(item)
  );

  return Boolean(
    recorded &&
    candidateDate(item) &&
    (!displayed || recorded !== displayed) &&
    !dateReviewResolved(item)
  );
}



function dateReviewResolved(item) {

  const review = item.date_review;

  return Boolean(
    review &&
    ["accept", "keep", "custom", "unknown"]
      .includes(review.decision) &&
    review.recorded === captureDate(item) &&
    review.displayed === candidateDate(item) &&
    review.source === item.timestamp_source
  );
}


function DateReviewActions({
  albumId, item, onSaved
}) {

  const [busy, setBusy] = useState(false);
  const [custom, setCustom] = useState(false);
  const [date, setDate] = useState("");
  const [error, setError] = useState("");

  async function resolve(action) {

    if (busy) return;

    const prompts = {
      accept: "Confirm the displayed date is the actual capture date?",
      keep: "Keep the recorded date despite the displayed date discrepancy?",
      custom: "Confirm your selected date is the actual capture date?",
      unknown: "Remove the recorded capture date and mark it unknown?"
    };

    if (!window.confirm(prompts[action])) {
      return;
    }

    setBusy(true);
    setError("");

    try {

      const { data } = await api.patch(
        `/api/albums/${albumId}/media/${item.id}/date-review`,
        {
          action,
          confirmed: true,
          capture_date: date || null,
          expected_recorded: captureDate(item),
          expected_displayed: candidateDate(item)
        }
      );

      onSaved(data);

    } catch (err) {

      const detail = err?.response?.data?.detail;

      setError(
        typeof detail === "string"
          ? detail
          : "Date review failed"
      );

    } finally {

      setBusy(false);

    }
  }

  return (

    <Stack spacing={2} mt={2}>

      {error && (
        <Alert severity="error">{error}</Alert>
      )}

      <Stack
        direction="row"
        spacing={1}
        useFlexGap
        flexWrap="wrap"
      >

        <DateSaveButton
          variant="outlined"
          color="success"
          disabled={
            busy ||
            !normalizeCandidateDate(candidateDate(item))
          }
          onClick={() => resolve("accept")}
        >
          Accept extracted date
        </DateSaveButton>

        <DateSaveButton
          variant="outlined"
          disabled={busy || !captureDate(item)}
          onClick={() => resolve("keep")}
        >
          Keep recorded date
        </DateSaveButton>

        <DateSaveButton
          variant="outlined"
          disabled={busy}
          onClick={() => setCustom(!custom)}
        >
          Enter custom date
        </DateSaveButton>

        <DateSaveButton
          variant="outlined"
          color="warning"
          disabled={busy}
          onClick={() => resolve("unknown")}
        >
          Mark as unknown
        </DateSaveButton>

      </Stack>

      {custom && (

        <Stack
          direction={{ xs: "column", sm: "row" }}
          spacing={2}
        >

          <DateField
            type="date"
            label="Actual capture date"
            InputLabelProps={{ shrink: true }}
            value={date}
            disabled={busy}
            onChange={e => setDate(e.target.value)}
          />

          <DateSaveButton
            variant="contained"
            disabled={!date || busy}
            onClick={() => resolve("custom")}
          >
            Save custom date
          </DateSaveButton>

        </Stack>

      )}

    </Stack>

  );
}



function EventRefreshPanel({ albumId }) {

  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");

  async function refreshEvents() {

    if (busy) return;

    setBusy(true);
    setError("");
    setResult(null);

    try {

      const { data } = await api.post(
        `/api/albums/${albumId}/refresh-events`
      );

      setResult(data);

    } catch (err) {

      const detail = err?.response?.data?.detail;

      setError(
        typeof detail === "string"
          ? detail
          : "Event reconstruction failed"
      );

    } finally {
      setBusy(false);
    }
  }

  return (

    <Card sx={{ p: 3, mb: 3 }}>

      <Typography variant="h6" fontWeight={700} mb={2}>
        Event Reconstruction
      </Typography>

      <Typography color="text.secondary" mb={2}>
        Refresh event dates using recorded and reviewed evidence.
      </Typography>

      <DateSaveButton
        variant="contained"
        disabled={busy}
        onClick={refreshEvents}
      >
        {busy
          ? "Reconstructing..."
          : "Refresh Event Reconstruction"}
      </DateSaveButton>

      {error && (
        <Alert severity="error" sx={{ mt: 2 }}>
          {error}
        </Alert>
      )}

      {result && (

        <Stack spacing={2} mt={3}>

          <Alert severity="success">
            {result.updated_events} event(s) refreshed.
            Unassigned media: {result.unassigned_media}.
          </Alert>

          {result.events.map((event, index) => (

            <Card key={event.id} variant="outlined" sx={{ p: 2 }}>

              <Typography fontWeight={700}>
                Memory Event {index + 1}
              </Typography>

              <Typography mt={1}>
                Start: {event.start_date || "Unknown"}
              </Typography>

              <Typography>
                End: {event.end_date || "Unknown"}
              </Typography>

              <Typography color="text.secondary" mt={1}>
                Available dates: {event.usable_dates}
                {" / "}{event.media_count}
              </Typography>

              <Typography fontWeight={700} mt={2}>
                Date evidence: {event.date_evidence_score}%
              </Typography>

              <Box sx={{
                height: 8,
                bgcolor: "action.hover",
                borderRadius: 5,
                overflow: "hidden",
                my: 1
              }}>
                <Box sx={{
                  height: "100%",
                  width: `${event.date_evidence_score}%`,
                  bgcolor: "primary.main"
                }} />
              </Box>

              <Chip
                size="small"
                color={
                  event.uncertain_dates
                    ? "warning"
                    : "success"
                }
                label={
                  event.uncertain_dates
                    ? `${event.uncertain_dates} date(s) uncertain`
                    : "No unresolved date issues"
                }
              />

            </Card>

          ))}

          <Typography variant="caption" color="text.secondary">
            Date evidence measures metadata availability.
            It is not a calibrated probability of accuracy.
          </Typography>

        </Stack>

      )}

    </Card>

  );
}



function DateInferencePanel({ albumId }) {

  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");

  async function inferDates() {

    if (busy) return;

    setBusy(true);
    setError("");
    setResult(null);

    try {

      const { data } = await api.post(
        `/api/albums/${albumId}/suggest-dates`
      );

      setResult(data);

    } catch (err) {

      const detail = err?.response?.data?.detail;

      setError(
        typeof detail === "string"
          ? detail
          : "Date inference failed"
      );

    } finally {
      setBusy(false);
    }
  }

  return (

    <Card sx={{ p: 3, mb: 3 }}>

      <Typography variant="h6" fontWeight={700}>
        Intelligent Date Inference
      </Typography>

      <Typography color="text.secondary" my={2}>
        Discover possible dates using OCR and
        visually similar dated photographs.
      </Typography>

      <DateSaveButton
        variant="contained"
        disabled={busy}
        onClick={inferDates}
      >
        {busy
          ? "Analyzing..."
          : "Infer Missing Dates"}
      </DateSaveButton>

      {error && (
        <Alert severity="error" sx={{ mt: 2 }}>
          {error}
        </Alert>
      )}

      {result && (

        <Stack spacing={2} mt={3}>

          <Alert severity="info">
            {result.pending === 0
              ? "No missing image dates require inference."
              : `${result.pending} undated image(s) analyzed.`}
          </Alert>

          {result.suggestions.map(item => (

            <Card
              key={item.id}
              variant="outlined"
              sx={{ p: 2 }}
            >

              <Typography fontWeight={700}>
                {item.filename}
              </Typography>

              {item.conflict && (
                <Alert severity="warning" sx={{ mt: 2 }}>
                  Conflicting date evidence detected.
                </Alert>
              )}

              {item.candidates.length === 0 && (
                <Typography color="text.secondary" mt={2}>
                  Insufficient evidence. Date remains unknown.
                </Typography>
              )}

              {item.candidates.map((candidate, index) => (

                <Box key={index} sx={{ mt: 2 }}>

                  <Typography fontWeight={700}>
                    Suggested date: {candidate.date}
                  </Typography>

                  <Chip
                    label={candidate.source}
                    color="warning"
                    size="small"
                    sx={{ my: 1 }}
                  />

                  {candidate.reference && (
                    <Typography color="text.secondary">
                      Similar image: {candidate.reference}
                    </Typography>
                  )}

                  {candidate.similarity !== null && (
                    <Typography>
                      Visual hash similarity:
                      {" "}{candidate.similarity}%
                    </Typography>
                  )}

                </Box>

              ))}

            </Card>

          ))}

          <Typography variant="caption" color="text.secondary">
            Suggested dates are not verified capture dates.
            Use the date confirmation form after reviewing
            the evidence. No dates are automatically saved.
          </Typography>

        </Stack>

      )}

    </Card>

  );
}



function IntelligentClustering({ albumId }) {

  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");

  async function runClustering() {

    setBusy(true);
    setError("");
    setResult(null);

    try {

      const { data } = await api.post(
        `/api/albums/${albumId}/cluster-preview`
      );

      setResult(data);

    } catch (err) {

      const detail = err?.response?.data?.detail;

      setError(
        typeof detail === "string"
          ? detail
          : "Clustering failed"
      );

    } finally {
      setBusy(false);
    }
  }

  return (

    <Card sx={{ p: 3, mb: 3 }}>

      <Typography variant="h6" fontWeight={700}>
        Intelligent Event Clustering
      </Typography>

      <Typography color="text.secondary" my={2}>
        Group related memories using time,
        location and visual similarity.
      </Typography>

      <DateSaveButton
        variant="contained"
        disabled={busy}
        onClick={runClustering}
      >
        {busy ? "Clustering..." : "Analyze Event Groups"}
      </DateSaveButton>

      {error && (
        <Alert severity="error" sx={{ mt: 2 }}>
          {error}
        </Alert>
      )}

      {result && (

        <Stack spacing={2} mt={3}>

          <Alert severity="success">
            {result.total_media} memories grouped into
            {" "}{result.total_events} proposed events.
          </Alert>

          {result.events.map((event,index) => (

            <Card key={index} variant="outlined" sx={{ p: 2 }}>

              <Typography fontWeight={700}>
                Event {index + 1}
              </Typography>

              <Typography color="text.secondary" my={1}>
                {event.start_date || "Unknown date"}
                {" - "}
                {event.end_date || "Unknown date"}
              </Typography>

              <Chip
                label={`${event.media_count} memories`}
                size="small"
              />

              {event.members.map((name,i) => (
                <Typography key={i} mt={1}>
                  {name}
                </Typography>
              ))}

              <Typography mt={2}>
                Evidence consistency: {
                  event.consistency === null
                    ? "Not applicable - single memory"
                    : `${event.consistency}%`
                }
              </Typography>

              {event.requires_review && (
                <Chip
                  label="Needs review"
                  color="warning"
                  size="small"
                  sx={{ mt: 1 }}
                />
              )}

            </Card>

          ))}

          <Typography variant="caption" color="text.secondary">
            Proposed groups only. Existing events are unchanged.
            Consistency is not a calibrated accuracy score.
          </Typography>

        </Stack>

      )}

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



  const conflicts = media.filter(
    item => hasDateConflict(item)
  );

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
          ["Needs review", undated.filter(item => !dateReviewResolved(item)).length + conflicts.length]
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


      {conflicts.length > 0 && (

        <Card sx={{ p: 3, mb: 3 }}>

          <Alert severity="warning" sx={{ mb: 2 }}>

            {conflicts.length} date conflict(s) detected.
            Review the recorded and displayed dates.
            No dates have been automatically changed.

          </Alert>

          <Stack spacing={2}>

            {conflicts.map(item => (

              <Box
                key={item.id}
                sx={{
                  border: "1px solid",
                  borderColor: "divider",
                  borderRadius: 2,
                  p: 2
                }}
              >

                <Typography fontWeight={700}>
                  {item.filename}
                </Typography>

                <Typography mt={1}>
                  Recorded date: {captureDate(item)}
                </Typography>

                <Typography>
                  Displayed date: {candidateDate(item)}
                </Typography>

                <Chip
                  label="Date conflict - review required"
                  color="warning"
                  size="small"
                  sx={{ mt: 1 }}
                />

                <DateReviewActions
                  albumId={selected}
                  item={item}
                  onSaved={updated => {
                    setMedia(previous =>
                      previous.map(memory =>
                        String(memory.id) === updated.id
                          ? { ...memory, ...updated }
                          : memory
                      )
                    );
                  }}
                />



              </Box>

            ))}

          </Stack>

        </Card>

      )}


      {selected && !loading && (
        <EventRefreshPanel
          key={`event-refresh-${selected}`}
          albumId={selected}
        />
      )}


      {selected && !loading && (
        <DateInferencePanel
          key={`date-inference-${selected}`}
          albumId={selected}
        />
      )}


      {selected && !loading && (
        <IntelligentClustering
          key={`clustering-${selected}`}
          albumId={selected}
        />
      )}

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
          key={`date-correction-${selected}`}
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
              label={
                dateReviewResolved(item)
                  ? "Unknown date - reviewed"
                  : "Capture date unknown"
              }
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
