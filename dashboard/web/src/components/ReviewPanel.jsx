import { useEffect, useState } from "react";
import {
  Box, Button, Checkbox, Divider, FormControlLabel, IconButton, Paper, Stack, TextField, Tooltip, Typography,
} from "@mui/material";
import ContentCopyIcon from "@mui/icons-material/ContentCopy";
import CheckCircleIcon from "@mui/icons-material/CheckCircle";
import { api } from "../api";

function CopyField({ label, value, multiline, notify }) {
  const copy = async () => {
    await navigator.clipboard.writeText(value);
    notify(`${label} copied`);
  };
  return (
    <Stack direction="row" alignItems="flex-start" gap={1}>
      <TextField label={label} value={value} fullWidth size="small" multiline={multiline}
        maxRows={multiline ? 8 : 1} slotProps={{ input: { readOnly: true } }} />
      <Tooltip title={`Copy ${label.toLowerCase()}`}>
        <IconButton onClick={copy} sx={{ mt: 0.5 }}><ContentCopyIcon fontSize="small" /></IconButton>
      </Tooltip>
    </Stack>
  );
}

// Review step: watch the video, copy the metadata into YouTube Studio, tick the checklist, mark published.
export default function ReviewPanel({ script, onPublish, notify }) {
  const [meta, setMeta] = useState(null);
  const [ticked, setTicked] = useState({});

  useEffect(() => {
    setMeta(null);
    setTicked({});
    if (script) api.metadata(script.id).then(setMeta).catch(() => setMeta(null));
  }, [script?.id]);

  if (!script) {
    return (
      <Paper variant="outlined" sx={{ p: 4, textAlign: "center" }}>
        <Typography color="text.secondary">Select a script to review it.</Typography>
      </Paper>
    );
  }

  const checklist = meta?.checklist || [];
  const allTicked = checklist.length > 0 && checklist.every((_, i) => ticked[i]);
  const published = script.status === "published";

  return (
    <Paper variant="outlined" sx={{ p: 2, minWidth: 0 }}>
      <Typography variant="subtitle1" fontWeight={600}>{script.title}</Typography>
      <Typography variant="caption" color="text.secondary">{script.id}</Typography>

      <Box sx={{ my: 2, display: "flex", justifyContent: "center", bgcolor: "#000", borderRadius: 2, overflow: "hidden" }}>
        {script.video_version ? (
          <video
            key={script.video_version}
            src={api.videoUrl(script.id, script.video_version)}
            controls
            style={script.format === "long" ? { width: "100%", aspectRatio: "16 / 9" } : { width: "100%", maxWidth: 300, aspectRatio: "9 / 16" }}
          />
        ) : (
          <Box sx={{ py: 8, px: 2, color: "text.secondary", textAlign: "center" }}>
            Not rendered yet - click Render in the queue.
          </Box>
        )}
      </Box>

      {meta && (
        <Stack gap={2}>
          <CopyField label="Title" value={meta.title} notify={notify} />
          <CopyField label="Description" value={meta.description} multiline notify={notify} />
          <CopyField label="Tags" value={meta.tags} notify={notify} />
          <Divider />
          <Box>
            <Typography variant="body2" fontWeight={600} sx={{ mb: 0.5 }}>Before publishing</Typography>
            {checklist.map((item, i) => (
              <FormControlLabel
                key={item}
                sx={{ display: "flex", alignItems: "flex-start", mb: 0.5 }}
                control={<Checkbox size="small" checked={!!ticked[i]} disabled={published}
                  onChange={(e) => setTicked({ ...ticked, [i]: e.target.checked })} sx={{ pt: 0.25 }} />}
                label={<Typography variant="body2">{item}</Typography>}
              />
            ))}
          </Box>
          <Button
            variant="contained"
            color="success"
            startIcon={<CheckCircleIcon />}
            disabled={published || !allTicked || !script.video_version}
            onClick={() => onPublish(script.id)}
          >
            {published ? "Published" : "Mark as published"}
          </Button>
        </Stack>
      )}
    </Paper>
  );
}
