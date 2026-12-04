// Reporte en lenguaje común a partir de los resultados de /analiza (pipeline web, una cámara).
// Todo sale de reglas fijas sobre las cifras medidas: no se inventa nada que no esté en los datos.
import { fmt } from "@/lib/format";

type Stat = { media: number | null; de: number | null; n: number };
export type Saque = {
  saque: number;
  fases_ms: Record<string, number | null>;
  metricas: Record<string, number | null>;
  secuencia: { orden_observado: string; picos_ms?: Record<string, number | null>; no_medibles: string[] };
};
export type ResReporte = {
  n_saques: number;
  resumen: Record<string, Stat>;
  saques: Saque[];
  sujeto?: { estatura_m?: number; masa_kg?: number; mano?: string };
  literatura: { fuente: string; comparaciones: { metrica: string; usuario: number | null; referencia: number;
    de_referencia: number; diferencia_en_de: number | null }[] };
  avisos: string[];
};
export type Seccion = { titulo: string; parrafos: string[]; confianza: "alta" | "media" | "baja" };

const EMPATE_MS = 9; // un fotograma a ~120 fps: picos más cercanos cuentan como simultáneos

function media(r: ResReporte, k: string): number | null {
  const v = r.resumen[k]?.media;
  return v === null || v === undefined || !Number.isFinite(v) ? null : v;
}
function de(r: ResReporte, k: string): number | null {
  const v = r.resumen[k]?.de;
  return v === null || v === undefined || !Number.isFinite(v) ? null : v;
}
function n(r: ResReporte, k: string): number { return r.resumen[k]?.n ?? 0; }

function constancia(dev: number | null, umbrales: [number, number], unidad: string, nSaques: number): string {
  if (dev === null || nSaques < 2) return "";
  const [bien, regular] = umbrales;
  if (dev <= bien) return ` Lo repetiste de forma muy parecida en todos los saques (varía ±${fmt(dev, 1)} ${unidad}).`;
  if (dev <= regular) return ` Entre saques cambia algo (±${fmt(dev, 1)} ${unidad}), dentro de lo normal.`;
  return ` Entre saques cambia bastante (±${fmt(dev, 1)} ${unidad}): es un punto de constancia a trabajar.`;
}

function comparacion(r: ResReporte, k: string) {
  return r.literatura.comparaciones.find((c) => c.metrica === k && c.usuario !== null && c.diferencia_en_de !== null);
}

// ---------------------------------------------------------------- secciones

function resumenGeneral(r: ResReporte, claves: string[]): Seccion {
  const p = [`Se detectaron ${r.n_saques} saque${r.n_saques === 1 ? "" : "s"} en tu video.`];
  if (r.n_saques === 1) p.push("Con un solo saque no se puede saber qué tan constante eres; para eso graba al menos 3 a 5.");
  if (claves.length) p.push("En resumen: " + claves.join(" "));
  return { titulo: "En resumen", parrafos: p, confianza: "media" };
}

function piernas(r: ResReporte, claves: string[]): Seccion | null {
  const flex = media(r, "flexion_max_rodilla_deg");
  if (flex === null) return null;
  const p: string[] = [];
  let txt = `En la posición de trofeo (justo antes de empujar hacia arriba) doblas la rodilla hasta ${fmt(flex, 0)}° ` +
    "(0° sería la pierna estirada).";
  const c = comparacion(r, "flexion_max_rodilla_deg");
  if (c) {
    const z = c.diferencia_en_de!;
    const ref = `${fmt(c.referencia, 0)}° ± ${fmt(c.de_referencia, 0)}°`;
    if (Math.abs(z) <= 1) {
      txt += ` Está dentro de lo habitual en tenistas (${ref} según ${r.literatura.fuente}).`;
      claves.push("Usas bien las piernas.");
    } else if (z > 1) {
      txt += ` Doblas más que el promedio de tenistas (${ref}). Cargar más las piernas puede dar más impulso, ` +
        "siempre que la extensión sea rápida y no te cueste el equilibrio.";
      claves.push("Cargas mucho las piernas.");
    } else {
      txt += ` Doblas menos que el promedio de tenistas (${ref}). Probablemente estás dejando impulso de piernas ` +
        "sin aprovechar: flexionar un poco más en el trofeo suele ayudar a ganar altura y velocidad.";
      claves.push("Puedes aprovechar más tus piernas.");
    }
  }
  txt += constancia(de(r, "flexion_max_rodilla_deg"), [3, 6], "°", n(r, "flexion_max_rodilla_deg"));
  p.push(txt);

  const w = media(r, "omega_ext_rodilla_rad_s");
  if (w !== null) {
    p.push(`Al empujar, la rodilla se estira a ${fmt(w, 1)} rad/s (unos ${fmt((w * 180) / Math.PI, 0)}° por segundo). ` +
      "Esta cifra sirve sobre todo para compararte contigo mismo entre sesiones: si sube, estás empujando más rápido.");
  }
  return { titulo: "Piernas", parrafos: p, confianza: "alta" };
}

