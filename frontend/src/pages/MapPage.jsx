
import React, { useEffect, useState } from "react";

import {
  Alert, Box, Button, Card, Checkbox,
  Chip, FormControl, FormControlLabel,
  InputLabel, MenuItem, Select,
  Stack, TextField, Typography
} from "@mui/material";

import {
  MapContainer, TileLayer,
  CircleMarker, Popup, Polyline,
  useMap, useMapEvents
} from "react-leaflet";

import "leaflet/dist/leaflet.css";

import { api } from "../api/client";


function AutoZoom({ points }) {

  const map = useMap();

  useEffect(() => {

    if (!points.length) {
      map.setView([20, 0], 2);
      return;
    }

    if (points.length === 1) {

      map.setView([
        points[0].latitude,
        points[0].longitude
      ], 12);

    } else {

      map.fitBounds(
        points.map(p => [
          p.latitude,
          p.longitude
        ]),
        {
          padding: [50, 50],
          maxZoom: 13
        }
      );
    }

  }, [points, map]);

  return null;
}


function LocationPicker({ enabled, onPick }) {

  useMapEvents({

    click(event) {

      if (enabled) {

        const point = event.latlng.wrap();

        onPick(
          point.lat.toFixed(6),
          point.lng.toFixed(6)
        );
      }
    }
  });

  return null;
}


function validCoordinates(lat, lon) {

  return (
    String(lat ?? "").trim() !== "" &&
    String(lon ?? "").trim() !== "" &&
    Number.isFinite(Number(lat)) &&
    Number.isFinite(Number(lon)) &&
    Math.abs(Number(lat)) <= 90 &&
    Math.abs(Number(lon)) <= 180
  );
}



function PlaceSearch({ albumId, disabled, onSelect }) {

  const [query, setQuery] = useState("");
  const [results, setResults] = useState([]);
  const [selectedIndex, setSelectedIndex] = useState("");
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState("");

  async function searchPlace() {

    if (!query.trim() || searching || disabled) return;

    setSearching(true);
    setError("");
    setResults([]);
    setSelectedIndex("");
    onSelect("", "");

    try {

      const { data } = await api.post(
        `/api/albums/${albumId}/place-search`,
        { query: query.trim() }
      );

      const places = data.results || [];

      setResults(places);

      if (places.length === 0) {

        setError(
          "Place not found. Add the district, state or country."
        );

      } else if (places.length === 1) {

        setSelectedIndex("0");

        onSelect(
          String(places[0].latitude),
          String(places[0].longitude)
        );

      }

    } catch (err) {

      const detail = err?.response?.data?.detail;

      setError(
        typeof detail === "string"
          ? detail
          : "Location search failed."
      );

    } finally {
      setSearching(false);
    }
  }

  return (

    <Stack spacing={2}>

      <Stack
        direction={{ xs: "column", sm: "row" }}
        spacing={2}
      >

        <TextField
          fullWidth
          label="Location name"
          placeholder="Village, local area or public landmark"
          value={query}
          disabled={disabled || searching}
          onChange={e => {

            setQuery(e.target.value);
            setResults([]);
            setSelectedIndex("");
            setError("");
            onSelect("", "");

          }}
          onKeyDown={e => {

            if (e.key === "Enter") {
              e.preventDefault();
              searchPlace();
            }

          }}
        />

        <Button
          variant="contained"
          disabled={
            disabled ||
            searching ||
            query.trim().length < 2
          }
          onClick={searchPlace}
          sx={{ minWidth: 130 }}
        >

          {searching ? "Searching..." : "Search Place"}

        </Button>

      </Stack>

      {error && (
        <Alert severity="warning">
          {error}
        </Alert>
      )}

      {results.length > 0 && (

        <FormControl fullWidth>

          <InputLabel>Choose correct location</InputLabel>

          <Select
            label="Choose correct location"
            value={selectedIndex}
            disabled={disabled || searching}
            onChange={e => {

              const index = e.target.value;
              const place = results[Number(index)];

              setSelectedIndex(index);

              onSelect(
                String(place.latitude),
                String(place.longitude)
              );

            }}
          >

            {results.map((place, index) => (

              <MenuItem
                key={index}
                value={String(index)}
              >

                {place.name}

              </MenuItem>

            ))}

          </Select>

        </FormControl>

      )}

      {selectedIndex !== "" && results.length > 0 && (

        <Alert severity="info">

          Selected: {results[Number(selectedIndex)].name}.
          This may be an approximate place location.

        </Alert>

      )}

      <Typography variant="caption" color="text.secondary">
        Search public villages, areas, cities or landmarks.
        Do not enter private addresses.
        Location queries are sent to Photon or Open-Meteo.
        Data: GeoNames via Open-Meteo and OpenStreetMap contributors via
        {" "}
        <a href="https://photon.komoot.io/">
          Photon
        </a>.
      </Typography>

    </Stack>

  );
}


