"use client";
// Reporte para el entrenador: texto en lenguaje común (lib/reporte.ts), gráficas, fotos del video de control,
// puntos fuertes / a trabajar con ejercicios, tabla por saque, comparación con la sesión anterior y notas.
// Al imprimir solo sale este bloque (ver .reporte-print en globals.css).
import { useEffect, useMemo, useState } from "react";
import { fmt, NOMBRES } from "@/lib/format";
import { leer } from "@/lib/historial";
import {
  diagnostico, generarReporte, mejorSaque, ordenCorrecto, reporteComoTexto,
  type ResReporte, type Saque,
} from "@/lib/reporte";

const CONF = {
  alta: { clase: "ok", texto: "confiable" },
  media: { clase: "neu", texto: "aproximado" },
  baja: { clase: "av", texto: "orientativo" },
} as const;
const COLOR: Record<string, string> = { rodilla: "#0b3d91", cadera: "#2f7bd8", codo: "#e2733a", muneca: "#18794e" };
const NOMBRE: Record<string, string> = { rodilla: "Rodilla", cadera: "Cadera", codo: "Codo", muneca: "Muñeca" };
const AZUL = "#0039a6", GRIS = "#8090a6", REJILLA = "#eef2f8";

type Props = { res: ResReporte & { calidad?: Record<string, number | null> }; id: string; videoUrl?: string; jugador?: string | null };

// ---------------------------------------------------------------- gráficas SVG

function RodillaRango({ r }: { r: ResReporte }) {
  const c = r.literatura.comparaciones.find((x) => x.metrica === "flexion_max_rodilla_deg");
  const vals = r.saques.map((s) => [s.saque, s.metricas.flexion_max_rodilla_deg] as const)
    .filter((x): x is readonly [number, number] => x[1] !== null && x[1] !== undefined);
  if (!vals.length) return null;
  const W = 560, H = 96, l = 20, rr = 20, lo = 30, hi = 110;
  const x = (v: number) => l + ((Math.min(hi, Math.max(lo, v)) - lo) / (hi - lo)) * (W - l - rr);
  const m = vals.reduce((a, b) => a + b[1], 0) / vals.length;
  return (
    <figure className="fig">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Flexión de rodilla por saque frente a la referencia">
        {[40, 60, 80, 100].map((v) => <g key={v}><line x1={x(v)} x2={x(v)} y1={18} y2={62} stroke={REJILLA} />
          <text x={x(v)} y={78} fontSize="11" fill={GRIS} textAnchor="middle">{v}°</text></g>)}
        {c && <rect x={x(c.referencia - c.de_referencia)} width={x(c.referencia + c.de_referencia) - x(c.referencia - c.de_referencia)}
          y={26} height={28} fill="#dfe8f7" />}
        {c && <line x1={x(c.referencia)} x2={x(c.referencia)} y1={22} y2={58} stroke={GRIS} strokeDasharray="3 3" />}
        <line x1={x(m)} x2={x(m)} y1={16} y2={64} stroke={AZUL} strokeWidth={2} />
        {vals.map(([s, v]) => <g key={s}><circle cx={x(v)} cy={40} r={6} fill={AZUL} fillOpacity={0.75} stroke="#fff" />
          <text x={x(v)} y={14} fontSize="10" fill={AZUL} textAnchor="middle">S{s}</text></g>)}
        <text x={W - rr} y={94} fontSize="10" fill={GRIS} textAnchor="end">0° = pierna estirada</text>
      </svg>
      <figcaption>Flexión de rodilla en el trofeo. Puntos: cada saque; línea azul: promedio; franja gris: rango habitual
        en tenistas{c ? ` (${fmt(c.referencia, 0)}° ± ${fmt(c.de_referencia, 0)}°)` : ""}.</figcaption>
    </figure>
  );
}

