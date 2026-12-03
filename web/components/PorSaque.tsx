"use client";
import { useState } from "react";
import type { Resultados } from "@/lib/data";
import { BAJA_CONFIANZA, FASES, NOMBRES, decimales, fmt } from "@/lib/format";

const COL_FASE: Record<string, string> = {
  preparacion: "#8fb3ec", carga: "#2f7bd8", aceleracion: "#0b3d91", seguimiento: "#8090a6",
};
const MOSTRAR = [
  "flexion_max_rodilla_deg", "extension_rodilla_empuje_deg", "flexion_codo_impacto_deg",
  "omega_ext_rodilla_rad_s", "rapidez_pico_muneca_m_s", "desfase_rodilla_muneca_ms",
  "tau_proximo_distal", "retraso_codo_piernas_ms", "altura_contacto_m", "elevacion_max_com_m",
  "error_jacobiano_pct",
];

export default function PorSaque({ res, videos }: { res: Resultados; videos: string[] }) {
  const [n, setN] = useState(1);
  const s = res.saques.find((x) => x.saque === n) ?? res.saques[0];
  const total = Object.values(s.fases_ms).reduce<number>((a, b) => a + (b ?? 0), 0);
  const video = videos.find((v) => v.endsWith(`saque${n}.mp4`));

  return (
    <>
      <div className="fila">
        <div className="seg" role="group" aria-label="Elegir saque">
          {res.saques.map((x) => (
            <button key={x.saque} aria-pressed={x.saque === n} onClick={() => setN(x.saque)}>Saque {x.saque}</button>
          ))}
        </div>
        <span className="nota" style={{ margin: 0 }}>Impacto a los {fmt(s.t_impacto_s, 1)} s del video</span>
      </div>
      <div className="grid g2">
        <div className="card">
          <h3 style={{ margin: "0 0 10px" }}>Métricas del saque {n}</h3>
          <div className="scroll">
            <table className="tabla">
              <thead>
                <tr><th>Métrica</th><th className="num">Saque {n}</th><th className="num">Media ± DE</th></tr>
              </thead>
              <tbody>
                {MOSTRAR.map((m) => {
                  const st = res.resumen[m];
                  if (!st) return null;
                  const d = decimales(st.unidad, m);
                  const v = s.metricas[m];
                  return (
                    <tr key={m}>
                      <td>
                        {NOMBRES[m] ?? m}
                        {BAJA_CONFIANZA.has(m) && <> <span className="badge av">exploratorio</span></>}
                      </td>
                      <td className="num"><b>{v === null ? "no medible" : `${fmt(v, d)} ${st.unidad}`}</b></td>
                      <td className="num">{fmt(st.media, d)} ± {fmt(st.de, d)}{st.n < res.n_saques && ` (n = ${st.n})`}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {n === 1 && (
            <p className="nota">La rapidez pico de la muñeca del saque 1 (11.4 m/s) es probablemente un artefacto: el brazo
              de golpeo se pierde cerca del impacto.</p>
          )}
        </div>
        <div className="grid" style={{ alignContent: "start" }}>
          <div className="card">
            <h3 style={{ margin: "0 0 6px" }}>Fases</h3>
            <div className="fases" aria-hidden>
              {Object.entries(s.fases_ms).map(([f, ms]) => ms ? (
                <div key={f} style={{ width: `${(100 * ms) / total}%`, background: COL_FASE[f] }} title={`${FASES[f]}: ${fmt(ms, 0)} ms`}>
                  {ms > 350 ? FASES[f] : ""}
                </div>
              ) : null)}
            </div>
            <div className="leyenda">
              {Object.entries(s.fases_ms).map(([f, ms]) => (
                <span key={f}><i style={{ background: COL_FASE[f] }} />{FASES[f]} {fmt(ms, 0)} ms</span>
              ))}
            </div>
          </div>
          {video && (
            <div className="card">
              <h3 style={{ margin: "0 0 10px" }}>Video con esqueleto (cámara lenta ×4)</h3>
              <video key={video} src={`data/videos/${video}`} controls muted playsInline preload="metadata"
                style={{ width: "100%", borderRadius: 8, background: "#000", maxHeight: 520 }} />
            </div>
          )}
        </div>
      </div>
    </>
  );
}
