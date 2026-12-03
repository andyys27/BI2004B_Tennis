"use client";
// Gráficas de los resultados de un video analizado en /analiza (pipeline web, una cámara).
import { useState } from "react";
import { fmt } from "@/lib/format";

export type Curvas = {
  t_ms: number[];
  rodilla_deg?: (number | null)[];
  codo_deg?: (number | null)[];
  secuencia_norm: Record<string, (number | null)[]>;
};
export type SaqueGraf = {
  saque: number;
  fases_ms: Record<string, number | null>;
  metricas: Record<string, number | null>;
  secuencia: { orden_observado: string; picos_ms?: Record<string, number | null>; no_medibles: string[] };
  curvas?: Curvas;
};
type Comparacion = { metrica: string; usuario: number | null; referencia: number; de_referencia: number };

const ESLABONES = ["rodilla", "cadera", "codo", "muneca"];
const COLOR: Record<string, string> = { rodilla: "#0b3d91", cadera: "#2f7bd8", codo: "#e2733a", muneca: "#18794e" };
const NOMBRE: Record<string, string> = { rodilla: "Rodilla", cadera: "Cadera", codo: "Codo", muneca: "Muñeca" };
const FASES: [string, string, string][] = [
  ["carga", "Carga", "#9fb7e0"], ["aceleracion", "Aceleración", "#0039a6"], ["seguimiento", "Seguimiento", "#c9d3e3"],
];
const NOMBRE_LIT: Record<string, string> = {
  flexion_max_rodilla_deg: "Flexión máxima de rodilla", flexion_codo_impacto_deg: "Flexión de codo en el impacto",
};

// ---------------------------------------------------------------- utilidades SVG
const W = 640, H = 230, M = { l: 44, r: 14, t: 14, b: 30 };

function escalas(t: number[], ymin: number, ymax: number) {
  const t0 = t[0], t1 = t[t.length - 1];
  const x = (v: number) => M.l + ((v - t0) / (t1 - t0)) * (W - M.l - M.r);
  const y = (v: number) => H - M.b - ((v - ymin) / (ymax - ymin || 1)) * (H - M.t - M.b);
  return { x, y, t0, t1 };
}

function camino(t: number[], v: (number | null)[], x: (n: number) => number, y: (n: number) => number) {
  let d = "", pen = false;
  v.forEach((val, i) => {
    if (val === null || !Number.isFinite(val)) { pen = false; return; }
    d += `${pen ? "L" : "M"}${x(t[i]).toFixed(1)},${y(val).toFixed(1)}`;
    pen = true;
  });
  return d;
}

function Ejes({ t, x, y, yticks, ylab, clip }: { t: number[]; x: (n: number) => number; y: (n: number) => number; yticks: number[]; ylab: string; clip: string }) {
  const xt = [];
  for (let v = Math.ceil(t[0] / 250) * 250; v <= t[t.length - 1] - 40; v += 250) xt.push(v);
  return (
    <g fontSize="11" fill="#8090a6">
      {yticks.map((v) => (
        <g key={`y${v}`}>
          <line x1={M.l} x2={W - M.r} y1={y(v)} y2={y(v)} stroke="#eef2f8" />
          <text x={M.l - 6} y={y(v) + 4} textAnchor="end">{v}</text>
        </g>
      ))}
      {xt.map((v) => (
        <text key={`x${v}`} x={x(v)} y={H - 10} textAnchor="middle">{v}</text>
      ))}
      <line x1={x(0)} x2={x(0)} y1={M.t} y2={H - M.b} stroke="#142033" strokeDasharray="4 3" />
      <text x={x(0) + 4} y={H - M.b - 6} fill="#142033">impacto</text>
      <text x={W - M.r} y={H - 10} textAnchor="end" fill="#8090a6">ms</text>
      <defs><clipPath id={clip}><rect x={M.l} y={M.t - 8} width={W - M.l - M.r} height={H - M.t - M.b + 8} /></clipPath></defs>
      <text transform={`translate(12 ${(H - M.b + M.t) / 2}) rotate(-90)`} textAnchor="middle">{ylab}</text>
    </g>
  );
}

