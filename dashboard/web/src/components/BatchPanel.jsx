import { Alert, Box, Button, Chip, LinearProgress, Paper, Stack, Typography } from "@mui/material";
import PlaylistPlayIcon from "@mui/icons-material/PlaylistPlay";
import StopIcon from "@mui/icons-material/Stop";
import ReplayIcon from "@mui/icons-material/Replay";

const ITEM_COLOR = { waiting: "default", rendering: "primary", done: "success", failed: "error", interrupted: "warning" };

export function duration(seconds) {
  if (seconds == null) return "";
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  if (h) return `${h}h ${String(m).padStart(2, "0")}m`;
  if (m) return `${m}m ${String(Math.round(seconds % 60)).padStart(2, "0")}s`;
  return `${Math.round(seconds)}s`;
}

// Time left: seconds-per-spoken-word from the finished ones, times the words still to render.
function eta(items) {
  const done = items.filter((i) => i.state === "done" && i.seconds);
  if (!done.length) return null;
  const perWord = done.reduce((n, i) => n + i.seconds, 0) / Math.max(done.reduce((n, i) => n + i.words, 0), 1);
  const now = Date.now() / 1000;
  return items.reduce((left, i) => {
    if (i.state === "waiting") return left + i.words * perWord;
    if (i.state === "rendering") return left + Math.max(i.words * perWord - (now - i.started), 0);
    return left;
  }, 0);
}

/**
 * "Render all": the server renders one video after another in the background - close the browser,
 * leave the laptop, come back later. A failed video is marked and the next one starts.
 */
export default function BatchPanel({ format, batch, pendingCount, busy, onStart, onStop, onRetry }) {
  const mine = batch && batch.format === format && batch.items?.length ? batch : null;
  const running = batch && (batch.state === "running" || batch.state === "stopping");
  const otherRunning = running && batch.format !== format;
  const items = mine?.items || [];
  const count = (st) => items.filter((i) => i.state === st).length;
  const finished = count("done") + count("failed");
  const retryable = count("failed") + count("interrupted") + (mine && !running ? count("waiting") : 0);
  const left = running && mine ? eta(items) : null;
  const what = format === "long" ? "long video" : "Short";

  return (
    <Paper variant="outlined" sx={{ p: 2, mb: 3 }}>
      <Stack direction="row" alignItems="center" justifyContent="space-between" gap={2} flexWrap="wrap">
        <Box>
          <Typography variant="subtitle1" fontWeight={600}>Render all</Typography>
          <Typography variant="body2" color="text.secondary">
            {running && mine
              ? `${finished} of ${items.length} finished${count("failed") ? ` · ${count("failed")} failed` : ""}`
                + (left != null ? (left < 30 ? " · almost done" : ` · about ${duration(left)} left`) : " · estimating time left after the first one")
              : `${pendingCount} ${what}${pendingCount === 1 ? "" : "s"} without a video yet. They render one after another - you can close the browser.`}
          </Typography>
        </Box>
        <Stack direction="row" gap={1}>
          {running && mine ? (
            <Button variant="outlined" color="warning" startIcon={<StopIcon />} disabled={batch.state === "stopping"} onClick={onStop}>
              {batch.state === "stopping" ? "Stopping after this one…" : "Stop after current"}
            </Button>
          ) : (
            <>
              {retryable > 0 && (
                <Button variant="outlined" startIcon={<ReplayIcon />} disabled={busy || running} onClick={onRetry}>
                  Retry {retryable}
                </Button>
              )}
              <Button variant="contained" startIcon={<PlaylistPlayIcon />} disabled={busy || running || pendingCount === 0}
                onClick={() => onStart(format)}>
                Render all ({pendingCount})
              </Button>
            </>
          )}
        </Stack>
      </Stack>

      {otherRunning && (
        <Alert severity="info" sx={{ mt: 2 }}>A {batch.format === "long" ? "long-video" : "Shorts"} batch is running - one batch at a time.</Alert>
      )}
      {mine && batch.state === "interrupted" && (
        <Alert severity="warning" sx={{ mt: 2 }}>The last batch was cut off (the dashboard was closed or the laptop restarted). Retry picks up the rest.</Alert>
      )}

      {items.length > 0 && (
        <>
          {running && <LinearProgress variant="determinate" value={(finished / items.length) * 100} sx={{ mt: 2, height: 6, borderRadius: 3 }} />}
          <Stack sx={{ mt: 2 }} gap={0.75}>
            {items.map((i) => (
              <Stack key={i.id} direction="row" alignItems="center" gap={1.5}>
                <Chip size="small" label={i.state} color={ITEM_COLOR[i.state] || "default"} sx={{ minWidth: 92 }} />
                <Typography variant="body2" sx={{ flex: 1, minWidth: 0 }} noWrap title={i.error || i.title}>
                  {i.title}
                  {i.error ? <Typography component="span" variant="caption" color="error.main"> - {i.error}</Typography> : null}
                </Typography>
                <Typography variant="caption" color="text.secondary">{duration(i.seconds)}</Typography>
              </Stack>
            ))}
          </Stack>
        </>
      )}
    </Paper>
  );
}
