"use client";

import { useEffect } from "react";

/** Saves an invitation before the visitor is sent to sign in. */
export function InvitationKeeper() {
  useEffect(() => {
    if (location.pathname === "/join" && location.hash.length > 1) sessionStorage.setItem("archive-invitation", location.hash.slice(1));
  }, []);
  return null;
}
