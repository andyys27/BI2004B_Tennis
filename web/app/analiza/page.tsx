"use client";
import { useEffect, useRef, useState } from "react";
import { NOMBRES, decimales, fmt } from "@/lib/format";
import { guardar, jugadores, pendiente } from "@/lib/historial";
import GraficasAnalisis, { type Curvas } from "@/components/GraficasAnalisis";
import ReporteTexto from "@/components/ReporteTexto";

const WORKER = (process.env.NEXT_PUBLIC_WORKER_URL ?? "").replace(/\/$/, "");
const UNIDAD: Record<string, string> = {
  flexion_max_rodilla_deg: "°", flexion_codo_impacto_deg: "°", inclinacion_tronco_impacto_deg: "°",
  rapidez_pico_muneca_m_s: "m/s", omega_ext_rodilla_rad_s: "rad/s", altura_contacto_m: "m",
  desfase_rodilla_muneca_ms: "ms", tau_proximo_distal: "", retraso_codo_piernas_ms: "ms",
};
// Validación con los videos del protocolo (docs/pipeline_web.md): sin estampas, estas son orientativas.
const ORIENTATIVA = new Set([
  "flexion_codo_impacto_deg", "rapidez_pico_muneca_m_s", "omega_ext_rodilla_rad_s", "altura_contacto_m",
  "desfase_rodilla_muneca_ms", "tau_proximo_distal", "retraso_codo_piernas_ms", "inclinacion_tronco_impacto_deg",
]);

type Stat = { media: number | null; de: number | null; n: number };
type SaqueWeb = { saque: number; t_impacto_s: number; fases_ms: Record<string, number | null>;
  metricas: Record<string, number | null>;
  secuencia: { orden_observado: string; picos_ms?: Record<string, number | null>; no_medibles: string[] };
  curvas?: Curvas };
type ResWeb = { n_saques: number; sujeto?: { estatura_m?: number; masa_kg?: number; mano?: string }; resumen: Record<string, Stat>; saques: SaqueWeb[];
  literatura: { fuente: string; comparaciones: { metrica: string; usuario: number | null; referencia: number;
    de_referencia: number; diferencia_en_de: number | null }[] };
  avisos: string[]; limitaciones: string[]; calidad: Record<string, number | null>; video_control?: string };
type Estado = { estado: "en_cola" | "procesando" | "listo" | "error"; mensaje: string; resultados?: ResWeb };

