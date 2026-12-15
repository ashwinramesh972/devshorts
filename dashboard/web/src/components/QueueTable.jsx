import {
  Box, Button, Chip, Paper, Stack, Table, TableBody, TableCell, TableContainer, TableHead, TableRow, Typography,
} from "@mui/material";
import MovieIcon from "@mui/icons-material/Movie";

const STATUS_COLOR = { pending: "default", ready: "primary", published: "success" };
const SERIES_COLOR = { concept: "primary", incident: "error" };

export default function QueueTable({ scripts, selectedId, rendering, renderingId, onSelect, onRender }) {
  return (
    <Paper variant="outlined" sx={{ minWidth: 0 }}>
      <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ px: 2, py: 1.5 }}>
        <Typography variant="subtitle1" fontWeight={600}>Queue</Typography>
        <Typography variant="body2" color="text.secondary">
          {scripts.filter((s) => s.status === "pending").length} pending
        </Typography>
      </Stack>
      <TableContainer>
        <Table size="small">
          <TableHead>
            <TableRow>
              <TableCell>Title</TableCell>
              <TableCell sx={{ display: { xs: "none", sm: "table-cell" } }}>Series</TableCell>
              <TableCell>Status</TableCell>
              <TableCell align="right">Action</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {scripts.map((s) => (
              <TableRow
                key={s.id}
                hover
                selected={s.id === selectedId}
                onClick={() => onSelect(s.id)}
                sx={{ cursor: "pointer" }}
              >
                <TableCell>
                  <Typography variant="body2" fontWeight={500}>{s.title}</Typography>
                  <Typography variant="caption" color="text.secondary" sx={{ wordBreak: "break-all" }}>
                    {s.id} · {s.scenes} card{s.scenes > 1 ? "s" : ""}
                    <Box component="span" sx={{ display: { xs: "inline", sm: "none" } }}> · {s.series}</Box>
                  </Typography>
                </TableCell>
                <TableCell sx={{ display: { xs: "none", sm: "table-cell" } }}>
                  <Chip size="small" variant="outlined" label={s.series} color={SERIES_COLOR[s.series] || "default"} />
                </TableCell>
                <TableCell>
                  <Chip size="small" label={s.status} color={STATUS_COLOR[s.status] || "default"} />
                </TableCell>
                <TableCell align="right">
                  <Button
                    size="small"
                    startIcon={<MovieIcon />}
                    disabled={rendering}
                    sx={{ whiteSpace: "nowrap" }}
                    onClick={(e) => {
                      e.stopPropagation();
                      onRender(s.id);
                    }}
                  >
                    {renderingId === s.id ? "Rendering…" : s.video_version ? "Re-render" : "Render"}
                  </Button>
                </TableCell>
              </TableRow>
            ))}
            {scripts.length === 0 && (
              <TableRow>
                <TableCell colSpan={4} sx={{ borderBottom: 0 }}>
                  <Typography variant="body2" color="text.secondary" sx={{ py: 3, textAlign: "center" }}>
                    Queue is empty - click "Add scripts" and paste a batch.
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
