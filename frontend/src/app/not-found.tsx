import Link from "next/link";

export default function NotFound() {
  return (
    <main className="mx-auto max-w-md px-6 py-28">
      <h1 className="text-2xl">This page does not exist</h1>
      <p className="mt-2 text-muted">The link may be old, or the project may have been deleted.</p>
      <Link href="/dashboard" className="mt-6 inline-block rounded-lg bg-ink px-4 py-2 font-medium text-white">Go to your projects</Link>
    </main>
  );
}