// ---------------------------------------------------------------- gráficas
function Angulos({ c }: { c: Curvas }) {
  const series = [
    { k: "rodilla_deg", nombre: "Flexión de rodilla", color: COLOR.rodilla, v: c.rodilla_deg },
    { k: "codo_deg", nombre: "Flexión de codo", color: COLOR.codo, v: c.codo_deg },
  ].filter((s) => s.v && s.v.some((x) => x !== null));
  if (!series.length) return null;
  const todos = series.flatMap((s) => s.v!.filter((x): x is number => x !== null));
  const ymax = Math.min(180, Math.max(30, Math.ceil(Math.max(...todos) / 30) * 30));
  const ymin = Math.max(-30, Math.min(0, Math.floor(Math.min(...todos) / 30) * 30));
  const { x, y } = escalas(c.t_ms, ymin, ymax);
  const yt = [];
  for (let v = ymin; v <= ymax; v += 30) yt.push(v);
  return (
    <figure className="graf">
      <figcaption>
        <b>Ángulos articulares</b>
        <span className="leyenda">{series.map((s) => <span key={s.k}><i style={{ background: s.color }} />{s.nombre}</span>)}</span>
      </figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Flexión de rodilla y codo respecto al impacto">
        <Ejes t={c.t_ms} x={x} y={y} yticks={yt} ylab="grados" clip="clip-ang" />
        {series.map((s) => <path key={s.k} clipPath="url(#clip-ang)" d={camino(c.t_ms, s.v!, x, y)} fill="none" stroke={s.color} strokeWidth="2.4" strokeLinejoin="round" />)}
      </svg>
      <p className="nota">0° = articulación extendida. La rodilla se dobla en la carga y se extiende antes del impacto;
        el codo se extiende justo al golpear.</p>
    </figure>
  );
}

function Secuencia({ c, picos, orden }: { c: Curvas; picos: Record<string, number | null>; orden: string }) {
  const segs = ESLABONES.filter((e) => c.secuencia_norm[e]?.some((x) => x !== null));
  if (!segs.length) return null;
  const { x, y } = escalas(c.t_ms, 0, 1.05);
  return (
    <figure className="graf">
      <figcaption>
        <b>Secuencia de velocidades (próximo → distal)</b>
        <span className="leyenda">{segs.map((e) => <span key={e}><i style={{ background: COLOR[e] }} />{NOMBRE[e]}</span>)}</span>
      </figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label={`Velocidades normalizadas; orden observado: ${orden}`}>
        <Ejes t={c.t_ms} x={x} y={y} yticks={[0, 0.5, 1]} ylab="velocidad / máximo" clip="clip-sec" />
        {segs.map((e) => <path key={e} clipPath="url(#clip-sec)" d={camino(c.t_ms, c.secuencia_norm[e], x, y)} fill="none" stroke={COLOR[e]} strokeWidth="2" strokeOpacity="0.85" />)}
        {segs.map((e) => {
          const p = picos[e];
          if (p === null || p === undefined || p < c.t_ms[0] || p > c.t_ms[c.t_ms.length - 1]) return null;
          return (
            <g key={`p${e}`}>
              <line x1={x(p)} x2={x(p)} y1={y(0)} y2={y(1.02)} stroke={COLOR[e]} strokeDasharray="2 3" />
              <circle cx={x(p)} cy={y(1.02)} r="5.5" fill={COLOR[e]} stroke="#fff" strokeWidth="1.5">
                <title>{`${NOMBRE[e]}: pico a ${fmt(p, 0)} ms`}</title>
              </circle>
            </g>
          );
        })}
      </svg>
      <p className="nota">Cada curva está dividida entre su máximo. Los puntos marcan el pico de cada eslabón: en un saque
        eficiente aparecen de izquierda a derecha (rodilla → cadera → codo → muñeca). Orden observado: <b>{orden.replaceAll("muneca", "muñeca") || "—"}</b>.</p>
    </figure>
  );
}

function Fases({ saques }: { saques: SaqueGraf[] }) {
  const tot = saques.map((s) => FASES.reduce((a, [k]) => a + (s.fases_ms[k] ?? 0), 0));
  const max = Math.max(...tot, 1);
  if (max <= 1) return null;
  const fila = 30, h = saques.length * fila + 34, L = 46, R = 14;
  const xs = (ms: number) => (ms / max) * (W - L - R);
  return (
    <figure className="graf">
      <figcaption>
        <b>Duración de las fases</b>
        <span className="leyenda">{FASES.map(([k, n, col]) => <span key={k}><i style={{ background: col }} />{n}</span>)}</span>
      </figcaption>
      <svg viewBox={`0 0 ${W} ${h}`} width="100%" role="img" aria-label="Duración de las fases por saque">
        {saques.map((s, i) => {
          let acc = 0;
          const yy = 8 + i * fila;
          return (
            <g key={s.saque}>
              <text x={L - 8} y={yy + 15} fontSize="12" textAnchor="end" fill="#142033">S{s.saque}</text>
              {FASES.map(([k, n, col]) => {
                const v = s.fases_ms[k];
                if (!v) return null;
                const x0 = L + xs(acc); acc += v;
                return (
                  <g key={k}>
                    <rect x={x0} y={yy} width={Math.max(xs(v) - 2, 0)} height={fila - 8} rx="4" fill={col}>
                      <title>{`${n}: ${fmt(v, 0)} ms`}</title>
                    </rect>
                    {xs(v) > 52 && <text x={x0 + xs(v) / 2} y={yy + 15} fontSize="11" textAnchor="middle"
                      fill={k === "aceleracion" ? "#fff" : "#142033"}>{fmt(v, 0)} ms</text>}
                  </g>
                );
              })}
            </g>
          );
        })}
        <text x={W - R} y={h - 6} fontSize="11" textAnchor="end" fill="#8090a6">ms desde el inicio de la carga</text>
      </svg>
    </figure>
  );
}

