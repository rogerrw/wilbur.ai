export default function LoadingChat() {
  return (
    <main className="flex-1 px-4 pt-8 md:pt-20" aria-busy="true">
      <p role="status" className="sr-only">
        Loading chat…
      </p>
      <div className="mx-auto grid max-w-2xl gap-6 motion-safe:animate-pulse" aria-hidden="true">
        <div className="h-10 w-3/5 justify-self-end rounded-2xl bg-foreground/8" />
        <div className="grid gap-2.5">
          <div className="h-4 rounded bg-foreground/8" />
          <div className="h-4 w-11/12 rounded bg-foreground/8" />
          <div className="h-4 w-2/3 rounded bg-foreground/8" />
        </div>
      </div>
    </main>
  );
}
