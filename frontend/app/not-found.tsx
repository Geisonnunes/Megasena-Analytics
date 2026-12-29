import Link from "next/link";

export default function NotFound() {
  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-10 sm:px-6">
      <h1 className="font-serif text-4xl">Página não encontrada</h1>
      <p className="mt-3 text-muted-foreground">O endereço não existe. Use o menu ou volte ao <Link href="/" className="text-gold hover:underline">Panorama</Link>.</p>
    </div>
  );
}
