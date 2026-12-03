import type { Comparacion } from "@/lib/data";
import { NOMBRES, fmt } from "@/lib/format";

// Jugadora (media ± DE) frente a la banda de la literatura (media ± 1 DE), en grados.
export default function Literatura({ items, fuente }: { items: Comparacion[]; fuente: string }) {
  const W = 720, fila = 86, izq = 200, der = 24, top = 30;
  const H = top + fila * items.length + 30;
  const max = 100;
  const x = (v: number) => izq + (v / max) * (W - izq - der);
  return (
    <div className="card">
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img"
        aria-label={`Comparación con ${fuente}: banda de ±1 DE de la literatura y valor de la jugadora`}>
        {[0, 20, 40, 60, 80, 100].map((t) => (
          <g key={t}>
            <line x1={x(t)} x2={x(t)} y1={top - 6} y2={H - 26} stroke="#e2e8f0" />
            <text x={x(t)} y={H - 8} fontSize="12" textAnchor="middle" fill="#8090a6">{t}°</text>
          </g>
        ))}
        {items.map((c, i) => {
          const y = top + i * fila + fila / 2;
          const ok = Math.abs(c.diferencia_en_de) <= 1;
          return (
            <g key={c.metrica}>
              <text x={0} y={y - 6} fontSize="14" fontWeight="600" fill="#142033">
                {(NOMBRES[c.metrica] ?? c.metrica).replace(" (trofeo)", "")}
              </text>
              <text x={0} y={y + 14} fontSize="12.5" fill="#4a5568">
                {c.diferencia > 0 ? "+" : ""}{fmt(c.diferencia)}° ({c.diferencia_en_de > 0 ? "+" : ""}{fmt(c.diferencia_en_de)} DE)
              </text>
              <rect x={x(c.referencia - c.de_referencia)} y={y - 16} height={32}
                width={x(c.referencia + c.de_referencia) - x(c.referencia - c.de_referencia)}
                fill="#fbe6da" rx="4" />
              <line x1={x(c.referencia)} x2={x(c.referencia)} y1={y - 16} y2={y + 16} stroke="#e2733a" strokeWidth="3" />
              <text x={x(c.referencia)} y={y - 22} fontSize="11.5" textAnchor="middle" fill="#c05621">
                Literatura {fmt(c.referencia)} ± {fmt(c.de_referencia)}°
              </text>
              <line x1={x(c.jugadora - c.de)} x2={x(c.jugadora + c.de)} y1={y} y2={y} stroke="#0b3d91" strokeWidth="2" />
              <circle cx={x(c.jugadora)} cy={y} r="8" fill={ok ? "#0b3d91" : "#2563eb"} stroke="#fff" strokeWidth="2" />
              <text x={x(c.jugadora)} y={y + 30} fontSize="12.5" fontWeight="700" textAnchor="middle" fill="#0b3d91">
                Tenista {fmt(c.jugadora)} ± {fmt(c.de)}° (n = {c.n})
              </text>
            </g>
          );
        })}
      </svg>
      <p className="nota">
        Banda naranja: media ± 1 DE de {fuente}. Punto azul: media ± DE de la tenista. Flexión anatómica
        (0° = extendido), vista posterior; solo saques con estampa en los tres marcadores.
      </p>
    </div>
  );
}
