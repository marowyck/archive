import { InvitationKeeper } from "@/components/app/invitation-keeper";
import { Shell } from "@/components/app/shell";

export default function AppLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <InvitationKeeper />
      <Shell>{children}</Shell>
    </>
  );
}
