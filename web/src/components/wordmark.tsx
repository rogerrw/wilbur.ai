import { cn } from "@/lib/utils";

/** Two wings and their struts, after the Wright brothers' biplane. */
export function Wordmark({ className }: { className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-2.5 text-lg font-semibold", className)}>
      <svg
        viewBox="0 0 32 32"
        className="size-7"
        fill="none"
        stroke="currentColor"
        strokeWidth="2.5"
        strokeLinecap="round"
        aria-hidden="true"
      >
        <path d="M3 10h26M3 20h26M9 10v10M23 10v10M16 7v18" />
      </svg>
      Wilbur
    </span>
  );
}
