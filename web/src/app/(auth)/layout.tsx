import { redirect } from "next/navigation";

import { Wordmark } from "@/components/wordmark";
import { getCurrentUser } from "@/lib/current-user";

// Wait for the sign-in check, so signed-in users never see these pages.
export const instant = false;

const EXAMPLES = [
  "Seattle to Tokyo in early March, back two weeks later",
  "Only nonstops, and nothing that lands after 10 pm",
  "Which of these lets me change the date for free?",
];

export default async function AuthLayout({ children }: LayoutProps<"/">) {
  if (await getCurrentUser()) redirect("/");

  return (
    <div className="grid flex-1 lg:grid-cols-2">
      <aside className="relative hidden flex-col justify-between overflow-hidden bg-sky-panel p-12 text-sky-panel-foreground lg:flex">
        <svg
          viewBox="0 0 600 600"
          preserveAspectRatio="xMidYMid slice"
          className="absolute inset-0 size-full opacity-25"
          fill="none"
          stroke="currentColor"
          aria-hidden="true"
        >
          <path
            d="M-20 535C230 535 460 500 640 320"
            strokeWidth="1.5"
            strokeDasharray="2 9"
            strokeLinecap="round"
          />
        </svg>
        <Wordmark className="relative" />
        <div className="relative max-w-md">
          <p className="text-4xl leading-tight font-semibold tracking-tight text-balance">
            Say where you&apos;re going, the way you&apos;d say it to a friend.
          </p>
          <ul className="mt-10 grid justify-items-start gap-3">
            {EXAMPLES.map((example) => (
              <li
                key={example}
                className="rounded-2xl rounded-bl-md bg-sky-panel-foreground/12 px-4 py-2.5"
              >
                {example}
              </li>
            ))}
          </ul>
        </div>
        <p className="relative text-sm opacity-80">Nothing is booked until you confirm it.</p>
      </aside>
      <main className="flex flex-col px-6 py-8 sm:px-12">
        <Wordmark className="text-primary lg:hidden" />
        <div className="m-auto w-full max-w-sm py-10">{children}</div>
      </main>
    </div>
  );
}
