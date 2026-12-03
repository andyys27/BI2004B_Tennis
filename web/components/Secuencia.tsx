"use client";
import { useState } from "react";
import type { Secuencia as Seq } from "@/lib/data";
import { ESLABONES, NOMBRE_ESLABON, fmt, orden } from "@/lib/format";

const COLOR: Record<string, string> = { rodilla: "#0b3d91", cadera: "#2f7bd8", codo: "#e2733a", muneca: "#18794e" };
const T0 = -260, T1 = 0;

type Fila = {
  id: string; etiqueta: string;
  t: Record<string, number | null>;
  hueco?: { ini: number; fin: number } | null;
  tau: number; desfase: number; n_eslabones: number; orden: string; retraso: number | null;
};

export default function Secuencia({ seq }: { seq: Seq }) {
  const filas: Fila[] = seq.resumen.map((r) => {
    const t: Record<string, number | null> = {};
    let hueco = null;
    for (const e of ESLABONES) {
      const p = seq.picos.find((p) => p.saque === r.saque && p.serie === e);
      t[e] = p && !p.censurado ? p.t_rel_impacto_ms : null;
      if (p?.censurado && p.hueco_ini_ms !== null && p.hueco_fin_ms !== null) hueco = { ini: p.hueco_ini_ms, fin: p.hueco_fin_ms };
    }
    return {
      id: `s${r.saque}`, etiqueta: `Saque ${r.saque}`, t, hueco, tau: r.tau_kendall,
      desfase: r.desfase_total_ms, n_eslabones: r.n_eslabones, orden: r.orden_observado, retraso: r.retraso_codo_ms,
    };
  });
  for (const k of seq.kinovea) {
    filas.push({
      id: `k${k.saque}`, etiqueta: `Kinovea S${k.saque}`,
      t: { rodilla: k.t_rodilla_ms, cadera: k.t_cadera_ms, codo: k.t_codo_ms, muneca: k.t_muneca_ms },
      tau: k.tau_kendall, desfase: k.desfase_total_ms, n_eslabones: 4, orden: k.orden_observado, retraso: k.retraso_codo_ms,
    });
  }
  const [sel, setSel] = useState(filas[0]?.id);
  const W = 760, izq = 110, der = 20, fila = 42, top = 34;
  const H = top + fila * filas.length + 34;
  const x = (v: number) => izq + ((v - T0) / (T1 - T0)) * (W - izq - der);
  const actual = filas.find((f) => f.id === sel) ?? filas[0];

  return (
    <div className="grid g2" style={{ gridTemplateColumns: "minmax(0, 1.7fr) minmax(0, 1fr)" }}>
      <div className="card">
        <div className="leyenda" style={{ marginBottom: 6 }}>
          {ESLABONES.map((e) => (
            <span key={e}><i style={{ background: COLOR[e] }} />{NOMBRE_ESLABON[e]}</span>
          ))}
          <span><i style={{ background: "repeating-linear-gradient(45deg,#f3c7ad 0 3px,#fff 3px 6px)" }} />Codo sin datos</span>
        </div>
        <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img"
          aria-label="Tiempo de pico de cada eslabón respecto al impacto, por saque">
          {[-250, -200, -150, -100, -50, 0].map((t) => (
            <g key={t}>
              <line x1={x(t)} x2={x(t)} y1={top - 8} y2={H - 28} stroke={t === 0 ? "#142033" : "#e2e8f0"} strokeDasharray={t === 0 ? "4 3" : undefined} />
              <text x={x(t)} y={H - 10} fontSize="12" textAnchor="middle" fill="#8090a6">{t} ms</text>
            </g>
          ))}
          <text x={x(0) - 4} y={top - 14} fontSize="12" textAnchor="end" fill="#142033">impacto</text>
          {filas.map((f, i) => {
            const y = top + i * fila + fila / 2;
            const activo = f.id === sel;
            return (
              <g key={f.id} onClick={() => setSel(f.id)} style={{ cursor: "pointer" }}>
                <rect x={0} y={y - fila / 2 + 2} width={W} height={fila - 4} rx="6" fill={activo ? "#dbe7ff" : "transparent"} />
                <text x={8} y={y + 4} fontSize="13" fontWeight={activo ? 700 : 500} fill="#142033">{f.etiqueta}</text>
                {f.hueco && (
                  <rect x={x(Math.max(T0, f.hueco.ini))} y={y - 9} height={18}
                    width={x(Math.min(T1, f.hueco.fin)) - x(Math.max(T0, f.hueco.ini))}
                    fill="url(#rayas)" stroke="#e2733a" strokeOpacity="0.5" rx="3">
                    <title>Codo: pico en un hueco de datos ({fmt(f.hueco.ini, 0)} a {fmt(f.hueco.fin, 0)} ms), no medible</title>
                  </rect>
                )}
                {ESLABONES.map((e, j) => {
                  const t = f.t[e];
                  if (t === null || t === undefined) return null;
                  return (
                    <circle key={e} cx={x(t)} cy={y + (j - 1.5) * 3} r="7" fill={COLOR[e]} stroke="#fff" strokeWidth="1.5">
                      <title>{NOMBRE_ESLABON[e]}: {fmt(t, 0)} ms</title>
                    </circle>
                  );
                })}
              </g>
            );
          })}
          <defs>
            <pattern id="rayas" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
              <rect width="6" height="6" fill="#fff" />
              <rect width="3" height="6" fill="#f3c7ad" />
            </pattern>
          </defs>
        </svg>
        <p className="nota">Haz clic en una fila para ver el detalle. Picos a ≤ 9 ms (un fotograma) cuentan como simultáneos.</p>
      </div>
      <div className="card">
        <h3 style={{ margin: "0 0 4px" }}>{actual.etiqueta}</h3>
        <p style={{ margin: "0 0 14px", color: "var(--ink-2)" }}>{orden(actual.orden)}</p>
        <table className="tabla">
          <tbody>
            {ESLABONES.map((e) => (
              <tr key={e}>
                <td><span style={{ color: COLOR[e] }}>●</span> {NOMBRE_ESLABON[e]}</td>
                <td className="num">{actual.t[e] === null ? <span className="badge av">no medible</span> : `${fmt(actual.t[e], 0)} ms`}</td>
              </tr>
            ))}
            <tr><td>τ de Kendall</td><td className="num"><b>{fmt(actual.tau, 2)}</b>{actual.n_eslabones < 4 && " (3 eslabones)"}</td></tr>
            <tr><td>Desfase rodilla → muñeca</td><td className="num"><b>{fmt(actual.desfase, 0)} ms</b></td></tr>
            <tr><td>Retraso del codo</td><td className="num">{actual.retraso === null ? "—" : `+${fmt(actual.retraso, 0)} ms`}</td></tr>
          </tbody>
        </table>
        {actual.hueco && (
          <p className="nota">
            El brazo apunta a la cámara y el control de calidad borra el tramo de {fmt(actual.hueco.ini, 0)} a{" "}
            {fmt(actual.hueco.fin, 0)} ms: el pico real del codo puede estar dentro, así que no entra en el orden ni en τ.
          </p>
        )}
      </div>
    </div>
  );
}
