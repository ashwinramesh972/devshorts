import { Alert, LinearProgress, Paper, Stack, Step, StepLabel, Stepper, Typography } from "@mui/material";

function formatEta(seconds) {
  if (seconds == null) return "estimating time left…";
  if (seconds < 60) return `about ${seconds}s left`;
  return `about ${Math.floor(seconds / 60)}m ${String(seconds % 60).padStart(2, "0")}s left`;
}

// Shows the pipeline stages for the current render. Hidden when nothing has run yet.
export default function RenderProgress({ job }) {
  if (!job || job.state === "idle") return null;
  if (job.state === "failed") {
    return <Alert severity="error" sx={{ mb: 3 }}>Render of "{job.id}" failed at {job.error}</Alert>;
  }
  if (job.state !== "running") return null;

  const stages = job.stages || [];
  const active = Math.max(stages.indexOf(job.stage), 0);
  const encoding = job.stage === "assemble" && job.progress != null;

  return (
    <Paper variant="outlined" sx={{ p: 2, mb: 3 }}>
      <Stack direction="row" justifyContent="space-between" alignItems="baseline" sx={{ mb: 1.5 }} gap={2} flexWrap="wrap">
        <Typography variant="body2">
          Rendering <b>{job.id}</b>
        </Typography>
        {encoding && (
          <Typography variant="body2" color="primary" fontWeight={600}>
            Encoding {Math.round(job.progress * 100)}% · {formatEta(job.eta)}
          </Typography>
        )}
      </Stack>
      <Stepper activeStep={active} alternativeLabel>
        {stages.map((name) => (
          <Step key={name}>
            <StepLabel>{name}</StepLabel>
          </Step>
        ))}
      </Stepper>
      {encoding ? (
        <LinearProgress variant="determinate" value={job.progress * 100} sx={{ mt: 2, height: 8, borderRadius: 4 }} />
      ) : (
        <LinearProgress sx={{ mt: 2, height: 8, borderRadius: 4 }} />
      )}
    </Paper>
  );
}
