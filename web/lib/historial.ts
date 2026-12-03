// Historial de análisis por jugador, guardado solo en este navegador (localStorage).
// El nombre del jugador nunca se envía al servidor.
"use client";

export type Sesion = {
  id: string;
  jugador: string;
  fecha: string; // ISO
  resultados: {
    n_saques: number;
    resumen: Record<string, { media: number | null; de: number | null; n: number }>;
    avisos: string[];
  };
};

const CLAVE = "saque-historial-v1";

export function leer(): Sesion[] {
  if (typeof window === "undefined") return [];
  try {
    return JSON.parse(localStorage.getItem(CLAVE) ?? "[]") as Sesion[];
  } catch {
    return [];
  }
}

function escribir(s: Sesion[]) {
  localStorage.setItem(CLAVE, JSON.stringify(s));
}

export function guardar(s: Sesion) {
  const todas = leer().filter((x) => x.id !== s.id);
  escribir([...todas, s]);
}

export function borrar(id: string) {
  escribir(leer().filter((x) => x.id !== id));
}

export function jugadores(): string[] {
  return [...new Set(leer().map((s) => s.jugador))].sort((a, b) => a.localeCompare(b, "es"));
}

// Jugador pendiente de un trabajo en curso (para asociarlo cuando termine).
export function pendiente(id: string, jugador?: string): string | null {
  const k = `saque-pendiente-${id}`;
  if (jugador !== undefined) localStorage.setItem(k, jugador);
  return localStorage.getItem(k);
}
