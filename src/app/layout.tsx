import type { Metadata } from "next";
import { Cinzel, Crimson_Text } from "next/font/google";
import "./globals.css";

const cinzel = Cinzel({
  subsets: ["latin"],
  weight: ["500", "600", "700"],
  variable: "--font-cinzel",
});

const crimson = Crimson_Text({
  subsets: ["latin"],
  weight: ["400", "600", "700"],
  style: ["normal", "italic"],
  variable: "--font-crimson",
});

export const metadata: Metadata = {
  title: "Grimoreworth: Grimório de Mercado para Profissões",
  description:
    "Grimoreworth — Análise real de profissões, coleta direta sem enrolação e comparativo Ouro/Prata por hora Coletar vs. Craftar no WoW Forever (Auctionator).",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="pt-BR" className={`${cinzel.variable} ${crimson.variable}`}>
      <body>{children}</body>
    </html>
  );
}