function SecuenciaPorSaque({ saques }: { saques: Saque[] }) {
  const filas = saques.filter((s) => s.secuencia.picos_ms && Object.values(s.secuencia.picos_ms).some((v) => v !== null));
  if (!filas.length) return null;
  const W = 560, fila = 26, top = 8, l = 46, rr = 14, H = top + filas.length * fila + 30, t0 = -500, t1 = 0;
  const x = (v: number) => l + ((Math.min(t1, Math.max(t0, v)) - t0) / (t1 - t0)) * (W - l - rr);
  return (
    <figure className="fig">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Momento del pico de cada articulación por saque">
        {[-500, -400, -300, -200, -100, 0].map((v) => <g key={v}>
          <line x1={x(v)} x2={x(v)} y1={top} y2={H - 24} stroke={v === 0 ? GRIS : REJILLA} />
          <text x={x(v)} y={H - 10} fontSize="11" fill={GRIS} textAnchor="middle">{v === 0 ? "impacto" : `${v} ms`}</text></g>)}
        {filas.map((s, i) => {
          const y = top + i * fila + fila / 2, ok = ordenCorrecto(s);
          return (
            <g key={s.saque}>
              <text x={4} y={y + 4} fontSize="11" fill={ok === false ? "#b42318" : "#142033"}>S{s.saque}{ok === false ? " ✗" : ok ? " ✓" : ""}</text>
              <line x1={l} x2={W - rr} y1={y} y2={y} stroke={REJILLA} />
              {Object.entries(s.secuencia.picos_ms!).map(([k, v]) => v === null ? null :
                <circle key={k} cx={x(v)} cy={y} r={6} fill={COLOR[k] ?? GRIS} stroke="#fff" />)}
            </g>
          );
        })}
      </svg>
      <figcaption>
        Cuándo alcanza su máxima velocidad cada parte del cuerpo antes del impacto:{" "}
        {Object.entries(NOMBRE).map(([k, n]) => <span key={k} className="ley"><i style={{ background: COLOR[k] }} />{n}</span>)}.
        Lo ideal es que los puntos vayan de izquierda a derecha en ese orden, con la muñeca al final. ✓ = orden correcto.
      </figcaption>
    </figure>
  );
}

function FasesPorSaque({ saques }: { saques: Saque[] }) {
  const F: [string, string, string][] = [["carga", "Carga", "#9fb7e0"], ["aceleracion", "Aceleración", AZUL], ["seguimiento", "Seguimiento", "#c9d3e3"]];
  const tot = (s: Saque) => F.reduce((a, [k]) => a + (s.fases_ms[k] ?? 0), 0);
  const max = Math.max(...saques.map(tot));
  if (!max) return null;
  const W = 560, fila = 24, l = 34, H = saques.length * fila + 24;
  const sx = (v: number) => (v / max) * (W - l - 50);
  return (
    <figure className="fig">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Duración de las fases por saque">
        {saques.map((s, i) => {
          let acc = l;
          const y = i * fila + 4;
          return (
            <g key={s.saque}>
              <text x={0} y={y + 13} fontSize="11" fill="#142033">S{s.saque}</text>
              {F.map(([k, , c]) => {
                const w = sx(s.fases_ms[k] ?? 0); const r = <rect key={k} x={acc} y={y} width={w} height={17} fill={c} />;
                acc += w; return r;
              })}
              <text x={acc + 6} y={y + 13} fontSize="11" fill={GRIS}>{fmt(tot(s) / 1000, 2)} s</text>
            </g>
          );
        })}
      </svg>
      <figcaption>Ritmo de cada saque, desde que empieza a flexionar hasta el final del seguimiento:{" "}
        {F.map(([k, n, c]) => <span key={k} className="ley"><i style={{ background: c }} />{n}</span>)}.
        Barras parecidas = ritmo constante.</figcaption>
    </figure>
  );
}

function BarrasPorSaque({ saques, k, titulo, unidad, dec, mejor }: { saques: Saque[]; k: string; titulo: string; unidad: string; dec: number; mejor: number | null }) {
  const v = saques.map((s) => ({ s: s.saque, v: s.metricas[k] })).filter((x): x is { s: number; v: number } => x.v !== null && x.v !== undefined);
  if (!v.length) return null;
  const W = 260, H = 130, b = 22, t = 18, max = Math.max(...v.map((x) => x.v)) * 1.1, m = v.reduce((a, x) => a + x.v, 0) / v.length;
  const bw = (W - 10) / v.length;
  const y = (val: number) => H - b - (val / max) * (H - b - t);
  return (
    <figure className="fig mini">
      <div className="mini-t">{titulo}</div>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={titulo}>
        {v.map((x, i) => <g key={x.s}>
          <rect x={5 + i * bw + bw * 0.18} width={bw * 0.64} y={y(x.v)} height={H - b - y(x.v)} fill={x.s === mejor ? "#18794e" : "#9fb7e0"} />
          <text x={5 + i * bw + bw / 2} y={y(x.v) - 4} fontSize="10" fill="#142033" textAnchor="middle">{fmt(x.v, dec)}</text>
          <text x={5 + i * bw + bw / 2} y={H - 6} fontSize="10" fill={GRIS} textAnchor="middle">S{x.s}</text></g>)}
        <line x1={4} x2={W - 4} y1={y(m)} y2={y(m)} stroke={AZUL} strokeDasharray="4 3" />
      </svg>
      <figcaption>{unidad}; línea: promedio {fmt(m, dec)}</figcaption>
    </figure>
  );
}

