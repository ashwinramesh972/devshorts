import React from "react";
import ReactDOM from "react-dom/client";
import { CssBaseline, ThemeProvider, createTheme } from "@mui/material";
import App from "./App.jsx";

// Same palette as the video cards, so the dashboard feels like the channel.
const theme = createTheme({
  palette: {
    mode: "dark",
    background: { default: "#0d1117", paper: "#161b22" },
    primary: { main: "#58a6ff" },
    error: { main: "#f85149" },
    success: { main: "#3fb950" },
    divider: "#30363d",
  },
  shape: { borderRadius: 10 },
  typography: { fontFamily: "Inter, 'Segoe UI', system-ui, sans-serif" },
});

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <App />
    </ThemeProvider>
  </React.StrictMode>
);
