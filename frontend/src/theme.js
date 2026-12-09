import { createTheme } from "@mui/material";

export function createMemoryTheme(dark) {
  return createTheme({
    palette: {
      mode: dark ? "dark" : "light",
      primary: { main: "#244B6B", dark: "#102A43", light: "#5C7C99" },
      secondary: { main: "#159895" },
      background: dark
        ? { default: "#111827", paper: "#1F2937" }
        : { default: "#F5F7FA", paper: "#FFFFFF" },
    },
    typography: {
      fontFamily: "'Manrope', 'Inter', system-ui, sans-serif",
      h4: { fontWeight: 750 },
      h5: { fontWeight: 720 },
    },
    shape: { borderRadius: 14 },
    components: {
      MuiButton: { styleOverrides: { root: { textTransform: "none", fontWeight: 700 } } },
      MuiCard: { styleOverrides: { root: { border: "1px solid rgba(16,42,67,.08)" } } },
    },
  });
}
