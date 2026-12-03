import { cargar, type Postura } from "@/lib/data";
import { fmt } from "@/lib/format";
import Literatura from "@/components/Literatura";
import Secuencia from "@/components/Secuencia";
import PorSaque from "@/components/PorSaque";
import Galeria from "@/components/Galeria";

const ARTIC: [string, string][] = [
  ["rodilla", "Rodilla: flexión"],
  ["cadera", "Cadera: flexión (+) / extensión (−)"],
  ["tobillo", "Tobillo: dorsiflexión (+) / plantar (−)"],
  ["codo", "Codo: flexión"],
  ["hombro", "Hombro: elevación brazo–tronco"],
  ["tronco", "Tronco: inclinación (+ adelante)"],
];
const EVENTOS: [string, string][] = [
  ["inicio", "Inicio"],
  ["max_flex_rodilla", "Trofeo (máx. flexión de rodilla)"],
  ["impacto", "Impacto"],
];
const MAGNITUD: Record<string, string> = {
  angulo: "Ángulos", velocidad_angular: "Velocidades angulares", velocidad_lineal: "Velocidades lineales",
};

type FilaK = { nombre: string; angulo?: number; velocidad_angular?: number; velocidad_lineal?: number };

// Una fila por variable y vista; una columna por magnitud (evita repetir la variable en 3 filas).
function kinoveaFilas(vars: { vista: string; variable: string; magnitud: string; error_pct: number | null; cuenta: boolean }[]) {
  const filas = new Map<string, FilaK>();
  for (const v of vars) {
    if (!v.cuenta || v.error_pct === null) continue;
    const base = v.variable.replace(" (modelo J(θ)ω)", "");
    const nombre = (v.variable.includes("J(θ)ω") ? "Muñeca, modelo J(θ)·ω" : base.charAt(0).toUpperCase() + base.slice(1))
      + (v.vista === "lateral" ? " (lat.)" : "");
    const f = filas.get(nombre) ?? { nombre };
    (f as Record<string, unknown>)[v.magnitud] = v.error_pct;
    filas.set(nombre, f);
  }
  return [...filas.values()];
}

function media(xs: number[]) {
  const m = xs.reduce((a, b) => a + b, 0) / xs.length;
  const de = xs.length > 1 ? Math.sqrt(xs.reduce((a, b) => a + (b - m) ** 2, 0) / (xs.length - 1)) : 0;
  return { m, de };
}

// Ángulo por evento: solo valores con confianza alta; si no hay, se marca como confianza baja
// (o «no medible» en rodilla y tobillo, donde el valor sin estampa no es real).
function celda(post: Postura[], art: string, ev: string) {
  const rows = post.filter((p) => p.variable === `theta_anat_${art}` && p.evento === ev);
  const alta = rows.filter((r) => r.confianza === "alta").map((r) => r.valor);
  if (alta.length) {
    const { m, de } = media(alta);
    return <>{fmt(m, 0)} ± {fmt(de, 0)}{alta.length < rows.length && <span className="nota"> (n = {alta.length})</span>}</>;
  }
  if (!rows.length) return "—";
  if (art === "rodilla" || art === "tobillo") return <span className="badge av">no medible</span>;
  const { m, de } = media(rows.map((r) => r.valor));
  return <>{fmt(m, 0)} ± {fmt(de, 0)} <span className="badge av">confianza baja</span></>;
}