function brazoImpacto(r: ResReporte): Seccion | null {
  const p: string[] = [];
  const codo = media(r, "flexion_codo_impacto_deg");
  if (codo !== null) {
    let t = `Al golpear la pelota tu codo está doblado unos ${fmt(codo, 0)}° (0° = brazo totalmente estirado). `;
    t += codo <= 25
      ? "Golpeas con el brazo casi extendido, que es lo que se busca para alcanzar la pelota lo más alto posible."
      : codo <= 45
        ? "El brazo llega algo doblado; extenderlo un poco más en el impacto te ayudaría a golpear más arriba."
        : "El brazo llega bastante doblado al impacto; es posible que estés golpeando la pelota baja o detrás de ti.";
    const dv = de(r, "flexion_codo_impacto_deg");
    if (dv !== null && dv > 12) t += " Ojo: la cifra cambia mucho entre saques, en parte porque con una sola cámara el brazo se pierde de vista cerca del impacto.";
    p.push(t);
  }
  const h = media(r, "altura_contacto_m");
  const est = r.sujeto?.estatura_m;
  if (h !== null) {
    let t = `Tocas la pelota a unos ${fmt(h, 2)} m del suelo (medido en tu muñeca)`;
    if (est) t += `, es decir ${fmt(h / est, 2)} veces tu estatura`;
    t += ". Esta medida suele quedarse algo corta con una sola cámara.";
    p.push(t);
  }
  const v = media(r, "rapidez_pico_muneca_m_s");
  if (v !== null) {
    p.push(`Tu muñeca alcanza ${fmt(v, 1)} m/s (${fmt(v * 3.6, 0)} km/h). La cabeza de la raqueta va bastante más rápido ` +
      "que la muñeca, así que no es la velocidad de tu saque; úsala para comparar tus propias sesiones.");
  }
  const tr = media(r, "inclinacion_tronco_impacto_deg");
  if (tr !== null) {
    const dir = tr >= 0 ? "hacia adelante" : "hacia atrás";
    p.push(`En el impacto tu tronco está inclinado ${fmt(Math.abs(tr), 0)}° ${dir} respecto a la vertical.` +
      (tr < -15 ? " Todavía vas arqueado hacia atrás al golpear; normalmente el tronco ya se está echando hacia adelante en ese momento." : ""));
  }
  if (!p.length) return null;
  return { titulo: "Brazo y momento del golpe", parrafos: p, confianza: "baja" };
}

function cadena(r: ResReporte, claves: string[]): Seccion | null {
  // Lo robusto con una cámara: ¿la muñeca llega al máximo después de las piernas?
  // La cadera de MediaPipe adelanta su pico, así que no se exige el orden completo.
  const ev = r.saques.map(ordenCorrecto).filter((x) => x !== null);
  const evaluados = ev.length, enOrden = ev.filter(Boolean).length;
  if (!evaluados) return null;
  const p: string[] = [];
  p.push("Un buen saque funciona como un látigo: el movimiento empieza en las piernas, sube por la cadera y " +
    "el brazo, y termina en la muñeca. Cada parte alcanza su máxima velocidad un poco después que la anterior.");
  if (enOrden === evaluados) {
    p.push(`En ${evaluados === 1 ? "tu saque" : `los ${evaluados} saques analizados`} el orden fue correcto: ` +
      "primero las piernas y al final la muñeca.");
    claves.push("Tu cadena de movimiento (piernas → brazo) va en el orden correcto.");
  } else if (enOrden === 0) {
    p.push("En ningún saque se vio el orden esperado: el brazo alcanza su máximo antes o al mismo tiempo que las " +
      "piernas. Suele significar que el golpe sale más del brazo que de todo el cuerpo.");
    claves.push("El brazo se adelanta a las piernas: el golpe sale más del brazo que del cuerpo.");
  } else {
    p.push(`El orden fue correcto en ${enOrden} de ${evaluados} saques. En los demás el brazo se adelantó a las piernas.`);
    claves.push(`La cadena de movimiento va en orden en ${enOrden} de ${evaluados} saques.`);
  }
  const d = media(r, "desfase_rodilla_muneca_ms");
  if (d !== null && d > 0) {
    p.push(`Entre el empuje de la rodilla y el máximo de la muñeca pasan unos ${fmt(d, 0)} milisegundos.` +
      constancia(de(r, "desfase_rodilla_muneca_ms"), [15, 30], "ms", n(r, "desfase_rodilla_muneca_ms")));
  }
  return { titulo: "Cadena de movimiento (de las piernas a la muñeca)", parrafos: p, confianza: "baja" };
}

