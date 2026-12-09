import React, { useEffect, useState } from "react";
import { Alert, Box, Button, Card, CardContent, Grid, LinearProgress, Stack, TextField, Typography } from "@mui/material";
import CloudUploadIcon from "@mui/icons-material/CloudUpload";
import AutoAwesomeIcon from "@mui/icons-material/AutoAwesome";
import PictureAsPdfIcon from "@mui/icons-material/PictureAsPdf";
import { useParams, useNavigate } from "react-router-dom";
import DeleteOutlineIcon from "@mui/icons-material/DeleteOutline";
import { api } from "../api/client";
import { openMemoryBook } from "../utils/memoryBook";
import MovieIcon from "@mui/icons-material/Movie";
import FolderOpenIcon from "@mui/icons-material/FolderOpen";

function MediaPreview({ item }) {
  const [src, setSrc] = useState("");
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let active = true;
    let objectUrl = "";

    setSrc("");
    setFailed(false);

    if (item.media_type !== "image") return;

    api.get(`/api/media/${item.id}/preview`, {
      responseType: "blob"
    })
      .then(({ data }) => {
        if (!active) return;

        objectUrl = URL.createObjectURL(data);
        setSrc(objectUrl);
      })
      .catch(() => {
        if (active) setFailed(true);
      });

    return () => {
      active = false;

      if (objectUrl) {
        URL.revokeObjectURL(objectUrl);
      }
    };
  }, [item.id, item.media_type]);

  return (
    <Box sx={{
      height: 160,
      bgcolor: "action.hover",
      borderRadius: 2,
      overflow: "hidden",
      display: "flex",
      alignItems: "center",
      justifyContent: "center"
    }}>
      {src ? (
        <Box
          component="img"
          src={src}
          alt={item.filename}
          sx={{
            width: "100%",
            height: "100%",
            objectFit: "cover"
          }}
        />
      ) : (
        <Typography variant="caption">
          {item.media_type !== "image"
            ? "Video file"
            : failed
              ? "Preview unavailable"
              : "Loading image..."}
        </Typography>
      )}
    </Box>
  );
}

export default function Album() {
  const { albumId } = useParams();
  const [album, setAlbum] = useState(null);
  const [albums, setAlbums] = useState([]);
  const [loadingAlbums, setLoadingAlbums] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [exporting, setExporting] = useState("");
  const [form, setForm] = useState({ title: "", description: "", style: "family_album", language: "en" });
  const [files, setFiles] = useState([]);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {

    let active = true;

    setLoadingAlbums(true);

    api.get("/api/albums")
      .then(({ data }) => {

        if (!active) return;

        if (!Array.isArray(data)) {
          throw new Error("Invalid album response");
        }

        setAlbums(data);

      })
      .catch(() => {
        if (active) setMessage("Could not load albums");
      })
      .finally(() => {
        if (active) setLoadingAlbums(false);
      });

    return () => { active = false; };

  }, [albumId]);

  useEffect(() => {

    let active = true;

    setAlbum(null);
    setFiles([]);

    if (!albumId) {
      setLoadingDetail(false);
      return;
    }

    setLoadingDetail(true);

    api.get(`/api/albums/${albumId}`)
      .then(({ data }) => {
        if (active) setAlbum(data);
      })
      .catch(() => {
        if (active) setMessage("Could not open album");
      })
      .finally(() => {
        if (active) setLoadingDetail(false);
      });

    return () => { active = false; };

  }, [albumId]);

  const create = async () => {
    setBusy(true);
    try {
      const { data } = await api.post("/api/albums", form);
      setAlbums(previous => [data, ...previous]);
      setForm(previous => ({
        ...previous,
        title: "",
        description: ""
      }));
      navigate(`/album/${data.id}`);
      setMessage(`Album "${data.title}" created`);
    } catch (exc) { setMessage(exc?.response?.data?.detail || "Could not create album"); }
    finally { setBusy(false); }
  };

  const upload = async () => {
  if (!album?.album?.id || !files.length) {
    setMessage("Select an album and media files");
    return;
  }

  setBusy(true);
  setMessage("");

  try {
    const body = new FormData();

    Array.from(files).forEach((file) => {
      body.append("files", file);
    });

    const { data } = await api.post(
      `/api/albums/${album.album.id}/media`,
      body
    );

    setFiles([]);

    setMessage(
      `${data.uploaded.length} file(s) uploaded successfully`
    );

    const refreshed = await api.get(
      `/api/albums/${album.album.id}`
    );

    setAlbum(refreshed.data);

  } catch (exc) {
    const status = exc.response?.status;
    const detail = exc.response?.data?.detail;

    const reason = typeof detail === "string"
      ? detail
      : detail
        ? JSON.stringify(detail)
        : exc.message || "Unknown upload error";

    console.error("Upload error:", status, reason);

    setMessage(
      `Upload failed (${status || "Network error"}): ${reason}`
    );

  } finally {
    setBusy(false);
  }
};

 

