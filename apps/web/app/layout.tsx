import type { ReactNode } from "react";

import { Inter } from "next/font/google";

import { APP_DESCRIPTION } from "@/lib/constants";
import "./globals.css";

const inter = Inter({
  subsets: ["greek", "latin"],
  variable: "--font-inter",
  display: "swap",
});

export const metadata = {
  title: {
    default: "Κέντρο Λογιστικής Νοημοσύνης",
    template: "%s — Κέντρο Λογιστικής Νοημοσύνης",
  },
  description: APP_DESCRIPTION,
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="el" className={inter.variable}>
      <body className="font-sans">{children}</body>
    </html>
  );
}