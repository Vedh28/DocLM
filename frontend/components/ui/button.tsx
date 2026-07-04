import Link from "next/link";
import type { ReactNode } from "react";

type ButtonProps = {
  href?: string;
  children: ReactNode;
  variant?: "solid" | "ghost";
};

export function Button({ href, children, variant = "solid" }: ButtonProps) {
  const className =
    variant === "solid"
      ? "inline-flex items-center justify-center rounded-full bg-accent px-5 py-3 text-sm font-semibold text-background transition hover:opacity-90"
      : "inline-flex items-center justify-center rounded-full border border-white/15 px-5 py-3 text-sm font-semibold text-white/90 transition hover:bg-white/5";
  if (href) {
    return (
      <Link href={href} className={className}>
        {children}
      </Link>
    );
  }
  return <button className={className}>{children}</button>;
}
