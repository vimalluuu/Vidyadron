import type { Metadata } from "next";
import localFont from "next/font/local";
import "./globals.css";
import { Providers } from "./providers";
import Site from "./Site";

const jakarta = localFont({ src: "./jakarta.woff2", weight: "200 800", display: "swap" });

export const metadata: Metadata = {
  title: { default: "Vidyadron | Exams, scholarships & sports", template: "%s | Vidyadron" },
  description: "Discover scholarships and competitive exams by class, take practice tests, and register for sports trials with Vidyadron.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body className={jakarta.className}><Providers><Site>{children}</Site></Providers></body>
    </html>
  );
}
