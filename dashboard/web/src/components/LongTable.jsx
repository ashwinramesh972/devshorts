import { Button, Chip, Paper, Stack, Table, TableBody, TableCell, TableContainer, TableHead, TableRow, Typography } from "@mui/material";
import MovieIcon from "@mui/icons-material/Movie";

const DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];
const DAY_LABEL = { mon: "Mon", tue: "Tue", wed: "Wed", thu: "Thu", fri: "Fri", sat: "Sat", sun: "Sun" };
const STATUS_COLOR = { pending: "default", ready: "primary", published: "success" };

const order = (s) => [s.week ?? 9999, DAYS.indexOf(s.day ?? "") === -1 ? 99 : DAYS.indexOf(s.day)];

// Long videos, grouped by study week; inside a week, in day order (Mon Python, Tue SQL, ...).
export default function LongTable({ scripts, selectedId, rendering, renderingId, onSelect, onRender }) {
  const sorted = [...scripts].sort((a, b) => {
    const [wa, da] = order(a), [wb, db] = order(b);
    return wa - wb || da - db || a.id.localeCompare(b.id);
  });
  const weeks = [];
  for (const s of sorted) {
    const key = s.week ?? "none";
    if (!weeks.length || weeks[weeks.length - 1].key !== key) weeks.push({ key, items: [] });
    weeks[weeks.length - 1].items.push(s);
  }

  return (
    <Paper variant="outlined" sx={{ minWidth: 0 }}>
      <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ px: 2, py: 1.5 }}>
        <Typography variant="subtitle1" fontWeight={600}>Lessons</Typography>
        <Typography variant="body2" color="text.secondary">{scripts.filter((s) => !s.video_version).length} not rendered</Typography>
      </Stack>
      <TableContainer>
        <Table size="small">
          <TableHead>
            <TableRow>
              <TableCell>Day</TableCell>
              <TableCell>Lesson</TableCell>
              <TableCell>Status</TableCell>
              <TableCell align="right">Action</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {weeks.map((w) => [
              <TableRow key={`week-${w.key}`}>
                <TableCell colSpan={4} sx={{ bgcolor: "rgba(88,166,255,0.06)", py: 0.75 }}>
                  <Typography variant="caption" fontWeight={700} letterSpacing={1.5} color="primary">
                    {w.key === "none" ? "NO WEEK SET" : w.key === 0 ? "TESTS" : `WEEK ${w.key}`}
                  </Typography>
                </TableCell>
              </TableRow>,
              ...w.items.map((s) => (
                <TableRow key={s.id} hover selected={s.id === selectedId} onClick={() => onSelect(s.id)} sx={{ cursor: "pointer" }}>
                  <TableCell sx={{ whiteSpace: "nowrap" }}>
                    <Typography variant="body2" fontWeight={600}>{DAY_LABEL[s.day] || "-"}</Typography>
                    <Typography variant="caption" color="text.secondary">{[s.track, s.topic].filter(Boolean).join(" ")}</Typography>
                  </TableCell>
                  <TableCell>
                    <Typography variant="body2" fontWeight={500}>{s.title}</Typography>
                    <Typography variant="caption" color="text.secondary" sx={{ wordBreak: "break-all" }}>
                      {s.id} · {s.scenes} scenes · ~{Math.max(1, Math.round(s.words / 150))} min
                    </Typography>
                  </TableCell>
                  <TableCell>
                    <Chip size="small" label={s.video_version && s.status === "pending" ? "rendered" : s.status}
                      color={s.video_version && s.status === "pending" ? "primary" : STATUS_COLOR[s.status] || "default"} />
                  </TableCell>
                  <TableCell align="right">
                    <Button size="small" startIcon={<MovieIcon />} disabled={rendering} sx={{ whiteSpace: "nowrap" }}
                      onClick={(e) => { e.stopPropagation(); onRender(s.id); }}>
                      {renderingId === s.id ? "Rendering…" : s.video_version ? "Re-render" : "Render"}
                    </Button>
                  </TableCell>
                </TableRow>
              )),
            ])}
            {scripts.length === 0 && (
              <TableRow>
                <TableCell colSpan={4} sx={{ borderBottom: 0 }}>
                  <Typography variant="body2" color="text.secondary" sx={{ py: 3, textAlign: "center" }}>
                    No long videos yet - add scripts with "format": "long".
                  </Typography>
                </TableCell>
              </TableRow>
            )}
          </TableBody>
        </Table>
      </TableContainer>
    </Paper>
  );
}