export default function Home() {
  const { res, seq, posturas, videos } = cargar();
  const r = res.resumen;
  const sinInv = seq.resumen.filter((s) => s.n_invertidos === 0).length;
  const tauMin = Math.min(...seq.resumen.map((s) => s.tau_kendall));
  const tauOk = seq.resumen.filter((s) => s.tau_kendall >= 0.8).length;
  const lit = res.literatura.comparaciones;
  const rod = lit.find((c) => c.metrica === "flexion_max_rodilla_deg");
  const codo = lit.find((c) => c.metrica === "flexion_codo_impacto_deg");
  const jac = r.error_jacobiano_pct;
  const meta = res.criterio_exito.meta_pct[1];

  const kpis = [
    { k: "Flexión máx. de rodilla (trofeo)", v: fmt(r.flexion_max_rodilla_deg.media), u: "°", s: `± ${fmt(r.flexion_max_rodilla_deg.de)}° · literatura 64.5 ± 9.7°` },
    { k: "Flexión de codo en el impacto", v: fmt(r.flexion_codo_impacto_deg.media), u: "°", s: `± ${fmt(r.flexion_codo_impacto_deg.de)}° (n = ${r.flexion_codo_impacto_deg.n}) · literatura 30.1 ± 15.9°` },
    { k: "Desfase rodilla → muñeca", v: fmt(r.desfase_rodilla_muneca_ms.media, 0), u: "ms", s: `± ${fmt(r.desfase_rodilla_muneca_ms.de, 0)} ms · ${sinInv} de ${res.n_saques} saques sin inversiones` },
    { k: "Error del modelo v = J(θ)·ω", v: fmt(jac.media), u: "%", s: `± ${fmt(jac.de)} % · meta ≤ ${meta} %` },
  ];

  const criterios = [
    {
      n: "Criterio 1", t: "Secuencia próximo-distal",
      res: `${sinInv} de ${res.n_saques} saques sin inversiones; τ ≥ 0.8 en ${tauOk} de ${res.n_saques} (mínimo ${fmt(tauMin, 2)}).`,
      ok: sinInv === res.n_saques && tauOk === res.n_saques,
    },
    {
      n: "Criterio 2", t: "Ángulos dentro de ±1 DE de la literatura",
      res: `Rodilla ${rod && rod.diferencia_en_de > 0 ? "+" : ""}${fmt(rod?.diferencia_en_de)} DE (más flexión que la media); codo ${fmt(codo?.diferencia_en_de)} DE.`,
      ok: !!rod && !!codo && Math.abs(rod.diferencia_en_de) <= 1 && Math.abs(codo.diferencia_en_de) <= 1,
      parcial: true,
    },
    {
      n: "Criterio 3", t: "Modelo v = J(θ)·ω con error < 15 %",
      res: `${fmt(jac.media)} ± ${fmt(jac.de)} % en la ventana del impacto, sin fotogramas con escorzo.`,
      ok: (jac.media ?? 99) <= meta,
    },
    {
      n: "Criterio 4", t: "Concordancia con Kinovea (≤ 15 %)",
      res: res.criterio_exito.por_magnitud.map((m) => `${MAGNITUD[m.magnitud]} ${m.n_cumplen}/${m.n_variables}`).join(" · "),
      ok: res.criterio_exito.por_magnitud.every((m) => m.cumple),
      parcial: true,
    },
  ];

  return (
    <>
      <nav className="nav" aria-label="Secciones">
        <div className="wrap">
          <a className="marca" href="#"><b>SAQUE</b> KICK <span>2D</span></a>
          <div className="links">
            <a className="l" href="#resumen">Resultados</a>
            <a className="l" href="#literatura">Literatura</a>
            <a className="l" href="#secuencia">Secuencia</a>
            <a className="l" href="#angulos">Ángulos</a>
            <a className="l" href="#saques">Por saque</a>
            <a className="l" href="#validacion">Validación</a>
            <a className="l" href="#figuras">Figuras</a>
            <a className="l" href="historial">Historial</a>
          </div>
          <a className="cta-nav" href="analiza">Analiza tu saque</a>
        </div>
      </nav>

      <header className="hero">
        <div className="wrap hero-grid">
          <div>
            <div className="eti">Borregos Athletics · Tenis</div>
            <h1>Análisis cinemático del saque kick</h1>
            <p>
              Ángulos articulares y coordinación segmentaria de una tenista de Borregos, medidos en la cancha con
              dos cámaras a 120 fps, MediaPipe y estampas en las articulaciones.
            </p>
            <div className="hero-btns">
              <a className="btn" href="#resumen">Conoce los resultados <span aria-hidden>›</span></a>
              <a className="btn ghost" href="#saques">Ver cada saque <span aria-hidden>›</span></a>
            </div>
            <div className="meta">
              <span className="chip">{res.n_saques} saques</span>
              <span className="chip">{res.sujeto.height_m} m · {res.sujeto.body_mass_kg} kg · diestra</span>
              <span className="chip">{Math.round(res.vistas.posterior.fps)} fps · 2 cámaras</span>
            </div>
          </div>
          <figure className="hero-img">
            <img src="data/hero.jpg" alt="Tenista en la posición de trofeo durante un saque kick (cara pixelada)" />
            <figcaption>Posición de trofeo, saque 3. Cara pixelada por privacidad.</figcaption>
          </figure>
        </div>
      </header>

      <div className="franja">
        <div className="wrap">
          {[
            ["Rodilla en trofeo", `${fmt(r.flexion_max_rodilla_deg.media)}°`],
            ["Codo en impacto", `${fmt(r.flexion_codo_impacto_deg.media)}°`],
            ["Rodilla → muñeca", `${fmt(r.desfase_rodilla_muneca_ms.media, 0)} ms`],
            ["Error J(θ)·ω", `${fmt(jac.media)} %`],
          ].map(([k, v]) => (
            <div key={k}><b>{v}</b><span>{k}</span></div>
          ))}
        </div>
      </div>

      <main className="wrap">
        <section className="sec" id="resumen">
          <h2>Resultados principales</h2>
          <p className="bajada">
            Una jugadora y 5 saques: todo lo que compara saques es exploratorio. La tenista transfiere la energía de
            abajo hacia arriba en todos sus saques y sus ángulos clave están cerca de la literatura.
          </p>
          <div className="grid g4">
            {kpis.map((k) => (
              <div className="card kpi" key={k.k}>
                <div className="k">{k.k}</div>
                <div className="v">{k.v}<small>{k.u}</small></div>
                <div className="s">{k.s}</div>
              </div>
            ))}
          </div>
          <h3 style={{ margin: "32px 0 12px" }}>Criterios de éxito</h3>
          <div className="grid g4">
            {criterios.map((c) => (
              <div className="card crit" key={c.n}>
                <div className="n">{c.n}</div>
                <h3>{c.t}</h3>
                <div>
                  {c.ok ? <span className="badge ok">Cumple</span>
                    : c.parcial ? <span className="badge av">Parcial</span>
                    : <span className="badge no">No cumple</span>}
                </div>
                <div className="res">{c.res}</div>
              </div>
            ))}
          </div>
          {res.advertencias.length > 0 && (
            <div className="aviso" style={{ marginTop: 16 }}>
              <b>Avisos de la corrida:</b> {res.advertencias.join(" · ")}
            </div>
          )}
        </section>

        <section className="sec" id="literatura">
          <h2>Comparación con la literatura</h2>
          <p className="bajada">
            La rodilla se flexiona algo más que la media publicada y de forma muy repetible; el codo llega casi
            extendido al impacto. No aparece el patrón de riesgo de «poca flexión de rodilla».
          </p>
          <Literatura items={lit} fuente={res.literatura.fuente} />
        </section>

        <section className="sec" id="secuencia">
          <h2>Secuencia próximo-distal</h2>
          <p className="bajada">
            Tiempo del pico de cada eslabón antes del impacto. Las piernas (rodilla y cadera) llegan primero, unos
            195 ms antes del impacto, y la muñeca unos 100 ms después. Lo que varía entre saques es el codo.
          </p>
          <Secuencia seq={seq} />
        </section>

        <section className="sec" id="angulos">
          <h2>Ángulos por evento</h2>
          <p className="bajada">
            Media ± DE de los 5 saques, en grados, vista posterior. Convención anatómica: 0° = posición neutra y el
            signo se refiere a la persona. Solo se promedian valores con estampa en los tres marcadores.
          </p>
          <div className="card scroll">
            <table className="tabla">
              <thead>
                <tr><th>Articulación</th>{EVENTOS.map(([, e]) => <th key={e} className="num">{e}</th>)}</tr>
              </thead>
              <tbody>
                {ARTIC.map(([a, nombre]) => (
                  <tr key={a}>
                    <td>{nombre}</td>
                    {EVENTOS.map(([ev]) => <td key={ev} className="num">{celda(posturas, a, ev)}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="nota">
              En el aire se pierden las estampas de la pierna: sin ellas, MediaPipe dobla la rodilla entre −12° y −39°,
              algo que no es real (en Kinovea la rodilla está recta). Por eso la rodilla y el tobillo no se reportan
              en el impacto; la rodilla se describe con la extensión en el empuje ({fmt(r.extension_rodilla_empuje_deg.media, 0)} ± {fmt(r.extension_rodilla_empuje_deg.de, 0)}°).
            </p>
          </div>
        </section>

        <section className="sec" id="saques">
          <h2>Cada saque</h2>
          <p className="bajada">Elige un saque para ver sus métricas, sus fases y el video con el esqueleto.</p>
          <PorSaque res={res} videos={videos} />
        </section>

        <section className="sec" id="validacion">
          <h2>Validación con Kinovea</h2>
          <p className="bajada">
            El saque 1 se digitalizó a mano en Kinovea. Error = RMSE / pico de Kinovea; cumple si es ≤ {meta} %. Mide
            concordancia entre la medición automática y la manual, no exactitud absoluta.
          </p>
          <div className="grid g2">
            <div className="card scroll">
              <table className="tabla">
                <thead>
                  <tr><th>Magnitud</th><th className="num">Error mediano</th><th className="num">Error máx.</th><th className="num">Cumplen</th></tr>
                </thead>
                <tbody>
                  {res.criterio_exito.por_magnitud.map((m) => (
                    <tr key={m.magnitud}>
                      <td>{MAGNITUD[m.magnitud]} ({m.unidad})</td>
                      <td className="num">{fmt(m.error_mediana_pct)} %</td>
                      <td className="num">{fmt(m.error_max_pct)} %</td>
                      <td className="num"><b>{m.n_cumplen} de {m.n_variables}</b></td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="nota">
                Buena concordancia en ángulos y en la cinemática de la pierna. Las velocidades angulares del brazo
                fallan por el escorzo (el brazo apunta a la cámara) y porque la derivada amplifica el ruido.
              </p>
            </div>
            <div className="card scroll">
              <table className="tabla compacta">
                <thead>
                  <tr><th>Variable (saque 1)</th><th className="num">Ángulo</th><th className="num">ω</th><th className="num">v lineal</th></tr>
                </thead>
                <tbody>
                  {kinoveaFilas(res.criterio_exito.variables).map((f) => (
                    <tr key={f.nombre}>
                      <td>{f.nombre}</td>
                      {(["angulo", "velocidad_angular", "velocidad_lineal"] as const).map((m) => (
                        <td key={m} className="num">
                          {f[m] === undefined ? <span className="vacio">·</span>
                            : <span className={`err ${f[m]! <= meta ? "ok" : "no"}`}>{fmt(f[m]!)} %</span>}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="nota">Error RMSE / pico. Verde: ≤ {meta} %; rojo: &gt; {meta} %. Lat. = vista lateral.</p>
            </div>
          </div>
        </section>

        <section className="sec" id="figuras">
          <h2>Figuras del análisis</h2>
          <p className="bajada">Todas las figuras que genera el pipeline, agrupadas por tema. Haz clic para ampliar.</p>
          <Galeria figuras={res.figuras} />
        </section>

        <section className="sec" id="analiza">
          <div className="card cta">
            <span className="badge neu">Versión preliminar</span>
            <h2 style={{ margin: "10px 0 6px" }}>Analiza tu propio saque</h2>
            <p style={{ margin: 0, color: "var(--ink-2)", maxWidth: 760 }}>
              Sube un video de tu saque grabado de perfil y obtén un análisis técnico parecido a este. Usará una
              versión del pipeline pensada para una sola cámara y sin marcadores, así que sus resultados tendrán
              menor precisión que los de este protocolo.
            </p>
            <ol>
              <li>Graba de perfil, con todo el cuerpo en el cuadro y a la mayor frecuencia posible (ideal 120 fps).</li>
              <li>Indica tu estatura, masa y mano dominante.</li>
              <li>Recibe ángulos, fases y secuencia de tu saque.</li>
            </ol>
            <a className="btn solid" href="analiza" style={{ marginTop: 16 }}>Analizar mi saque <span aria-hidden>›</span></a>
          </div>
        </section>
      </main>

      <footer>
        <div className="wrap foot-grid">
          <div>
            <div className="marca-foot"><b>SAQUE</b> KICK 2D</div>
            <p>Análisis técnico con fines académicos; no es un diagnóstico médico. Las imágenes de la tenista se
              publican con la cara pixelada, conforme al protocolo de privacidad y al comité de ética.</p>
          </div>
          <div>
            <h4>Equipo</h4>
            <ul>
              <li>Isabella Céspedes Bobadilla</li><li>Andrés Guzmán Pérez</li>
              <li>Galia Hernández Torres</li><li>Santiago Jáuregui Martínez</li>
            </ul>
          </div>
          <div>
            <h4>Secciones</h4>
            <ul>
              <li><a href="#resumen">Resultados</a></li><li><a href="#secuencia">Secuencia</a></li>
              <li><a href="#validacion">Validación</a></li><li><a href="#figuras">Figuras</a></li>
            </ul>
          </div>
          <div>
            <h4>Referencia</h4>
            <p>{res.literatura.fuente}. Kinematics characteristics of key point of interest during tennis serve.
              Frontiers in Sports and Active Living, 6, 1432030.</p>
          </div>
        </div>
        <div className="wrap legal">PROYECTO ACADÉMICO · NO ES UN SITIO OFICIAL · ANÁLISIS TÉCNICO, NO ES UN DIAGNÓSTICO</div>
      </footer>
    </>
  );
}
