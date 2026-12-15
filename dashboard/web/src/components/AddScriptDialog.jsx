import { useState } from "react";
import {
  Alert, Button, Dialog, DialogActions, DialogContent, DialogTitle, TextField, Typography,
} from "@mui/material";
import { api } from "../api";

// Paste one script or a whole batch (JSON array). The API validates and adds all-or-nothing.
export default function AddScriptDialog({ open, onClose, onAdded }) {
  const [text, setText] = useState("");
  const [error, setError] = useState(null);
  const [problems, setProblems] = useState(null);
  const [saving, setSaving] = useState(false);

  const close = () => {
    setError(null);
    setProblems(null);
    onClose();
  };

  const submit = async () => {
    setError(null);
    setProblems(null);
    let parsed;
    try {
      parsed = JSON.parse(text);
    } catch (err) {
      setError(`That isn't valid JSON: ${err.message}`);
      return;
    }
    setSaving(true);
    try {
      const { added } = await api.addScripts(parsed);
      setText("");
      onAdded(added);
      close();
    } catch (err) {
      setError(err.message);
      setProblems(err.problems || null);
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={open} onClose={close} fullWidth maxWidth="md">
      <DialogTitle>Add scripts</DialogTitle>
      <DialogContent>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
          Paste the batch Claude gave you - one script object, or a list of them.
        </Typography>
        <TextField
          value={text}
          onChange={(e) => setText(e.target.value)}
          multiline
          minRows={14}
          maxRows={24}
          fullWidth
          placeholder='[ { "id": "py-generators-006", "title": "...", "hook": "...", "scenes": [ ... ] } ]'
          slotProps={{ input: { sx: { fontFamily: "Consolas, monospace", fontSize: 13 } } }}
        />
        {error && (
          <Alert severity="error" sx={{ mt: 2 }}>
            {error}
            {problems && (
              <ul style={{ margin: "8px 0 0", paddingLeft: 18 }}>
                {Object.entries(problems).map(([id, errs]) =>
                  errs.map((e) => <li key={id + e}><b>{id}</b>: {e}</li>)
                )}
              </ul>
            )}
          </Alert>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={close}>Cancel</Button>
        <Button variant="contained" onClick={submit} disabled={!text.trim() || saving}>
          {saving ? "Adding…" : "Add to queue"}
        </Button>
      </DialogActions>
    </Dialog>
  );
}