const process = async () => {
  const albumId = album?.album?.id;

  if (!albumId) {
    setMessage("Processing failed: Album ID missing");
    return;
  }

  if (busy) return;

  setBusy(true);
  setMessage("Reconstruction in progress...");

  try {
    const { data } = await api.post(
      `/api/albums/${albumId}/process`,
      null,
      { timeout: 600000 }
    );

    console.log("Reconstruction response:", data);

    const refreshed = await api.get(
      `/api/albums/${albumId}`
    );

    setAlbum(refreshed.data);

    setMessage(
      data?.message ||
      "Reconstruction request completed"
    );

  } catch (exc) {
    const status = exc?.response?.status;
    const detail = exc?.response?.data?.detail;

    console.error("Reconstruction error:", exc);

    if (exc.code === "ECONNABORTED") {
      setMessage(
        "Processing failed: Request timeout. " +
        "Check backend status before retrying."
      );
    } else {
      setMessage(
        `Processing failed (${status || "Network"}): ` +
        (
          typeof detail === "string"
            ? detail
            : detail
              ? JSON.stringify(detail)
              : exc.message
        )
      );
    }

  } finally {
    setBusy(false);
  }
};


  const deleteAlbum = async () => {
  if (!album?.album?.id || busy) return;

  const confirmed = window.confirm(
    `Delete "${album.album.title}" album?`
  );

  if (!confirmed) return;

  setBusy(true);

  try {
    await api.delete(`/api/albums/${album.album.id}`);

    setAlbum(null);
    setFiles([]);
    navigate("/dashboard");

  } catch (exc) {
    setMessage(
      exc?.response?.data?.detail ||
      "Could not delete album"
    );
  } finally {
    setBusy(false);
  }
};

  const downloadExport = async (
    format,
    selected = album?.album
  ) => {

    if (!selected?.id || busy || exporting) return;

    setBusy(true);
    setExporting(format);
    setMessage(`Preparing ${format.toUpperCase()} export...`);

    try {

      
      if (format === "pdf") {

        await openMemoryBook({
          albumId: selected.id,
          title: selected.title
        });

        setMessage(
          "Photo book opened. Select Save as PDF."
        );

        return;
      }

      const response = await api.post(
        `/api/albums/${selected.id}/export/${format}`,
        null,
        {
          responseType: "blob",
          timeout: 600000
        }
      );

      if (!(response.data instanceof Blob) ||
          !response.data.size) {
        throw new Error("Empty export file");
      }

      const expected = format === "pdf"
        ? "application/pdf"
        : "video/mp4";

      const contentType =
        response.headers?.["content-type"] ||
        response.data.type || "";

      if (!contentType.includes(expected)) {
        throw new Error("Unexpected export format");
      }

      const filename = (selected.title || "memory-album")
        .replace(/[<>:"/\\|?*]/g, "_");

      const url = URL.createObjectURL(response.data);
      const link = document.createElement("a");

      link.href = url;
      link.download = `${filename}.${format}`;

      document.body.appendChild(link);
      link.click();
      link.remove();

      setTimeout(() => URL.revokeObjectURL(url), 30000);

      setMessage(
        `${format.toUpperCase()} downloaded successfully`
      );

    } catch (exc) {

      let detail = exc?.response?.data?.detail;

      if (exc?.response?.data instanceof Blob) {

        try {
          const result = JSON.parse(
            await exc.response.data.text()
          );

          detail = result.detail;
        } catch {
          detail = null;
        }
      }

      setMessage(
        `${format.toUpperCase()} export failed: ` +
        (
          typeof detail === "string"
            ? detail
            : exc.message || "Unknown error"
        )
      );

    } finally {

      setBusy(false);
      setExporting("");

    }
  };

  const downloadPdf = () => downloadExport("pdf");
  const downloadMp4 = () => downloadExport("mp4");

  return (
    <Box>
      <Typography variant="h4" mb={3}>{albumId ? (album?.album?.title || "Memory album") : "My Memory Albums"}</Typography>
      {message && <Alert severity={message.includes("failed") || message.includes("Could") ? "warning" : "success"} sx={{ mb: 2 }}>{message}</Alert>}
      {albumId && album && (
        <Button
          disabled={busy}
          onClick={() => navigate("/album")}
          sx={{ mb: 2 }}
        >
          Back to albums
        </Button>
      )}

      {exporting && (
        <LinearProgress sx={{ mb: 2 }} />
      )}

      {!albumId ? (
        <>
        <Typography variant="h6" fontWeight={700} mb={2}>
          Create a memory album
        </Typography>

        <Card><CardContent><Grid container spacing={2}><Grid size={{ xs: 12, md: 5 }}><TextField fullWidth label="Album title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></Grid><Grid size={{ xs: 12, md: 7 }}><TextField fullWidth label="Description" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></Grid><Grid size={12}><Button variant="contained" disabled={busy || !form.title} onClick={create}>Create album</Button></Grid></Grid></CardContent></Card>

        <Typography variant="h5" fontWeight={800} mt={4} mb={2}>
          Your Albums ({albums.length})
        </Typography>

        {loadingAlbums && <LinearProgress sx={{ mb: 2 }} />}

        {!loadingAlbums && !albums.length && (
          <Alert severity="info">
            No albums available. Create an album to begin.
          </Alert>
        )}

        <Grid container spacing={3}>

          {albums.map(item => (

            <Grid
              key={item.id}
              size={{ xs: 12, sm: 6, lg: 4 }}
            >

              <Card sx={{
                p: 3,
                borderRadius: 3,
                height: "100%",
                transition: "0.2s",
                "&:hover": {
                  boxShadow: 5,
                  transform: "translateY(-3px)"
                }
              }}>

                <FolderOpenIcon sx={{
                  fontSize: 44,
                  color: "primary.main",
                  mb: 1
                }} />

                <Typography variant="h6" fontWeight={800}>
                  {item.title}
                </Typography>

                <Typography color="text.secondary" mb={1}>
                  {item.description || "Personal memory collection"}
                </Typography>

                <Typography variant="caption" color="text.secondary">
                  {item.created_at
                    ? new Date(item.created_at).toLocaleDateString()
                    : ""}
                </Typography>

                <Stack spacing={1} mt={3}>

                  <Button
                    variant="contained"
                    startIcon={<FolderOpenIcon />}
                    disabled={busy}
                    onClick={() => navigate(`/album/${item.id}`)}
                  >
                    Open Album
                  </Button>

                  <Button
                    variant="outlined"
                    startIcon={<PictureAsPdfIcon />}
                    disabled={busy}
                    onClick={() => downloadExport("pdf", item)}
                  >
                    Download PDF
                  </Button>

                  <Button
                    variant="outlined"
                    startIcon={<MovieIcon />}
                    disabled={busy}
                    onClick={() => downloadExport("mp4", item)}
                  >
                    Download MP4
                  </Button>

                </Stack>

              </Card>

            </Grid>

          ))}

        </Grid>
        </>

      ) : !album || album.album.id !== albumId ? (

        <Stack spacing={2}>

          {loadingDetail && <LinearProgress />}

          <Button onClick={() => navigate("/album")}>
            Back to albums
          </Button>

        </Stack>

      ) : (
        <Grid container spacing={2}>
          <Grid size={{ xs: 12, md: 7 }}>
            <Card sx={{ p: 2, border: "2px dashed", borderColor: "divider", textAlign: "center" }}><CloudUploadIcon sx={{ fontSize: 48, color: "secondary.main" }} /><Typography fontWeight={800}>Upload photos and videos</Typography><Button component="label" variant="outlined" sx={{ mt: 2 }}>Choose media<input hidden multiple accept=".jpg,.jpeg,.png,.heic,.webp,.gif,.mp4,.mov,.webm" type="file" onChange={(e) => setFiles(e.target.files)} /></Button>{files.length > 0 && <Typography mt={1} color="text.secondary">{files.length} selected</Typography>}<Box mt={2}><Button variant="contained" disabled={busy || !files.length} onClick={upload}>Upload selected</Button></Box></Card>
          </Grid>
          <Grid size={{ xs: 12, md: 5 }}>
            <Card><CardContent><Typography variant="h6" fontWeight={800} mb={1}>Processing</Typography><Typography color="text.secondary" mb={2}>{album.media.length} media items · {album.events.length} events</Typography>{busy && <LinearProgress sx={{ mb: 2 }} />}<Stack spacing={1}>
              
              
<Button
  variant="contained"
  startIcon={<AutoAwesomeIcon />}
  onClick={process}
  disabled={busy || !album?.media?.length}
  fullWidth
>
  {busy
    ? "Processing..."
    : "Run reconstruction"}
</Button>

              
              <Button
                variant="outlined"
                startIcon={<PictureAsPdfIcon />}
                onClick={downloadPdf}
                disabled={busy || !album.media.length}
              >
                Download PDF Memory Book
              </Button>

              <Button
                variant="outlined"
                startIcon={<MovieIcon />}
                onClick={downloadMp4}
                disabled={busy || !album.media.length}
              >
                Download MP4 Slideshow
              </Button></Stack></CardContent></Card>
          </Grid>
          <Button
            variant="outlined"
            color="error"
            startIcon={<DeleteOutlineIcon />}
            onClick={deleteAlbum}
            disabled={busy}
            >
            Delete album
          </Button>
          <Grid size={12}>
            <Typography variant="h6" mb={2}>Media Gallery</Typography>
            <Grid container spacing={2}>
              {album.media.map((item) => (
                <Grid size={{ xs: 6, sm: 4, md: 3, lg: 2 }} key={item.id}>
                  <Card sx={{
                    p: 1,
                    borderRadius: 3,
                    overflow: "hidden",
                    transition: "0.2s",
                    "&:hover": { transform: "translateY(-4px)", boxShadow: 4 }
                  }}>
                    <MediaPreview item={item} />
                    <Box sx={{ p: 1 }}>
                      <Typography variant="body2" fontWeight={600} noWrap title={item.filename}>
                        {item.filename}
                      </Typography>
                      <Typography variant="caption" color="text.secondary">
                        {item.confidence}% confidence
                      </Typography>

                        <Box sx={{ mt: 1 }}>

                <Typography variant="subtitle2" fontWeight={700}>
                  AI Image Analysis
                </Typography>

                <Typography
                  variant="body2"
                  sx={{ mt: 1, whiteSpace: "pre-wrap" }}
                >
                  {item.caption || "Not analyzed yet"}
                </Typography>

                

                <Typography variant="subtitle2" sx={{ mt: 2 }}>
                  Capture Date
                </Typography>

                <Typography variant="body2">
                  {item.original_timestamp
                    ? new Date(item.original_timestamp).toLocaleString()
                    : "Unknown"}
                </Typography>

                <Typography variant="subtitle2" sx={{ mt: 2 }}>
                  GPS Location
                </Typography>

                <Typography variant="body2">
                  {item.latitude != null && item.longitude != null
                    ? `${item.latitude}, ${item.longitude}`
                    : "Location unavailable"}
                </Typography>

                    </Box>

                    </Box>
                  </Card>
                </Grid>
              ))}
            </Grid>
          </Grid>
        </Grid>
      )}
    </Box>
  );
}

