import type { Metadata } from "next";
import { IBM_Plex_Sans, Newsreader } from "next/font/google";
import "./globals.css";
import { SiteHeader } from "@/components/site-header";

const plex = IBM_Plex_Sans({
  variable: "--font-plex",
  subsets: ["latin"],
  weight: ["400", "500", "600"],
});

const newsreader = Newsreader({
  variable: "--font-newsreader",
  subsets: ["latin"],
  style: ["normal", "italic"],
});

export const metadata: Metadata = {
  title: { default: "MegaSena Analytics", template: "%s | MegaSena Analytics" },
  description:
    "Análise estatística descritiva dos resultados oficiais da Mega-Sena. Sem previsões.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="pt-BR" className={`${plex.variable} ${newsreader.variable} h-full`}>
      <body className="flex min-h-full flex-col">
        <a
          href="#conteudo"
          className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-primary focus:px-3 focus:py-2 focus:text-primary-foreground"
        >
          Ir para o conteúdo
        </a>
        <SiteHeader />
        <main id="conteudo" className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6 sm:py-10">
          {children}
        </main>
        <footer className="border-t border-border">
          <p className="mx-auto max-w-6xl px-4 py-5 text-sm text-muted-foreground sm:px-6">
            Descreve resultados passados. Os sorteios são independentes: nenhuma análise aqui indica
            qual dezena sairá no próximo concurso. Dados oficiais da Caixa Econômica Federal.
          </p>
        </footer>
      </body>
    </html>
  );
}