// ---------------------------------------------------------------- fotos del video de control

function useFotos(videoUrl: string | undefined, tiempos: { clave: string; t: number }[]) {
  const [fotos, setFotos] = useState<Record<string, string>>({});
  const [fallo, setFallo] = useState(false);
  const firma = tiempos.map((x) => `${x.clave}:${x.t.toFixed(3)}`).join("|");
  useEffect(() => {
    if (!videoUrl || !tiempos.length) return;
    let vivo = true;
    const v = document.createElement("video");
    v.crossOrigin = "anonymous"; v.muted = true; v.preload = "auto"; v.src = videoUrl;
    const cv = document.createElement("canvas");
    const buscar = (t: number) => new Promise<void>((ok, mal) => {
      const listo = () => { v.removeEventListener("seeked", listo); ok(); };
      v.addEventListener("seeked", listo);
      v.addEventListener("error", () => mal(new Error("video")), { once: true });
      v.currentTime = Math.max(0, Math.min(t, (v.duration || t) - 0.01));
    });
    (async () => {
      try {
        await new Promise<void>((ok, mal) => { v.onloadeddata = () => ok(); v.onerror = () => mal(new Error("video")); });
        const esc = Math.min(1, 480 / Math.max(v.videoWidth, v.videoHeight));
        cv.width = Math.round(v.videoWidth * esc); cv.height = Math.round(v.videoHeight * esc);
        const out: Record<string, string> = {};
        for (const { clave, t } of tiempos) {
          await buscar(t);
          cv.getContext("2d")!.drawImage(v, 0, 0, cv.width, cv.height);
          out[clave] = cv.toDataURL("image/jpeg", 0.82);
          if (vivo) setFotos({ ...out });
        }
      } catch { if (vivo) setFallo(true); }
    })();
    return () => { vivo = false; v.removeAttribute("src"); v.load(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [videoUrl, firma]);
  return { fotos, fallo };
}

// ---------------------------------------------------------------- reporte

const CLAVES_TABLA: [string, string, number][] = [
  ["flexion_max_rodilla_deg", "Rodilla trofeo (°)", 0], ["flexion_codo_impacto_deg", "Codo impacto (°)", 0],
  ["rapidez_pico_muneca_m_s", "Muñeca (m/s)", 1], ["altura_contacto_m", "Contacto (m)", 2],
  ["desfase_rodilla_muneca_ms", "Rodilla→muñeca (ms)", 0],
];
const CLAVES_EVOL: [string, number, boolean][] = [  // métrica, decimales, ¿más es mejor?
  ["flexion_max_rodilla_deg", 0, true], ["rapidez_pico_muneca_m_s", 1, true], ["omega_ext_rodilla_rad_s", 1, true],
  ["altura_contacto_m", 2, true], ["flexion_codo_impacto_deg", 0, false],
];

export default function ReporteTexto({ res, id, videoUrl, jugador }: Props) {
  const secs = useMemo(() => generarReporte(res), [res]);
  const diag = useMemo(() => diagnostico(res), [res]);
  const mejor = useMemo(() => mejorSaque(res), [res]);
  const [copiado, setCopiado] = useState(false);
  const [notas, setNotas] = useState("");
  const [fecha, setFecha] = useState("");
  const [previa, setPrevia] = useState<ReturnType<typeof leer>[number] | null>(null);
  const claveNotas = `saque-notas-${id}`;

  useEffect(() => {
    setNotas(localStorage.getItem(claveNotas) ?? "");
    setFecha(new Date().toLocaleDateString("es-MX", { day: "numeric", month: "long", year: "numeric" }));
    if (jugador) {
      const ses = leer().filter((s) => s.jugador === jugador && s.id !== id).sort((a, b) => b.fecha.localeCompare(a.fecha));
      setPrevia(ses[0] ?? null);
    }
  }, [claveNotas, id, jugador]);

  const sm = res.saques.find((s) => s.saque === mejor);
  const tiempos = useMemo(() => {
    const t: { clave: string; t: number }[] = [];
    if (sm && "t_impacto_s" in sm) {
      const ti = (sm as Saque & { t_impacto_s: number }).t_impacto_s;
      const acel = sm.fases_ms.aceleracion;
      if (acel) t.push({ clave: "trofeo", t: ti - acel / 1000 });
      t.push({ clave: "impacto", t: ti });
    }
    return t;
  }, [sm]);
  const { fotos, fallo } = useFotos(videoUrl, tiempos);

  async function copiar() {
    const extra = ["\n\nPUNTOS FUERTES", ...diag.fuertes.map((p) => `- ${p.titulo}: ${p.detalle}`),
      "\nA TRABAJAR", ...diag.trabajar.map((p) => `- ${p.titulo}: ${p.detalle}` + (p.ejercicios ? `\n  Ejercicios: ${p.ejercicios.join(" ")}` : "")),
      notas ? `\nNOTAS DEL ENTRENADOR\n${notas}` : ""];
    await navigator.clipboard.writeText(reporteComoTexto(secs) + extra.join("\n"));
    setCopiado(true);
    setTimeout(() => setCopiado(false), 2000);
  }

  const resumen = secs[0], cuerpo = secs.slice(1);
  const cal = res.calidad ?? {};

  return (
    <div className="card reporte reporte-print">
      {/* Encabezado */}
      <div className="rep-cab">
        <div>
          <div className="eti">Reporte técnico del saque</div>
          <h2 style={{ margin: "2px 0 4px" }}>{jugador || "Jugador/a"}</h2>
          <div className="nota" style={{ marginTop: 0 }}>
            {fecha} · {res.n_saques} saque{res.n_saques === 1 ? "" : "s"}
            {res.sujeto?.estatura_m ? ` · ${fmt(res.sujeto.estatura_m, 2)} m` : ""}
            {res.sujeto?.masa_kg ? ` · ${fmt(res.sujeto.masa_kg, 0)} kg` : ""}
            {res.sujeto?.mano ? ` · mano ${res.sujeto.mano === "izq" ? "izquierda" : "derecha"}` : ""}
            {cal.fps ? ` · video a ${fmt(cal.fps, 0)} fps` : ""}
          </div>
        </div>
        {mejor !== null && <div className="rep-mejor"><b>Saque de referencia: S{mejor}</b><br />
          <span className="nota">el más rápido con la cadena en orden</span></div>}
      </div>
      {res.avisos.length > 0 && <div className="aviso" style={{ margin: "10px 0" }}>{res.avisos.join(" · ")}</div>}

      {/* Resumen + fuertes / a trabajar */}
      <div className="rep-bloque">
        <h3>{resumen.titulo}</h3>
        {resumen.parrafos.map((p, i) => <p key={i}>{p}</p>)}
      </div>
      <div className="grid g2 rep-bloque">
        <div className="rep-caja ok">
          <h3>Puntos fuertes</h3>
          {diag.fuertes.length ? <ul>{diag.fuertes.map((p) => <li key={p.titulo}><b>{p.titulo}.</b> {p.detalle}</li>)}</ul>
            : <p className="nota">No se identificaron con suficiente confianza.</p>}
        </div>
        <div className="rep-caja av">
          <h3>A trabajar</h3>
          {diag.trabajar.length ? <ol>{diag.trabajar.map((p) => <li key={p.titulo}><b>{p.titulo}.</b> {p.detalle}
            {p.ejercicios && <ul className="ejer">{p.ejercicios.map((e) => <li key={e}>{e}</li>)}</ul>}</li>)}</ol>
            : <p className="nota">Nada destacado en lo que se puede medir con una cámara.</p>}
        </div>
      </div>

      {/* Fotos */}
      {videoUrl && !fallo && tiempos.length > 0 && (
        <div className="rep-bloque">
          <h3>Saque de referencia (S{mejor})</h3>
          <div className="rep-fotos">
            {tiempos.map(({ clave }) => (
              <figure key={clave} className="fig foto">
                {fotos[clave] ? <img src={fotos[clave]} alt={`Saque ${mejor}: ${clave}`} /> : <div className="foto-carga">Cargando imagen…</div>}
                <figcaption>{clave === "trofeo" ? "Posición de trofeo (máxima flexión de rodilla)" : "Impacto con la pelota"}</figcaption>
              </figure>
            ))}
          </div>
        </div>
      )}

      {/* Secciones con gráficas */}
      {cuerpo.map((s) => (
        <div key={s.titulo} className="rep-bloque">
          <h3>{s.titulo} <span className={`badge ${CONF[s.confianza].clase}`}>{CONF[s.confianza].texto}</span></h3>
          {s.parrafos.map((p, i) => <p key={i}>{p}</p>)}
          {s.titulo === "Piernas" && <RodillaRango r={res} />}
          {s.titulo.startsWith("Cadena") && <SecuenciaPorSaque saques={res.saques} />}
          {s.titulo === "Ritmo del saque" && <FasesPorSaque saques={res.saques} />}
          {s.titulo === "Constancia" && (
            <div className="rep-minis">
              <BarrasPorSaque saques={res.saques} k="rapidez_pico_muneca_m_s" titulo="Velocidad de muñeca" unidad="m/s" dec={1} mejor={mejor} />
              <BarrasPorSaque saques={res.saques} k="flexion_max_rodilla_deg" titulo="Flexión de rodilla" unidad="°" dec={0} mejor={mejor} />
              <BarrasPorSaque saques={res.saques} k="altura_contacto_m" titulo="Altura de contacto" unidad="m" dec={2} mejor={mejor} />
            </div>
          )}
        </div>
      ))}

      {/* Tabla por saque */}
      <div className="rep-bloque">
        <h3>Detalle por saque</h3>
        <div className="scroll">
          <table className="tabla">
            <thead><tr><th>Saque</th>{CLAVES_TABLA.map(([, n]) => <th key={n} className="num">{n}</th>)}<th>Cadena</th></tr></thead>
            <tbody>
              {res.saques.map((s) => {
                const ok = ordenCorrecto(s);
                return (
                  <tr key={s.saque} style={s.saque === mejor ? { background: "#e8f5ee" } : undefined}>
                    <td>S{s.saque}{s.saque === mejor ? " ★" : ""}</td>
                    {CLAVES_TABLA.map(([k, , d]) => <td key={k} className="num">{fmt(s.metricas[k], d)}</td>)}
                    <td>{ok === null ? "—" : ok ? "✓ en orden" : "✗ brazo adelantado"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Evolución */}
      {jugador && (
        <div className="rep-bloque">
          <h3>Comparación con la sesión anterior</h3>
          {!previa ? <p className="nota">Es la primera sesión guardada de {jugador} en este navegador. En la próxima aparecerá aquí la comparación.</p> : (
            <>
              <p className="nota" style={{ marginTop: 0 }}>Sesión anterior: {new Date(previa.fecha).toLocaleDateString("es-MX")}.</p>
              <table className="tabla">
                <thead><tr><th>Métrica</th><th className="num">Antes</th><th className="num">Ahora</th><th className="num">Cambio</th></tr></thead>
                <tbody>
                  {CLAVES_EVOL.map(([k, d, masMejor]) => {
                    const a = previa.resultados.resumen[k]?.media ?? null, b = res.resumen[k]?.media ?? null;
                    if (a === null || b === null) return null;
                    const dif = b - a, mejora = Math.abs(dif) < 1e-9 ? null : (dif > 0) === masMejor;
                    return (
                      <tr key={k}>
                        <td>{NOMBRES[k] ?? k}</td><td className="num">{fmt(a, d)}</td><td className="num">{fmt(b, d)}</td>
                        <td className="num" style={{ color: mejora === null ? undefined : mejora ? "#18794e" : "#b42318" }}>
                          {dif > 0 ? "▲ +" : dif < 0 ? "▼ " : ""}{fmt(dif, d)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              <p className="nota">Verde = en la dirección deseada. Cambios pequeños pueden ser solo error de medición.</p>
            </>
          )}
        </div>
      )}

      {/* Notas del entrenador */}
      <div className="rep-bloque">
        <h3>Notas del entrenador</h3>
        <textarea className="no-print rep-notas" rows={5} value={notas} placeholder="Observaciones, objetivos para la próxima sesión… (se guardan en este navegador y salen en el PDF)"
          onChange={(e) => { setNotas(e.target.value); localStorage.setItem(claveNotas, e.target.value); }} />
        <div className="solo-print rep-notas-print">{notas || "\n\n\n"}</div>
      </div>

      <p className="nota">Reporte generado automáticamente a partir de las cifras medidas en el video, con una sola cámara y sin
        marcadores. «Orientativo» = la cifra puede alejarse bastante del valor real. Los ejercicios son sugerencias generales: el
        entrenador decide cuáles aplicar. Análisis técnico con fines educativos, no un diagnóstico.</p>
      <div className="no-print" style={{ display: "flex", gap: 8, marginTop: 12 }}>
        <button type="button" className="btn solid" onClick={() => window.print()}>Imprimir / guardar PDF</button>
        <button type="button" className="btn" onClick={copiar}>{copiado ? "Copiado ✓" : "Copiar texto"}</button>
      </div>
    </div>
  );
}