function ritmo(r: ResReporte): Seccion | null {
  const nombres: Record<string, string> = { preparacion: "preparación", carga: "carga (bajar y armar el trofeo)",
    aceleracion: "aceleración hacia la pelota", seguimiento: "seguimiento después del golpe" };
  const partes: string[] = [];
  for (const [k, nom] of Object.entries(nombres)) {
    const v = r.saques.map((s) => s.fases_ms[k]).filter((x): x is number => x !== null && x !== undefined && Number.isFinite(x));
    if (v.length) partes.push(`${nom}: ${fmt(v.reduce((a, b) => a + b, 0) / v.length / 1000, 2)} s`);
  }
  if (!partes.length) return null;
  return { titulo: "Ritmo del saque", confianza: "media",
    parrafos: ["Duración promedio de cada fase — " + partes.join("; ") + ".",
      "Un ritmo parecido de un saque a otro es señal de una técnica estable."] };
}

function constanciaGeneral(r: ResReporte): Seccion | null {
  if (r.n_saques < 3) return null;
  const items: [string, string][] = [["flexion_max_rodilla_deg", "la flexión de rodilla"],
    ["rapidez_pico_muneca_m_s", "la velocidad de la muñeca"], ["altura_contacto_m", "la altura de contacto"]];
  const cv = items
    .map(([k, nom]) => { const m = media(r, k), d = de(r, k); return m && d !== null ? { nom, cv: Math.abs(d / m) } : null; })
    .filter((x): x is { nom: string; cv: number } => x !== null)
    .sort((a, b) => b.cv - a.cv);
  if (!cv.length) return null;
  const peor = cv[0];
  const txt = peor.cv < 0.05
    ? "Tus saques se parecen mucho entre sí: la técnica es repetible."
    : `Lo que más cambia de un saque a otro es ${peor.nom} (±${fmt(100 * peor.cv, 0)} %). Repetir ese aspecto igual en cada saque es lo siguiente a trabajar.`;
  return { titulo: "Constancia", parrafos: [txt], confianza: "media" };
}

export function generarReporte(r: ResReporte): Seccion[] {
  const claves: string[] = [];
  const cuerpo = [piernas(r, claves), cadena(r, claves), brazoImpacto(r), ritmo(r), constanciaGeneral(r)]
    .filter((s): s is Seccion => s !== null);
  return [resumenGeneral(r, claves), ...cuerpo];
}

export function reporteComoTexto(secs: Seccion[]): string {
  return secs.map((s) => `${s.titulo.toUpperCase()}\n${s.parrafos.join("\n")}`).join("\n\n");
}

// ---------------------------------------------------------------- para el entrenador

export const EMPATE = EMPATE_MS;

/** ¿Las piernas llegan a su pico antes que el brazo y la muñeca al final? null = no evaluable. */
export function ordenCorrecto(s: Saque): boolean | null {
  const pk = s.secuencia.picos_ms ?? {};
  const rod = pk.rodilla, mun = pk.muneca;
  if (rod === null || rod === undefined || mun === null || mun === undefined) return null;
  const brazo = [pk.codo, mun].filter((x): x is number => x !== null && x !== undefined);
  return brazo.every((b) => b >= rod - EMPATE_MS) &&
    Object.values(pk).every((x) => x === null || x === undefined || x <= mun + EMPATE_MS);
}

/** Saque de referencia: el más rápido de muñeca entre los que tienen la cadena en orden. */
export function mejorSaque(r: ResReporte): number | null {
  const v = (s: Saque) => s.metricas.rapidez_pico_muneca_m_s ?? -1;
  const ok = r.saques.filter((s) => ordenCorrecto(s) === true);
  const pool = ok.length ? ok : r.saques;
  if (!pool.length) return null;
  return pool.reduce((a, b) => (v(b) > v(a) ? b : a)).saque;
}

export type Punto = { titulo: string; detalle: string; ejercicios?: string[] };