function Literatura({ comps }: { comps: Comparacion[] }) {
  const cs = comps.filter((c) => c.usuario !== null);
  if (!cs.length) return null;
  const vmax = Math.max(...cs.map((c) => Math.max(c.usuario!, c.referencia + 2 * c.de_referencia))) * 1.08;
  const L = 200, R = 20, fila = 54, h = cs.length * fila + 28;
  const xs = (v: number) => L + (v / vmax) * (W - L - R);
  const ticks = [];
  for (let v = 0; v <= vmax; v += 30) ticks.push(v);
  return (
    <figure className="graf">
      <figcaption>
        <b>Frente a la literatura</b>
        <span className="leyenda">
          <span><i style={{ background: "#fbe6da" }} />Referencia ± 1 DE</span>
          <span><i style={{ background: "#0039a6", borderRadius: 10 }} />Tu media</span>
        </span>
      </figcaption>
      <svg viewBox={`0 0 ${W} ${h}`} width="100%" role="img" aria-label="Comparación con valores de referencia">
        {ticks.map((v) => (
          <g key={v} fontSize="11" fill="#8090a6">
            <line x1={xs(v)} x2={xs(v)} y1={4} y2={h - 22} stroke="#eef2f8" />
            <text x={xs(v)} y={h - 6} textAnchor="middle">{v}°</text>
          </g>
        ))}
        {cs.map((c, i) => {
          const yy = 10 + i * fila + fila / 2 - 6;
          return (
            <g key={c.metrica}>
              <text x={L - 12} y={yy + 4} fontSize="12.5" textAnchor="end" fill="#142033">{NOMBRE_LIT[c.metrica] ?? c.metrica}</text>
              <rect x={xs(Math.max(0, c.referencia - c.de_referencia))} y={yy - 11}
                width={xs(c.referencia + c.de_referencia) - xs(Math.max(0, c.referencia - c.de_referencia))} height={22} rx="5" fill="#fbe6da" />
              <line x1={xs(c.referencia)} x2={xs(c.referencia)} y1={yy - 11} y2={yy + 11} stroke="#e2733a" strokeWidth="2.5" />
              <circle cx={xs(c.usuario!)} cy={yy} r="7" fill="#0039a6" stroke="#fff" strokeWidth="1.5">
                <title>{`Tú: ${fmt(c.usuario)}° · referencia ${fmt(c.referencia)} ± ${fmt(c.de_referencia)}°`}</title>
              </circle>
              <text x={xs(c.usuario!)} y={yy - 14} fontSize="11.5" textAnchor="middle" fontWeight="700" fill="#0039a6">{fmt(c.usuario)}°</text>
            </g>
          );
        })}
      </svg>
    </figure>
  );
}

// ---------------------------------------------------------------- contenedor
export default function GraficasAnalisis({ saques, comparaciones }: { saques: SaqueGraf[]; comparaciones: Comparacion[] }) {
  const conCurvas = saques.filter((s) => s.curvas);
  const [sel, setSel] = useState(conCurvas[0]?.saque ?? null);
  const s = conCurvas.find((x) => x.saque === sel) ?? conCurvas[0];
  return (
    <div className="graficas">
      {s && s.curvas ? (
        <>
          {conCurvas.length > 1 && (
            <div className="seg" role="group" aria-label="Saque" style={{ marginBottom: 12 }}>
              {conCurvas.map((x) => <button key={x.saque} aria-pressed={x.saque === s.saque} onClick={() => setSel(x.saque)}>Saque {x.saque}</button>)}
            </div>
          )}
          <div className="graf-grid">
            <Angulos c={s.curvas} />
            <Secuencia c={s.curvas} picos={s.secuencia.picos_ms ?? {}} orden={s.secuencia.orden_observado} />
          </div>
        </>
      ) : (
        <p className="nota">Este análisis se hizo con una versión anterior del servicio y no incluye curvas.</p>
      )}
      <div className="graf-grid">
        <Fases saques={saques} />
        <Literatura comps={comparaciones} />
      </div>
    </div>
  );
}