function FocusSelectedPlace({ latitude, longitude }) {

  const map = useMap();

  useEffect(() => {

    if (validCoordinates(latitude, longitude)) {

      map.setView([
        Number(latitude),
        Number(longitude)
      ], 11);

    }

  }, [latitude, longitude, map]);

  return null;
}



function normalizeMapDate(value) {

  if (!value) return null;

  const text = String(value).trim();

  let year, month, day;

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

      if (first <= 12 && second <= 12) {
        return null;
      }

      year = Number(match[3]);

      day = first > 12 ? first : second;
      month = first > 12 ? second : first;

    } else {

      match = text.match(
        /^(\d{1,2})\s+([a-z]+)\s+(\d{4})$/i
      );

      if (!match) return null;

      const months = [
        "january", "february", "march",
        "april", "may", "june",
        "july", "august", "september",
        "october", "november", "december"
      ];

      const name = match[2].toLowerCase();

      month = months.findIndex(m =>
        m === name || m.slice(0, 3) === name
      ) + 1;

      day = Number(match[1]);
      year = Number(match[3]);

    }
  }

  if (year < 1000 || year > 9999) return null;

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


function hasUsableJourneyDate(item) {

  const recorded = normalizeMapDate(
    item.capture_date
  );

  if (!recorded) return false;
  if (item.date_review_resolved) return true;

  if (!item.displayed_date) return true;

  const displayed = normalizeMapDate(
    item.displayed_date
  );

  return displayed === recorded;
}