/** Puntos fuertes y aspectos a trabajar, con ejercicios sugeridos (sugerencias generales). */
export function diagnostico(r: ResReporte): { fuertes: Punto[]; trabajar: Punto[] } {
  const fuertes: Punto[] = [], trabajar: Punto[] = [];
  const rod = comparacion(r, "flexion_max_rodilla_deg");
  if (rod) {
    if (rod.diferencia_en_de! >= -1) {
      fuertes.push({ titulo: "Carga de piernas", detalle: `Flexiona la rodilla ${fmt(rod.usuario, 0)}° en el trofeo, ` +
        `${rod.diferencia_en_de! > 1 ? "más que" : "en el rango de"} la referencia (${fmt(rod.referencia, 0)}° ± ${fmt(rod.de_referencia, 0)}°).` });
    } else {
      trabajar.push({ titulo: "Flexionar más las piernas en el trofeo",
        detalle: `Flexiona ${fmt(rod.usuario, 0)}°, menos que la referencia (${fmt(rod.referencia, 0)}° ± ${fmt(rod.de_referencia, 0)}°).`,
        ejercicios: ["Saques con pausa de 2 s en posición de trofeo, rodillas bien flexionadas.",
          "Saltos con contramovimiento: 3 × 6, cayendo y empujando rápido.",
          "Sombra del saque frente a espejo marcando la flexión."] });
    }
  }
  const dRod = de(r, "flexion_max_rodilla_deg");
  if (dRod !== null && dRod > 6) {
    trabajar.push({ titulo: "Repetir la misma carga de piernas",
      detalle: `La flexión de rodilla cambia ±${fmt(dRod, 0)}° entre saques.`,
      ejercicios: ["Rutina previa fija (mismo número de botes y respiración).", "Series de 10 saques buscando la misma altura de trofeo."] });
  }
  const evals = r.saques.map(ordenCorrecto).filter((x) => x !== null);
  const ok = evals.filter(Boolean).length;
  if (evals.length) {
    if (ok === evals.length) {
      fuertes.push({ titulo: "Cadena de movimiento en orden", detalle: `Piernas → brazo → muñeca en ${ok} de ${evals.length} saques.` });
    } else {
      trabajar.push({ titulo: "Arrancar el golpe desde las piernas",
        detalle: `La cadena va en orden solo en ${ok} de ${evals.length} saques: el brazo se adelanta.`,
        ejercicios: ["Lanzamientos de balón medicinal por encima de la cabeza empezando con el empuje de piernas.",
          "Saques a media velocidad contando «piernas – cadera – brazo».",
          "Saques desde rodillas (aislar el brazo) alternados con saques completos para sentir la diferencia."] });
    }
  }
  const codo = media(r, "flexion_codo_impacto_deg");
  if (codo !== null) {
    if (codo <= 25) fuertes.push({ titulo: "Brazo extendido en el impacto", detalle: `Codo a ${fmt(codo, 0)}° al golpear (dato orientativo).` });
    else trabajar.push({ titulo: "Golpear más arriba, con el brazo extendido",
      detalle: `El codo llega doblado ${fmt(codo, 0)}° al impacto (dato orientativo).`,
      ejercicios: ["Golpear a un objetivo alto (pelota colgada o marca en la pared).",
        "Revisar el lanzamiento de pelota: más alto y ligeramente adelante."] });
  }
  const tr = media(r, "inclinacion_tronco_impacto_deg");
  if (tr !== null && tr < -15) {
    trabajar.push({ titulo: "Llevar el cuerpo hacia la cancha",
      detalle: `En el impacto el tronco sigue ${fmt(-tr, 0)}° hacia atrás (dato orientativo).`,
      ejercicios: ["Lanzar la pelota un poco más adentro de la cancha.", "Terminar el saque cayendo dentro de la cancha, sobre el pie delantero."] });
  }
  const mv = media(r, "rapidez_pico_muneca_m_s"), dv = de(r, "rapidez_pico_muneca_m_s");
  if (mv && dv !== null && r.n_saques >= 3) {
    if (dv / mv > 0.15) trabajar.push({ titulo: "Velocidad más constante",
      detalle: `La velocidad de la muñeca varía ±${fmt((100 * dv) / mv, 0)} % entre saques.`,
      ejercicios: ["Series de saques al mismo objetivo con la misma intención de velocidad (p. ej. 80 %)."] });
    else fuertes.push({ titulo: "Velocidad constante", detalle: `La muñeca varía solo ±${fmt((100 * dv) / mv, 0)} % entre saques.` });
  }
  return { fuertes, trabajar };
}
