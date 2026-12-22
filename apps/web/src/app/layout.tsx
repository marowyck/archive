import type { Metadata } from "next";
import { Bitcount_Prop_Double, Newsreader, Sometype_Mono } from "next/font/google";
import { Toaster } from "sonner";
import "./globals.css";

const sometype = Sometype_Mono({ subsets: ["latin", "latin-ext"], variable: "--font-sometype" });
const bitcount = Bitcount_Prop_Double({ subsets: ["latin", "latin-ext"], variable: "--font-bitcount", axes: ["CRSV", "ELSH", "ELXP"] });
const newsreader = Newsreader({ subsets: ["latin", "latin-ext"], variable: "--font-newsreader", style: ["normal", "italic"], axes: ["opsz"] });

export const metadata: Metadata = {
  title: { default: "Archive: ask your documents, check the source", template: "%s | Archive" },
  description:
    "Open source knowledge management. Reads your documents, finds what they say, and answers with quotes you can open at the exact place.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${sometype.variable} ${bitcount.variable} ${newsreader.variable}`}>
      <body>
        {children}
        <Toaster
          theme="dark"
          position="bottom-right"
          toastOptions={{ style: { background: "#1c1927", border: "1px solid #6a6286", color: "#ece8f7", borderRadius: 3, fontFamily: "var(--font-sometype)" } }}
        />
      </body>
    </html>
  );
}