export default function MapPage() {

  const [albums, setAlbums] = useState([]);
  const [selected, setSelected] = useState("");
  const [media, setMedia] = useState([]);

  const [mediaId, setMediaId] = useState("");
  const [latitude, setLatitude] = useState("");
  const [longitude, setLongitude] = useState("");

  const [allowed, setAllowed] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const [showConnections, setShowConnections] = useState(false);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {

    api.get("/api/albums")
      .then(({ data }) => {

        setAlbums(data);

        if (data.length) {
          setSelected(data[0].id);
        }

      })
      .catch(() => setError("Could not load albums"));

  }, []);


  useEffect(() => {

    if (!selected) return;

    let active = true;

    setAllowed(false);
    setMedia([]);
    setMediaId("");
    setLatitude("");
    setLongitude("");
    setConfirmed(false);
    setShowConnections(false);
    setError("");
    setMessage("");
    setLoading(true);

    api.get(`/api/albums/${selected}/journey-map`)
      .then(({ data }) => {

        if (!active) return;

        setMedia(data.media || []);
        setAllowed(true);

      })
      .catch(err => {

        if (!active) return;

        const detail = err?.response?.data?.detail;

        setError(
          typeof detail === "string"
            ? detail
            : "Could not load locations"
        );

      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => { active = false; };

  }, [selected]);


  const points = React.useMemo(
    () => media.filter(item =>
      validCoordinates(
        item.latitude,
        item.longitude
      )
    ),
    [media]
  );

  const candidates = media.filter(
    item => item.candidate_location
  );

  const selectedMemory = media.find(
    item => item.id === mediaId
  );

  const datedPoints = points
    .filter(hasUsableJourneyDate)
    .sort((a, b) =>
      a.capture_date.localeCompare(b.capture_date)
    );

  const datesUnique =
    new Set(datedPoints.map(p => p.capture_date)).size
    === datedPoints.length;

  const canConnect =
    points.length >= 2 &&
    datedPoints.length === points.length &&
    datesUnique;

  function pickLocation(lat, lon) {

    setLatitude(lat);
    setLongitude(lon);
    setConfirmed(false);
    setMessage("");
  }


  async function saveLocation() {

    if (
      !allowed ||
      !mediaId ||
      !confirmed ||
      busy ||
      !validCoordinates(latitude, longitude)
    ) return;

    setBusy(true);
    setError("");
    setMessage("");

    try {

      const { data } = await api.patch(
        `/api/albums/${selected}/journey-map/${mediaId}`,
        {
          latitude: Number(latitude),
          longitude: Number(longitude),
          confirmed: true
        }
      );

      setMedia(previous =>
        previous.map(item =>
          item.id === data.id ? data : item
        )
      );

      setConfirmed(false);
      setMessage("Location saved successfully.");

    } catch (err) {

      if (err?.response?.status === 403) {

        setAllowed(false);
        setMedia([]);

      }

      const detail = err?.response?.data?.detail;

      setError(
        typeof detail === "string"
          ? detail
          : "Location saving failed"
      );

    } finally {
      setBusy(false);
    }
  }


  return (

    <Box>

      <Typography variant="h4" fontWeight={800}>
        Journey Map
      </Typography>

      <Typography color="text.secondary" mb={3}>
        Explore the locations behind your memories.
      </Typography>

      <FormControl sx={{ minWidth: 260, mb: 3 }}>

        <InputLabel>Album</InputLabel>

        <Select
          value={selected}
          label="Album"
          disabled={busy}
          onChange={e => setSelected(e.target.value)}
        >
          {albums.map(album => (
            <MenuItem key={album.id} value={album.id}>
              {album.title}
            </MenuItem>
          ))}
        </Select>

      </FormControl>

      {error && (
        <Alert severity="warning" sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}

      {message && (
        <Alert severity="success" sx={{ mb: 2 }}>
          {message}
        </Alert>
      )}

      {loading && (
        <Alert severity="info">
          Loading locations...
        </Alert>
      )}

      {allowed && (

        <>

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
              ["Mapped memories", points.length],
              ["Locations unknown", media.length - points.length]
            ].map(([label, count]) => (

              <Card key={label} sx={{ p: 3 }}>

                <Typography color="text.secondary">
                  {label}
                </Typography>

                <Typography variant="h3" fontWeight={800}>
                  {count}
                </Typography>

              </Card>

            ))}

          </Box>

          {!points.length && (
            <Alert severity="info" sx={{ mb: 2 }}>
              No recorded or user-confirmed GPS locations.
              Select a memory to add its known location.
            </Alert>
          )}

          <Card sx={{ p: 3, mb: 3 }}>

            <Typography variant="h6" fontWeight={700} mb={2}>
              Confirm Memory Location
            </Typography>

            <Stack spacing={2}>

              <FormControl fullWidth>

                <InputLabel>Select memory</InputLabel>

                <Select
                  value={mediaId}
                  label="Select memory"
                  disabled={busy}
                  onChange={e => {

                    const id = e.target.value;

                    const item = media.find(
                      m => m.id === id
                    );

                    setMediaId(id);

                    pickLocation(
                      String(item?.latitude ?? ""),
                      String(item?.longitude ?? "")
                    );
                  }}
                >

                  {media.map(item => (
                    <MenuItem key={item.id} value={item.id}>
                      {item.filename}
                    </MenuItem>
                  ))}

                </Select>

              </FormControl>

              {selectedMemory?.candidate_location && (

                <Alert severity="warning">

                  Displayed location:
                  {" "}{selectedMemory.candidate_location}.

                  This is unverified image text.

                </Alert>

              )}


              <PlaceSearch
                key={`${selected}-${mediaId}`}
                albumId={selected}
                disabled={!mediaId || busy}
                onSelect={pickLocation}
              />

              <FormControlLabel
                control={
                  <Checkbox
                    checked={confirmed}
                    disabled={busy}
                    onChange={e =>
                      setConfirmed(e.target.checked)
                    }
                  />
                }
                label="I confirm this is the correct capture locality."
              />

              <Button
                variant="contained"
                disabled={
                  busy ||
                  !mediaId ||
                  !confirmed ||
                  !validCoordinates(latitude, longitude)
                }
                onClick={saveLocation}
              >
                {busy ? "Saving..." : "Save Location"}
              </Button>

            </Stack>

          </Card>

          <Box sx={{
            height: 500,
            borderRadius: 3,
            overflow: "hidden",
            mb: 2
          }}>

            <MapContainer
              key={selected}
              center={[20, 0]}
              zoom={2}
              minZoom={2}
              style={{ height: "100%", width: "100%" }}
            >

              <TileLayer
                attribution="&copy; OpenStreetMap contributors"
                url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
              />

              <AutoZoom points={points} />

              <FocusSelectedPlace
                latitude={latitude}
                longitude={longitude}
              />

              {points.map(point => (

                <CircleMarker
                  key={point.id}
                  center={[
                    point.latitude,
                    point.longitude
                  ]}
                  radius={9}
                  pathOptions={{
                    color: "#0d9488",
                    fillOpacity: 0.8
                  }}
                >

                  <Popup>

                    <strong>{point.filename}</strong>

                    <br />

                    {point.location_source === "user_confirmed"
                      ? "User-confirmed location"
                      : "EXIF recorded location"}

                    <br />

                    Date: {point.capture_date || "Unknown"}

                  </Popup>

                </CircleMarker>

              ))}

              {mediaId &&
                validCoordinates(latitude, longitude) && (

                <CircleMarker
                  center={[
                    Number(latitude),
                    Number(longitude)
                  ]}
                  radius={12}
                  pathOptions={{
                    color: "#f59e0b",
                    dashArray: "4 4"
                  }}
                >
                  <Popup>Selected location for review</Popup>
                </CircleMarker>

              )}

              {showConnections && canConnect && (

                <Polyline
                  positions={datedPoints.map(item => [
                    item.latitude,
                    item.longitude
                  ])}
                  pathOptions={{
                    color: "#2563eb",
                    dashArray: "6 8"
                  }}
                />

              )}

            </MapContainer>

          </Box>

          <FormControlLabel

            control={
              <Checkbox
                checked={showConnections && canConnect}
                disabled={!canConnect}
                onChange={e =>
                  setShowConnections(e.target.checked)
                }
              />
            }

            label="Show chronological connections"

          />

          <Typography
            variant="caption"
            color="text.secondary"
            display="block"
            mb={3}
          >

            Connections are straight lines, not actual
            travel routes. Ambiguous or missing dates
            prevent automatic connections.

          </Typography>


          <Card sx={{ p: 3, mb: 3 }}>

            <Typography variant="h6" fontWeight={700} mb={2}>
              Mapped Memories
            </Typography>

            {points.length === 0 && (
              <Typography color="text.secondary">
                No saved locations yet.
              </Typography>
            )}

            <Stack spacing={2}>

              {[...points].sort((a, b) =>
                (a.capture_date || "9999").localeCompare(
                  b.capture_date || "9999"
                )
              ).map((item, index) => (

                <Box
                  key={item.id}
                  sx={{
                    borderLeft: "3px solid #0d9488",
                    pl: 2,
                    py: 1
                  }}
                >

                  <Typography fontWeight={700}>
                    {index + 1}. {item.filename}
                  </Typography>

                  <Typography color="text.secondary">
                    Capture date: {
                      item.capture_date || "Unknown"
                    }
                  </Typography>

                  <Chip
                    size="small"
                    color={
                      hasUsableJourneyDate(item)
                        ? "success"
                        : "warning"
                    }
                    label={
                      hasUsableJourneyDate(item)
                        ? "Date available"
                        : "Date requires review"
                    }
                    sx={{ mt: 1, mr: 1 }}
                  />

                  <Chip
                    size="small"
                    label={
                      item.location_source === "user_confirmed"
                        ? "User-confirmed locality"
                        : "EXIF recorded location"
                    }
                    sx={{ mt: 1 }}
                  />

                </Box>

              ))}

            </Stack>

          </Card>

          <Card sx={{ p: 3 }}>

            <Typography variant="h6" fontWeight={700} mb={2}>
              Candidate Locations
            </Typography>

            {!candidates.length && (

              <Typography color="text.secondary">
                No structured OCR location candidates.
              </Typography>

            )}

            <Stack spacing={2}>

              {candidates.map(item => (

                <Box key={item.id}>

                  <Typography fontWeight={700}>
                    {item.filename}
                  </Typography>

                  <Typography>
                    {item.candidate_location}
                  </Typography>

                  <Chip
                    label="Unverified image text"
                    color="warning"
                    size="small"
                  />

                </Box>

              ))}

            </Stack>

          </Card>

        </>

      )}

    </Box>

  );
}