export default function Analiza() {
  const [file, setFile] = useState<File | null>(null);
  const [estatura, setEstatura] = useState("1.70");
  const [masa, setMasa] = useState("65");
  const [mano, setMano] = useState("der");
  const [ok, setOk] = useState(false);
  const [jugador, setJugador] = useState("");
  const [codigo, setCodigo] = useState("");
  const [cfg, setCfg] = useState<{ requiere_codigo: boolean; limite_dia: number } | null>(null);
  const [conocidos, setConocidos] = useState<string[]>([]);
  const [guardado, setGuardado] = useState(false);
  const [subida, setSubida] = useState<number | null>(null);
  const [id, setId] = useState<string | null>(null);
  const [est, setEst] = useState<Estado | null>(null);
  const [error, setError] = useState<string | null>(null);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    const q = new URLSearchParams(window.location.search).get("id");
    if (q) setId(q);
    setConocidos(jugadores());
    if (WORKER) fetch(`${WORKER}/config`).then((r) => r.json()).then(setCfg).catch(() => {});
  }, []);

  useEffect(() => {
    if (!id || !WORKER) return;
    const poll = async () => {
      try {
        const r = await fetch(`${WORKER}/trabajos/${id}`);
        const j = await r.json();
        if (!r.ok) throw new Error(j.detail ?? "Error al consultar el trabajo");
        setEst(j);
        if (j.estado === "listo" || j.estado === "error") timer.current && clearInterval(timer.current);
        const nombre = pendiente(id);
        if (j.estado === "listo" && j.resultados && nombre) {
          guardar({ id, jugador: nombre, fecha: new Date().toISOString(),
            resultados: { n_saques: j.resultados.n_saques, resumen: j.resultados.resumen, avisos: j.resultados.avisos } });
          setGuardado(true);
        }
      } catch (e) {
        setError((e as Error).message);
        timer.current && clearInterval(timer.current);
      }
    };
    poll();
    timer.current = setInterval(poll, 3000);
    return () => { timer.current && clearInterval(timer.current); };
  }, [id]);

  function enviar(e: React.FormEvent) {
    e.preventDefault();
    if (!file) return;
    setError(null);
    const fd = new FormData();
    fd.append("video", file);
    fd.append("estatura_m", estatura);
    fd.append("masa_kg", masa);
    fd.append("mano", mano);
    fd.append("consentimiento", ok ? "si" : "");
    fd.append("codigo", codigo);          // el nombre del jugador NO se envía
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${WORKER}/trabajos`);
    xhr.upload.onprogress = (ev) => ev.lengthComputable && setSubida(ev.loaded / ev.total);
    xhr.onload = () => {
      setSubida(null);
      try {
        const j = JSON.parse(xhr.responseText);
        if (xhr.status >= 400) throw new Error(j.detail ?? "No se pudo subir el video");
        if (jugador.trim()) pendiente(j.id, jugador.trim());
        setId(j.id);
        window.history.replaceState(null, "", `?id=${j.id}`);
      } catch (err) {
        setError((err as Error).message);
      }
    };
    xhr.onerror = () => { setSubida(null); setError("No se pudo conectar con el servicio de análisis."); };
    xhr.send(fd);
  }

  const res = est?.resultados;
  return (
    <>
      <nav className="nav" aria-label="Navegación">
        <div className="wrap">
          <a className="marca" href="./"><b>SAQUE</b> KICK <span>2D</span></a>
          <div className="links"><a className="l" href="./">Resultados del estudio</a>
            <a className="l" href="historial">Mi historial</a></div>
        </div>
      </nav>
      <header className="hero" style={{ padding: "40px 0" }}>
        <div className="wrap">
          <div className="eti">Análisis de tu saque · versión preliminar</div>
          <h1 style={{ fontSize: "clamp(28px,4vw,42px)" }}>Analiza tu saque</h1>
          <p>Sube un video grabado de perfil y obtén ángulos, fases y secuencia de tu saque. Usa una cámara y no
            requiere marcadores, así que es menos preciso que el estudio del protocolo.</p>
        </div>
      </header>

      <main className="wrap">
        {!WORKER && (
          <section className="sec"><div className="aviso">El servicio de análisis todavía no está configurado
            (falta <code>NEXT_PUBLIC_WORKER_URL</code>). Ver <code>worker/README.md</code>.</div></section>
        )}

        {WORKER && !id && (
          <section className="sec">
            <div className="grid g2">
              <form className="card" onSubmit={enviar}>
                <h3 style={{ marginTop: 0 }}>Tus datos y tu video</h3>
                <div className="form">
                  <label>Video del saque
                    <input type="file" accept="video/*" required onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
                  </label>
                  <label>Jugador (opcional, solo se guarda en este navegador)
                    <input type="text" list="jugadores" maxLength={60} value={jugador} placeholder="Para tu historial"
                      onChange={(e) => setJugador(e.target.value)} />
                    <datalist id="jugadores">{conocidos.map((j) => <option key={j} value={j} />)}</datalist>
                  </label>
                  {cfg?.requiere_codigo && (
                    <label>Código de acceso
                      <input type="text" required value={codigo} onChange={(e) => setCodigo(e.target.value)} />
                    </label>
                  )}
                  <label>Estatura (m)
                    <input type="number" step="0.01" min="1" max="2.3" required value={estatura} onChange={(e) => setEstatura(e.target.value)} />
                  </label>
                  <label>Masa (kg)
                    <input type="number" step="0.5" min="25" max="200" required value={masa} onChange={(e) => setMasa(e.target.value)} />
                  </label>
                  <label>Mano de golpeo
                    <select value={mano} onChange={(e) => setMano(e.target.value)}>
                      <option value="der">Derecha</option><option value="izq">Izquierda</option>
                    </select>
                  </label>
                  <label className="check">
                    <input type="checkbox" checked={ok} onChange={(e) => setOk(e.target.checked)} required />
                    <span>Soy la persona del video (o tengo su autorización, y la de su tutor si es menor de edad) y acepto
                      que se procese. El video original se borra al terminar el análisis y los resultados se borran a los 7 días.</span>
                  </label>
                </div>
                <button className="btn solid" type="submit" disabled={!file || !ok || subida !== null}>
                  {subida !== null ? `Subiendo… ${Math.round(subida * 100)} %` : "Analizar mi saque ›"}
                </button>
                {error && <p className="aviso" style={{ marginTop: 12 }}>{error}</p>}
              </form>
              <div className="card cta">
                <h3 style={{ marginTop: 0 }}>Cómo grabar</h3>
                <ol>
                  <li>Cámara fija en tripié, a la altura de la cadera, a 3–4 m.</li>
                  <li>De <b>perfil</b>: la cámara perpendicular a la línea de fondo.</li>
                  <li>Todo el cuerpo en el cuadro, de la cabeza a los pies, durante todo el saque.</li>
                  <li>La mayor frecuencia posible: 120 o 240 fps (cámara lenta del celular).</li>
                  <li>Buena luz; máximo 2 minutos y 300 MB.</li>
                </ol>
              </div>
            </div>
          </section>
        )}

        {id && est && est.estado !== "listo" && (
          <section className="sec">
            <div className="card">
              <span className={`badge ${est.estado === "error" ? "no" : "neu"}`}>
                {est.estado === "en_cola" ? "En cola" : est.estado === "procesando" ? "Procesando" : "Error"}
              </span>
              <p>{est.mensaje}</p>
              {est.estado !== "error" && <p className="nota">Suele tardar 6–7 minutos. Puedes guardar este enlace y volver después.</p>}
              {est.estado === "error" && <a className="btn solid" href="analiza">Intentar con otro video ›</a>}
            </div>
          </section>
        )}
        {id && error && <section className="sec"><p className="aviso">{error}</p></section>}

        {res && (
          <>
            <section className="sec">
              <h2>Tus resultados</h2>
              {guardado && <p className="nota">Guardado en tu historial (<a href="historial">ver historial</a>).</p>}
              <p className="bajada">{res.n_saques} saque(s) detectado(s). Las métricas marcadas como orientativas son
                poco precisas sin marcadores.</p>
              {res.avisos.length > 0 && <div className="aviso" style={{ marginBottom: 16 }}>{res.avisos.join(" · ")}</div>}
              <div className="card scroll">
                <table className="tabla">
                  <thead><tr><th>Métrica</th><th className="num">Media ± DE</th>
                    {res.saques.map((s) => <th key={s.saque} className="num">S{s.saque}</th>)}</tr></thead>
                  <tbody>
                    {Object.entries(res.resumen).map(([k, st]) => {
                      const u = UNIDAD[k] ?? "";
                      const d = decimales(u, k);
                      return (
                        <tr key={k}>
                          <td>{NOMBRES[k] ?? k}{ORIENTATIVA.has(k) && <> <span className="badge av">orientativa</span></>}</td>
                          <td className="num"><b>{fmt(st.media, d)}</b>{st.de !== null && ` ± ${fmt(st.de, d)}`} {u}</td>
                          {res.saques.map((s) => <td key={s.saque} className="num">{fmt(s.metricas[k], d)}</td>)}
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </section>
            <section className="sec sec-reporte">
              <h2 className="no-print">Tu reporte</h2>
              <p className="bajada no-print">Lo que dicen tus resultados, explicado sin tecnicismos, para ti y tu entrenador.</p>
              <ReporteTexto res={res} id={id!} jugador={id ? pendiente(id) : null}
                videoUrl={res.video_control ? `${WORKER}/trabajos/${id}/video` : undefined} />
            </section>
            <section className="sec">
              <h2>Gráficas</h2>
              <p className="bajada">Curvas alrededor del impacto (0 ms). Comparación con {res.literatura.fuente}.</p>
              <GraficasAnalisis saques={res.saques} comparaciones={res.literatura.comparaciones} />
            </section>
            {res.video_control && (
              <section className="sec">
                <h2>Video de control</h2>
                <div className="card"><video src={`${WORKER}/trabajos/${id}/video`} controls muted playsInline
                  style={{ width: "100%", maxHeight: 560, background: "#000", borderRadius: 8 }} /></div>
              </section>
            )}
            <section className="sec">
              <div className="card"><h3 style={{ marginTop: 0 }}>Limitaciones</h3>
                <ul>{res.limitaciones.map((l) => <li key={l}>{l}</li>)}</ul></div>
            </section>
          </>
        )}
      </main>
      <footer><div className="wrap legal">PROYECTO ACADÉMICO · NO ES UN SITIO OFICIAL · ANÁLISIS TÉCNICO, NO ES UN DIAGNÓSTICO</div></footer>
    </>
  );
}
