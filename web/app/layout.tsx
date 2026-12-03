import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Análisis cinemático del saque kick",
  description:
    "Resultados del análisis cinemático 2D del saque kick: ángulos articulares, secuencia próximo-distal y validación con Kinovea.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="es">
      <body>{children}</body>
    </html>
  );
}
