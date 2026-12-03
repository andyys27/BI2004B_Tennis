"use client";
import { useEffect, useState } from "react";

const TEMAS: Record<string, string> = {
  cinematica: "Cinemática", secuencia: "Secuencia", jacobiano: "Modelo J(θ)·ω",
  calidad: "Calidad y validación", saques: "Saques y fases", cinetica: "Cinética (exploratorio)", fatiga: "Fatiga",
};

function titulo(ruta: string) {
  const f = ruta.split("/").pop()!.replace(".png", "").replaceAll("_", " ");
  return f.charAt(0).toUpperCase() + f.slice(1);
}

export default function Galeria({ figuras }: { figuras: Record<string, string[]> }) {
  const temas = Object.keys(TEMAS).filter((t) => figuras[t]?.length);
  const [tema, setTema] = useState(temas[0]);
  const [abierta, setAbierta] = useState<string | null>(null);
  useEffect(() => {
    const esc = (e: KeyboardEvent) => e.key === "Escape" && setAbierta(null);
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, []);
  return (
    <>
      <div className="seg" role="group" aria-label="Tema de las figuras" style={{ marginBottom: 16 }}>
        {temas.map((t) => (
          <button key={t} aria-pressed={t === tema} onClick={() => setTema(t)}>{TEMAS[t]}</button>
        ))}
      </div>
      <div className="galeria">
        {figuras[tema].map((f) => (
          <button key={f} onClick={() => setAbierta(f)} aria-label={`Ampliar ${titulo(f)}`}>
            <img src={`data/${f}`} alt={titulo(f)} loading="lazy" />
            <span>{titulo(f)}</span>
          </button>
        ))}
      </div>
      {abierta && (
        <div className="lightbox" onClick={() => setAbierta(null)} role="dialog" aria-label={titulo(abierta)}>
          <img src={`data/${abierta}`} alt={titulo(abierta)} />
        </div>
      )}
    </>
  );
}
