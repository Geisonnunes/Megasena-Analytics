// Paleta validada com scripts/validate_palette.js (modo escuro, superfície #1b1d21).
export const CHART = {
  series: "#bf9630", // dados observados
  reference: "#6a9fe3", // esperado sob o acaso
  text: "#a2a4ab",
  grid: "#2e3138",
  axis: "#474b54",
  surface: "#1b1d21",
  ink: "#e9e6df",
} as const;

export const AXIS_TICK = { fill: CHART.text, fontSize: 12 } as const;
