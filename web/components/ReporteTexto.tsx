"use client";
// Reporte de resultados en lenguaje común (ver lib/reporte.ts).
import { useMemo, useState } from "react";
import { generarReporte, reporteComoTexto, type ResReporte } from "@/lib/reporte";

const CONF = {
  alta: { clase: "ok", texto: "confiable" },
  media: { clase: "neu", texto: "aproximado" },
  baja: { clase: "av", texto: "orientativo" },
} as const;

export default function ReporteTexto({ res }: { res: ResReporte }) {
  const secs = useMemo(() => generarReporte(res), [res]);
  const [copiado, setCopiado] = useState(false);

  async function copiar() {
    await navigator.clipboard.writeText(reporteComoTexto(secs));
    setCopiado(true);
    setTimeout(() => setCopiado(false), 2000);
  }

  return (
    <div className="card reporte">
      {secs.map((s) => (
        <div key={s.titulo} style={{ marginBottom: 18 }}>
          <h3 style={{ margin: "0 0 6px" }}>
            {s.titulo} <span className={`badge ${CONF[s.confianza].clase}`}>{CONF[s.confianza].texto}</span>
          </h3>
          {s.parrafos.map((p, i) => <p key={i} style={{ margin: "0 0 8px" }}>{p}</p>)}
        </div>
      ))}
      <p className="nota">Reporte generado automáticamente a partir de las cifras medidas en tu video. Es un análisis
        técnico con fines educativos, no un diagnóstico. «Orientativo» = con una sola cámara y sin marcadores la cifra
        puede alejarse bastante del valor real.</p>
      <div style={{ display: "flex", gap: 8, marginTop: 12 }}>
        <button type="button" className="btn" onClick={copiar}>{copiado ? "Copiado ✓" : "Copiar reporte"}</button>
        <button type="button" className="btn" onClick={() => window.print()}>Imprimir / PDF</button>
      </div>
    </div>
  );
}
