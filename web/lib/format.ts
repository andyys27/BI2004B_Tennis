export const NOMBRES: Record<string, string> = {
  flexion_max_rodilla_deg: "Flexión máx. de rodilla (trofeo)",
  flexion_codo_impacto_deg: "Flexión de codo en el impacto",
  extension_cadera_impacto_deg: "Extensión de cadera en el impacto",
  inclinacion_tronco_impacto_deg: "Inclinación del tronco en el impacto",
  extension_rodilla_empuje_deg: "Extensión de rodilla en el empuje",
  rapidez_pico_muneca_m_s: "Rapidez pico de la muñeca",
  omega_ext_rodilla_rad_s: "ω de extensión de rodilla",
  retraso_codo_piernas_ms: "Retraso del codo respecto a las piernas",
  altura_contacto_m: "Altura de contacto",
  desfase_rodilla_muneca_ms: "Desfase rodilla → muñeca",
  tau_proximo_distal: "τ de Kendall próximo-distal",
  error_jacobiano_pct: "Error del modelo v = J(θ)·ω",
  error_jacobiano_vector_pct: "Error de J(θ)·ω (vector completo)",
  elevacion_max_com_m: "Elevación máx. del centro de masa",
  grf_pico_bw: "Pico de fuerza del suelo estimada",
};

// Métricas con confianza baja o exploratorias: se marcan en la interfaz.
export const BAJA_CONFIANZA = new Set([
  "extension_cadera_impacto_deg",
  "inclinacion_tronco_impacto_deg",
  "error_jacobiano_vector_pct",
  "grf_pico_bw",
]);

export const FASES: Record<string, string> = {
  preparacion: "Preparación",
  carga: "Carga",
  aceleracion: "Aceleración",
  seguimiento: "Seguimiento",
};

export const ESLABONES = ["rodilla", "cadera", "codo", "muneca"] as const;
export const NOMBRE_ESLABON: Record<string, string> = {
  rodilla: "Rodilla",
  cadera: "Cadera",
  codo: "Codo",
  muneca: "Muñeca",
};

export function fmt(v: number | null | undefined, dec = 1): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  // Formato fijo (no depende del idioma del navegador): igual en el build y en el cliente.
  const s = Math.abs(v).toFixed(dec);
  const [ent, frac] = s.split(".");
  const miles = ent.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return (v < 0 && Number(s) !== 0 ? "−" : "") + miles + (frac ? "." + frac : "");
}

export function decimales(unidad: string, metrica = ""): number {
  if (metrica.startsWith("tau")) return 2;
  if (unidad === "m") return 2;
  if (unidad === "ms") return 0;
  return 1;
}

export function orden(s: string): string {
  return s.replaceAll("muneca", "muñeca").replaceAll(" > ", " → ");
}
