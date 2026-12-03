"use client";
import { useEffect, useState } from "react";
import { NOMBRES, decimales, fmt } from "@/lib/format";
import { borrar, leer, type Sesion } from "@/lib/historial";

// Métricas que se comparan entre sesiones (las más confiables sin marcadores van primero).
const METRICAS: [string, string][] = [
  ["flexion_max_rodilla_deg", "°"],
  ["flexion_codo_impacto_deg", "°"],
  ["rapidez_pico_muneca_m_s", "m/s"],
  ["omega_ext_rodilla_rad_s", "rad/s"],
  ["desfase_rodilla_muneca_ms", "ms"],
  ["tau_proximo_distal", ""],
];

function Tendencia({ valores, unidad }: { valores: (number | null)[]; unidad: string }) {
  const v = valores.filter((x): x is number => x !== null);
  if (v.length < 2) return <span className="vacio">—</span>;
  const W = 120, H = 30, min = Math.min(...v), max = Math.max(...v), r = max - min || 1;
  const pts = valores.map((x, i) => x === null ? null : [(i / (valores.length - 1)) * (W - 8) + 4, H - 4 - ((x - min) / r) * (H - 8)])
    .filter((p): p is number[] => p !== null);
  return (
    <svg width={W} height={H} role="img" aria-label={`Tendencia de ${fmt(v[0])} a ${fmt(v[v.length - 1])} ${unidad}`}>
      <polyline points={pts.map((p) => p.join(",")).join(" ")} fill="none" stroke="#0039a6" strokeWidth="2" />
      {pts.map((p, i) => <circle key={i} cx={p[0]} cy={p[1]} r="2.5" fill="#0039a6" />)}
    </svg>
  );
}

export default function Historial() {
  const [ses, setSes] = useState<Sesion[]>([]);
  const [jug, setJug] = useState<string>("");
  useEffect(() => {
    const s = leer();
    setSes(s);
    if (s.length) setJug(s[s.length - 1].jugador);
  }, []);
  const nombres = [...new Set(ses.map((s) => s.jugador))].sort((a, b) => a.localeCompare(b, "es"));
  const mias = ses.filter((s) => s.jugador === jug).sort((a, b) => a.fecha.localeCompare(b.fecha));

  function quitar(id: string) {
    if (!confirm("¿Borrar esta sesión del historial?")) return;
    borrar(id);
    setSes(leer());
  }
  function exportar() {
    const blob = new Blob([JSON.stringify(mias, null, 1)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `historial_${jug.replace(/\W+/g, "_")}.json`;
    a.click();
  }

  return (
    <>
      <nav className="nav" aria-label="Navegación">
        <div className="wrap">
          <a className="marca" href="./"><b>SAQUE</b> KICK <span>2D</span></a>
          <div className="links"><a className="l" href="./">Resultados del estudio</a><a className="l" href="analiza">Analizar un saque</a></div>
        </div>
      </nav>
      <header className="hero" style={{ padding: "40px 0" }}>
        <div className="wrap">
          <div className="eti">Seguimiento por jugador</div>
          <h1 style={{ fontSize: "clamp(28px,4vw,42px)" }}>Mi historial</h1>
          <p>Compara las sesiones de cada jugador. El historial se guarda solo en este navegador: no se sube a
            ningún servidor y se pierde si borras los datos del navegador (puedes exportarlo).</p>
        </div>
      </header>
      <main className="wrap">
        {!ses.length ? (
          <section className="sec"><div className="card cta">
            <p style={{ marginTop: 0 }}>Todavía no hay sesiones. Analiza un saque e indica el nombre del jugador para empezar.</p>
            <a className="btn solid" href="analiza">Analizar un saque ›</a>
          </div></section>
        ) : (
          <section className="sec">
            <div className="fila">
              <div className="seg" role="group" aria-label="Jugador">
                {nombres.map((n) => <button key={n} aria-pressed={n === jug} onClick={() => setJug(n)}>{n}</button>)}
              </div>
              <button className="btn solid" onClick={exportar}>Exportar JSON</button>
            </div>
            <div className="card scroll">
              <table className="tabla compacta">
                <thead>
                  <tr><th>Métrica</th>
                    {mias.map((s) => <th key={s.id} className="num">{new Date(s.fecha).toLocaleDateString("es-MX", { day: "numeric", month: "short", year: "2-digit" })}</th>)}
                    <th>Tendencia</th></tr>
                </thead>
                <tbody>
                  <tr><td>Saques analizados</td>{mias.map((s) => <td key={s.id} className="num">{s.resultados.n_saques}</td>)}<td /></tr>
                  {METRICAS.map(([k, u]) => {
                    const vals = mias.map((s) => s.resultados.resumen[k]?.media ?? null);
                    return (
                      <tr key={k}>
                        <td>{NOMBRES[k] ?? k}{u && ` (${u})`}</td>
                        {vals.map((v, i) => <td key={mias[i].id} className="num">{fmt(v, decimales(u, k))}</td>)}
                        <td><Tendencia valores={vals} unidad={u} /></td>
                      </tr>
                    );
                  })}
                  <tr><td /> {mias.map((s) => (
                    <td key={s.id} className="num"><button className="link" onClick={() => quitar(s.id)}>borrar</button></td>
                  ))}<td /></tr>
                </tbody>
              </table>
              <p className="nota">Sin marcadores, la flexión de rodilla es la métrica más confiable para comparar sesiones;
                las rapideces y la secuencia son orientativas. Compara sesiones grabadas con la misma cámara y posición.</p>
            </div>
          </section>
        )}
      </main>
      <footer><div className="wrap legal">PROYECTO ACADÉMICO · NO ES UN SITIO OFICIAL · ANÁLISIS TÉCNICO, NO ES UN DIAGNÓSTICO</div></footer>
    </>
  );
}
