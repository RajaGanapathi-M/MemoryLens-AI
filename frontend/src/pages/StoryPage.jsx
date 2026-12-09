
import React, { useEffect, useState } from "react";

import {
  Alert,
  Box,
  Button,
  Card,
  Chip,
  CircularProgress,
  Divider,
  FormControl,
  InputLabel,
  MenuItem,
  Select,
  Stack,
  Tab,
  Tabs,
  TextField,
  Typography
} from "@mui/material";

import { api } from "../api/client";
import { openMemoryBook } from "../utils/memoryBook";

const STYLES = [
  "Diary",
  "Travel Journal",
  "Family Album",
  "Festival Recap"
];

const TITLES = {
  "Diary": "Moments to Remember",
  "Travel Journal": "Scenes Along the Way",
  "Family Album": "A Collection of Memories",
  "Festival Recap": "Captured Moments"
};

export default function StoryPage() {

  const [albums, setAlbums] = useState([]);
  const [albumId, setAlbumId] = useState("");
  const [style, setStyle] = useState("Family Album");

  const [language, setLanguage] = useState(0);
  const [english, setEnglish] = useState("");
  const [tamil, setTamil] = useState("");

  const [busy, setBusy] = useState(false);
  const [backgroundMusic, setBackgroundMusic] = useState(true);

  const [editing, setEditing] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [info, setInfo] = useState(null);

  useEffect(() => {

    let active = true;

    api.get("/api/albums")
      .then(({ data }) => {

        if (!active) return;

        setAlbums(data);

        if (data.length) {
          setAlbumId(data[0].id);
        }

      })
      .catch(() => {
        if (active) setError("Could not load albums");
      });

    return () => { active = false; };

  }, []);

  const currentStory = language === 0
    ? english
    : tamil;

  // MemoryLens album-wise story drafts

  const [draftOwner, setDraftOwner] = useState("");
  const [draftReady, setDraftReady] = useState(false);
  const [draftKey, setDraftKey] = useState("");

  function readDraft(key) {
    try {
      return JSON.parse(
        sessionStorage.getItem(key) || "null"
      );
    } catch {
      return null;
    }
  }

  function writeDraft(key, value) {
    try {
      sessionStorage.setItem(
        key,
        JSON.stringify(value)
      );
    } catch {
      console.warn("Story draft storage unavailable");
    }
  }

  // Scope drafts to the authenticated account.

  useEffect(() => {

    let active = true;

    api.get("/api/auth/me")
      .then(({ data }) => {

        if (active && data?.id) {
          setDraftOwner(String(data.id));
        }

      })
      .catch(() => {
        console.warn("Story draft identity unavailable");
      });

    return () => {
      active = false;
    };

  }, []);

  // Restore previously selected album.

  useEffect(() => {

    if (
      !draftOwner ||
      !albums.length ||
      draftReady
    ) {
      return;
    }

    const lastAlbum = readDraft(
      `memorylens:last-album:${draftOwner}`
    );

    if (
      lastAlbum &&
      albums.some(item => item.id === lastAlbum)
    ) {
      setAlbumId(lastAlbum);
    }

    setDraftReady(true);

  }, [draftOwner, albums, draftReady]);

  // Restore the selected album's saved story.

  useEffect(() => {

    if (
      !draftReady ||
      !draftOwner ||
      !albumId ||
      !albums.some(item => item.id === albumId)
    ) {
      return;
    }

    const key =
      `memorylens:story:v1:${draftOwner}:${albumId}`;

    const saved = readDraft(key);

    if (saved) {

      setEnglish(saved.english || "");
      setTamil(saved.tamil || "");

      if (saved.style) {
        setStyle(saved.style);
      }

      setInfo(saved.info || null);

      setLanguage(
        saved.language === 1 ? 1 : 0
      );

      setBackgroundMusic(
        saved.backgroundMusic !== false
      );

      setEditing(false);

    } else if (draftKey) {

      setEnglish("");
      setTamil("");
      setInfo(null);
      setEditing(false);

    }

    writeDraft(
      `memorylens:last-album:${draftOwner}`,
      albumId
    );

    setDraftKey(key);

  }, [draftOwner, albumId, draftReady, albums]);

  // Automatically save generated and edited text.

  useEffect(() => {

    const key =
      `memorylens:story:v1:${draftOwner}:${albumId}`;

    if (
      !draftReady ||
      !draftOwner ||
      !albumId ||
      draftKey !== key
    ) {
      return;
    }

    if (!english.trim() && !tamil.trim()) {
      return;
    }

    writeDraft(key, {
      english,
      tamil,
      style,
      language,
      info,
      backgroundMusic,
      savedAt: new Date().toISOString()
    });

  }, [
    draftOwner,
    draftReady,
    draftKey,
    albumId,
    english,
    tamil,
    style,
    language,
    info,
    backgroundMusic
  ]);



  function clearStory() {

    setEnglish("");
    setTamil("");
    setInfo(null);
    setEditing(false);
    setError("");
    setMessage("");

  }

  async function generateStory() {

    if (!albumId || busy) return;

    setBusy(true);
    setError("");
    setMessage("");
    setEditing(false);

    try {

      const { data } = await api.post(
        `/api/albums/${albumId}/story`,
        null,
        {
          params: {
            style_override: style
          }
        }
      );

      if (!data.story_english?.trim()) {
        throw new Error("Empty story response");
      }

      setEnglish(data.story_english);
      setTamil(data.story_tamil || "");
      setInfo(data);
      setLanguage(0);

    } catch (err) {

      const detail = err?.response?.data?.detail;

      setError(
        typeof detail === "string"
          ? detail
          : "Story generation failed. Please try again."
      );

    } finally {

      setBusy(false);

    }
  }

  async function copyStory() {

    try {

      await navigator.clipboard.writeText(currentStory);

      setMessage("Story copied successfully.");

    } catch {

      setError("Clipboard access unavailable.");

    }
  }


  async function downloadStoryPdf() {

    if (!albumId || !english || busy) return;

    setBusy(true);
    setError("");
    setMessage("");

    try {

      const selected = albums.find(
        item => item.id === albumId
      );

      await openMemoryBook({
        albumId,
        title: selected?.title || "Memory Story",
        storyTitle: TITLES[style],
        english,
        tamil
      });

      setMessage(
        "Story book opened. Select Save as PDF."
      );

    } catch (exc) {

      setError(
        exc.message || "PDF export failed"
      );

    } finally {

      setBusy(false);

    }
  }


  async function downloadNarration(format) {

    if (!albumId || !currentStory.trim() || busy) return;

    const consent = window.confirm(
      "The selected story text will be sent to an " +
      "online Google Translate speech service. Continue?"
    );

    if (!consent) return;

    setBusy(true);
    setError("");
    setMessage("");

    try {

      const response = await api.post(
        `/api/albums/${albumId}/story/export`,
        {
          text: currentStory,
          language: language === 0 ? "en" : "ta",
          format,
          consent: true,
          background_music: backgroundMusic
        },
        {
          responseType: "blob",
          timeout: 600000
        }
      );

      const expected = format === "mp3"
        ? "audio/mpeg" : "video/mp4";

      if (
        !response.data?.size ||
        !(response.headers["content-type"] || "")
          .includes(expected)
      ) {
        throw new Error("Invalid export response");
      }

      const url = URL.createObjectURL(response.data);
      const link = document.createElement("a");

      link.href = url;
      link.download =
        `memory-story-${language === 0 ? "en" : "ta"}.${format}`;

      document.body.appendChild(link);
      link.click();
      link.remove();

      setTimeout(
        () => URL.revokeObjectURL(url),
        30000
      );

      setMessage(
        `${format.toUpperCase()} story downloaded`
      );

    } catch (exc) {

      let reason = exc.message;

      if (exc.response?.data instanceof Blob) {

        try {

          const body = JSON.parse(
            await exc.response.data.text()
          );

          if (typeof body.detail === "string") {
            reason = body.detail;
          }

        } catch {}
      }

      setError("Export failed: " + reason);

    } finally {
      setBusy(false);
    }
  }

  function downloadStory() {

    const blob = new Blob(
      [currentStory],
      { type: "text/plain;charset=utf-8" }
    );

    const url = URL.createObjectURL(blob);

    const link = document.createElement("a");

    link.href = url;

    link.download = language === 0
      ? "memory-story-english.txt"
      : "memory-story-tamil.txt";

    document.body.appendChild(link);

    link.click();
    link.remove();

    setTimeout(() => URL.revokeObjectURL(url), 1000);

  }

  return (

    <Box sx={{ maxWidth: 1200, mx: "auto" }}>

      <Typography variant="h4" fontWeight={800}>
        Story Studio
      </Typography>

      <Typography color="text.secondary" mb={3}>
        Turn your photographs into meaningful memories.
      </Typography>

      {error && (
        <Alert severity="error" sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}

      {message && (
        <Alert severity="success" sx={{ mb: 2 }}>
          {message}
        </Alert>
      )}

      <Card sx={{ p: 3, mb: 3, borderRadius: 3 }}>

        <Stack
          direction={{ xs: "column", md: "row" }}
          spacing={2}
        >

          <FormControl fullWidth>

            <InputLabel>Album</InputLabel>

            <Select
              value={albumId}
              label="Album"
              disabled={busy}
              onChange={e => {
                setAlbumId(e.target.value);
                clearStory();
              }}
            >

              {albums.map(album => (
                <MenuItem key={album.id} value={album.id}>
                  {album.title}
                </MenuItem>
              ))}

            </Select>

          </FormControl>

          <FormControl fullWidth>

            <InputLabel>Story style</InputLabel>

            <Select
              value={style}
              label="Story style"
              disabled={busy}
              onChange={e => {
                setStyle(e.target.value);
                clearStory();
              }}
            >

              {STYLES.map(value => (
                <MenuItem key={value} value={value}>
                  {value}
                </MenuItem>
              ))}

            </Select>

          </FormControl>

          <Button
            variant="contained"
            disabled={!albumId || busy}
            onClick={generateStory}
            sx={{
              minWidth: 210,
              borderRadius: 2,
              textTransform: "none"
            }}
          >

            {busy
              ? <CircularProgress size={22} color="inherit" />
              : "Generate Memory Story"}

          </Button>

        </Stack>

      </Card>

      {busy && (

        <Alert severity="info" sx={{ mb: 3 }}>
          Creating your bilingual memory story...
        </Alert>

      )}

      {!english && !busy && (

        <Card sx={{ p: 6, textAlign: "center" }}>

          <Typography variant="h5" fontWeight={700}>
            Your memories, your story
          </Typography>

          <Typography color="text.secondary" mt={2}>
            Choose an album and story style to begin.
          </Typography>

        </Card>

      )}

      {english && (

        <Card sx={{ p: { xs: 2, md: 4 }, borderRadius: 3 }}>

          <Stack
            direction="row"
            justifyContent="space-between"
            alignItems="center"
            flexWrap="wrap"
            gap={1}
          >

            <Typography variant="h5" fontWeight={800}>
              {TITLES[style]}
            </Typography>

            {info && (
              <Chip
                label={
                  `${info.included_media_count ?? "?"}/` +
                  `${info.total_media_count ?? "?"} memories`
                }
                size="small"
              />
            )}

          </Stack>

          <Typography color="text.secondary" mt={1} mb={2}>
            {style} | AI-assisted memory narrative
          </Typography>

          <Tabs
            value={language}
            onChange={(_, value) => setLanguage(value)}
          >
            <Tab label="English" />
            <Tab label="தமிழ்" />
          </Tabs>

          <Divider />

          <Box sx={{ py: 4, minHeight: 220 }}>

            {editing ? (

              <TextField
                multiline
                fullWidth
                minRows={8}
                value={currentStory}
                onChange={e => {

                  if (language === 0) {
                    setEnglish(e.target.value);
                  } else {
                    setTamil(e.target.value);
                  }

                }}
              />

            ) : (

              <Typography
                sx={{
                  fontSize: "1.05rem",
                  lineHeight: 2,
                  whiteSpace: "pre-wrap",
                  overflowWrap: "anywhere"
                }}
              >
                {currentStory || "Translation unavailable"}
              </Typography>

            )}

          </Box>

          <Divider sx={{ mb: 2 }} />

          <Stack
            direction="row"
            spacing={1}
            useFlexGap
            flexWrap="wrap"
          >

            <Button
              variant="outlined"
              disabled={busy}
              onClick={() => setEditing(!editing)}
            >
              {editing ? "Done editing" : "Edit story"}
            </Button>

            <Button
              variant="outlined"
              disabled={!currentStory}
              onClick={copyStory}
            >
              Copy story
            </Button>

            <Button
              variant="outlined"
              disabled={!currentStory}
              onClick={downloadStory}
            >
              Download TXT
            </Button>

            <Button
              variant="contained"
              disabled={busy || !english}
              onClick={downloadStoryPdf}
            >
              Download Story PDF
            </Button>

            <Button
              variant={backgroundMusic ? "contained" : "outlined"}
              color="secondary"
              disabled={busy}
              aria-pressed={backgroundMusic}
              onClick={() => setBackgroundMusic(value => !value)}
            >
              {backgroundMusic
                ? "Background Music: ON"
                : "Background Music: OFF"}
            </Button>

            <Button
              variant="outlined"
              disabled={busy || !currentStory.trim()}
              onClick={() => downloadNarration("mp3")}
            >
              Download Story Audio (MP3)
            </Button>

            <Button
              variant="contained"
              disabled={busy || !currentStory.trim()}
              onClick={() => downloadNarration("mp4")}
            >
              Download Story Video (MP4)
            </Button>



          </Stack>

          <Typography
            variant="caption"
            color="text.secondary"
            display="block"
            mt={2}
          >
            Review AI descriptions and dates before sharing.
            Edits remain in this page until downloaded or copied.
          </Typography>

        </Card>

      )}

    </Box>

  );

}
