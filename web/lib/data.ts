// Lectura de los resultados en el momento del build (export estático).
import fs from "node:fs";
import path from "node:path";

const DIR = path.join(process.cwd(), "public", "data");

function read<T>(name: string): T {
  return JSON.parse(fs.readFileSync(path.join(DIR, name), "utf-8")) as T;
}

export type Stat = { media: number | null; de: number | null; n: number; unidad: string; descripcion: string };
export type Saque = {
  saque: number;
  t_impacto_s: number;
  fases_ms: Record<string, number | null>;
  metricas: Record<string, number | null>;
};
export type Comparacion = {
  metrica: string; jugadora: number; de: number; n: number;
  referencia: number; de_referencia: number; diferencia: number; diferencia_en_de: number;
};
export type Magnitud = {
  magnitud: string; n_variables: number; error_mediana_pct: number; error_max_pct: number;
  r_mediana: number; n_cumplen: number; unidad: string; meta_pct: number; cumple: boolean;
};
export type VarKinovea = {
  vista: string; saque: number; variable: string; magnitud: string; error_pct: number | null;
  r: number | null; cuenta: boolean; cumple: boolean | null; nota: string;
};
export type Resultados = {
  sujeto: { height_m: number; body_mass_kg: number; hitting_side: string };
  vistas: Record<string, { plano: string; fps: number; frac_detectado: number }>;
  n_saques: number;
  resumen: Record<string, Stat>;
  saques: Saque[];
  literatura: { fuente: string; comparaciones: Comparacion[] };
  criterio_exito: { meta_pct: number[]; definicion: string; por_magnitud: Magnitud[]; variables: VarKinovea[] };
  advertencias: string[];
  figuras: Record<string, string[]>;
};
export type Pico = {
  saque: number; serie: string; t_rel_impacto_ms: number; censurado: boolean;
  hueco_ini_ms: number | null; hueco_fin_ms: number | null;
};
export type FilaSecuencia = {
  saque: number; orden_observado: string; tau_kendall: number; n_invertidos: number;
  desfase_total_ms: number; n_eslabones: number; retraso_codo_ms: number | null; nota: string | null;
};
export type FilaKinovea = {
  saque: number; t_rodilla_ms: number; t_cadera_ms: number; t_codo_ms: number; t_muneca_ms: number;
  orden_observado: string; tau_kendall: number; desfase_total_ms: number; retraso_codo_ms: number;
};
export type Secuencia = { picos: Pico[]; resumen: FilaSecuencia[]; kinovea: FilaKinovea[] };
export type Postura = { evento: string; variable: string; valor: number; confianza: string; saque: number };

export function cargar() {
  const videos = fs.existsSync(path.join(DIR, "videos"))
    ? fs.readdirSync(path.join(DIR, "videos")).filter((f) => f.endsWith(".mp4")).sort()
    : [];
  return {
    res: read<Resultados>("resultados.json"),
    seq: read<Secuencia>("secuencia.json"),
    posturas: read<Postura[]>("posturas.json"),
    videos,
  };
}
