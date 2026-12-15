import { useCallback, useEffect, useRef, useState } from "react";
import { Alert, AppBar, Box, Button, Snackbar, Stack, Tab, Tabs, Toolbar, Typography } from "@mui/material";
import AddIcon from "@mui/icons-material/Add";
import DarkModeIcon from "@mui/icons-material/DarkMode";
import { api } from "./api";
import QueueTable from "./components/QueueTable";
import LongTable from "./components/LongTable";
import ReviewPanel from "./components/ReviewPanel";
import RenderProgress from "./components/RenderProgress";
import BatchPanel from "./components/BatchPanel";
import AddScriptDialog from "./components/AddScriptDialog";

const readTab = () => {
  try { return localStorage.getItem("devshorts-tab") || "short"; } catch { return "short"; }
};

export default function App() {
  const [tab, setTab] = useState(readTab);
  const [scripts, setScripts] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [job, setJob] = useState(null);
  const [batch, setBatch] = useState(null);
  const [addOpen, setAddOpen] = useState(false);
  const [toast, setToast] = useState(null);
  const lastJob = useRef(null);
  const lastBatchState = useRef(null);   // "Batch finished" only on the change from running -> finished

  const notify = (message, severity = "success") => setToast({ message, severity });

  const changeTab = (_, value) => {
    setTab(value);
    setSelectedId(null);
    try { localStorage.setItem("devshorts-tab", value); } catch { /* private mode etc. */ }
  };

  const refresh = useCallback(async () => {
    try {
      setScripts(await api.listScripts());
    } catch (err) {
      notify(`Can't reach the API - is "python -m dashboard.api" running? (${err.message})`, "error");
    }
  }, []);

  const poll = useCallback(async () => {
    try {
      const [j, b] = await Promise.all([api.renderStatus(), api.batch()]);
      setJob(j);
      setBatch(b);
      if (lastBatchState.current === null) lastBatchState.current = b.state;
      return { j, b };
    } catch {
      return {};
    }
  }, []);

  useEffect(() => {
    refresh();
    poll();
  }, [refresh, poll]);

  // While anything renders (one video or a batch), poll every 1.5 s. Each time a video finishes,
  // refresh the list so its video shows up without reloading the page.
  const active = job?.state === "running" || batch?.state === "running" || batch?.state === "stopping";
  useEffect(() => {
    if (!active) return;
    const timer = setInterval(async () => {
      const { j, b } = await poll();
      if (!j) return;
      const key = `${j.id}:${j.state}:${j.finished}`;
      if (j.state !== "running" && lastJob.current !== key) {
        lastJob.current = key;
        refresh();
        const inBatch = b?.items?.some((i) => i.id === j.id) && b.started <= j.started;   // batch reports its own result
        if (!inBatch) {
          if (j.state === "done") notify(`Rendered "${j.id}" - ready for review`);
          else if (j.state === "failed") notify(`Render failed at ${j.error}`, "error");
        }
      }
      const wasRunning = lastBatchState.current === "running" || lastBatchState.current === "stopping";
      if (b) lastBatchState.current = b.state;
      if (b && wasRunning && b.state !== "running" && b.state !== "stopping" && b.items?.length) {
        refresh();
        const failed = b.items.filter((i) => i.state === "failed").length;
        notify(`Batch ${b.state === "stopped" ? "stopped" : "finished"}: ${b.items.filter((i) => i.state === "done").length} done${failed ? `, ${failed} failed` : ""}`,
          failed ? "warning" : "success");
      }
    }, 1500);
    return () => clearInterval(timer);
  }, [active, poll, refresh]);

  const startRender = async (id) => {
    try {
      setJob(await api.render(id));
      setSelectedId(id);
    } catch (err) {
      notify(err.message, "error");
    }
  };

  const batchAction = (fn) => async (...args) => {
    try {
      const next = await fn(...args);
      lastBatchState.current = next.state;
      setBatch(next);
      poll();
    } catch (err) {
      notify(err.message, "error");
    }
  };

  const publish = async (id) => {
    try {
      await api.publish(id);
      await refresh();
      notify(`"${id}" marked as published`);
    } catch (err) {
      notify(err.message, "error");
    }
  };

  const shown = scripts.filter((s) => (s.format || "short") === tab);
  const selected = shown.find((s) => s.id === selectedId) || null;
  const rendering = job?.state === "running";
  const batchRunning = batch?.state === "running" || batch?.state === "stopping";
  const pendingCount = shown.filter((s) => !s.video_version && s.status !== "published").length;
  const Table = tab === "long" ? LongTable : QueueTable;

  return (
    <>
      <AppBar position="sticky" color="default" elevation={0}
        sx={{ bgcolor: "background.paper", borderBottom: 1, borderColor: "divider" }}>
        <Toolbar sx={{ gap: 3, maxWidth: 1280, width: "100%", mx: "auto", px: { xs: 2, md: 4 } }}>
          <Stack direction="row" alignItems="center" gap={1.25}>
            <DarkModeIcon color="primary" />
            <Typography variant="h6" fontWeight={700} sx={{ whiteSpace: "nowrap" }}>The 1AM Dev</Typography>
          </Stack>
          <Tabs value={tab} onChange={changeTab} sx={{ flex: 1, minHeight: 64, "& .MuiTab-root": { minHeight: 64 } }}>
            <Tab value="short" label={`Shorts (${scripts.filter((s) => (s.format || "short") === "short").length})`} />
            <Tab value="long" label={`Long videos (${scripts.filter((s) => s.format === "long").length})`} />
          </Tabs>
          <Button variant="contained" startIcon={<AddIcon />} onClick={() => setAddOpen(true)} sx={{ whiteSpace: "nowrap" }}>
            Add scripts
          </Button>
        </Toolbar>
      </AppBar>

      <Box sx={{ maxWidth: 1280, mx: "auto", px: { xs: 2, md: 4 }, py: 3 }}>
        <BatchPanel
          format={tab}
          batch={batch}
          pendingCount={pendingCount}
          busy={rendering && !batchRunning}
          onStart={batchAction((format) => api.startBatch(format))}
          onStop={batchAction(api.stopBatch)}
          onRetry={batchAction(api.retryBatch)}
        />

        <RenderProgress job={job} />

        <Box sx={{ display: "grid", gap: 3, gridTemplateColumns: { xs: "1fr", md: tab === "long" ? "1.1fr 1fr" : "1.3fr 1fr" }, alignItems: "start" }}>
          <Table
            scripts={shown}
            selectedId={selectedId}
            rendering={rendering || batchRunning}
            renderingId={rendering ? job.id : null}
            onSelect={setSelectedId}
            onRender={startRender}
          />
          <ReviewPanel script={selected} onPublish={publish} notify={notify} />
        </Box>
      </Box>

      <AddScriptDialog
        open={addOpen}
        onClose={() => setAddOpen(false)}
        onAdded={(ids) => {
          refresh();
          notify(`Added ${ids.length} script(s): ${ids.join(", ")}`);
        }}
      />

      <Snackbar open={!!toast} autoHideDuration={5000} onClose={() => setToast(null)}
        anchorOrigin={{ vertical: "bottom", horizontal: "center" }}>
        {toast ? <Alert severity={toast.severity} variant="filled" onClose={() => setToast(null)}>{toast.message}</Alert> : <span />}
      </Snackbar>
    </>
  );
}
