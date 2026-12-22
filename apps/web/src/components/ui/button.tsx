import { cva, type VariantProps } from "class-variance-authority";
import { Slot } from "radix-ui";
import { cn } from "@/lib/utils";

const styles = cva(
  "inline-flex shrink-0 items-center justify-center gap-2 whitespace-nowrap rounded-md border font-medium transition-colors disabled:opacity-45 [&_svg]:size-3.5 [&_svg]:shrink-0",
  {
    variants: {
      variant: {
        primary: "border-lavender bg-lavender text-ground hover:border-white hover:bg-white",
        outline: "border-edge bg-transparent text-ink hover:border-ink hover:bg-raised",
        quiet: "border-transparent bg-transparent text-muted hover:bg-raised hover:text-ink",
        danger: "border-critical bg-transparent text-ink hover:bg-critical/20",
      },
      size: {
        sm: "h-8 px-2.5 text-[11px]",
        md: "h-9 px-3.5 text-xs",
        lg: "h-12 px-5 text-sm",
        icon: "size-9",
      },
    },
    defaultVariants: { variant: "outline", size: "md" },
  },
);

interface ButtonProps extends React.ComponentProps<"button">, VariantProps<typeof styles> {
  asChild?: boolean;
  busy?: boolean;
}

export function Button({ className, variant, size, asChild, busy, disabled, ...props }: ButtonProps) {
  const Component = asChild ? Slot.Root : "button";
  return (
    <Component
      type={asChild ? undefined : "button"}
      className={cn(styles({ variant, size }), busy && "pulse-line", className)}
      disabled={asChild ? undefined : disabled || busy}
      aria-busy={busy || undefined}
      {...props}
    />
  );
}
