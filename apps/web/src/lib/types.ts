export type Role = "viewer" | "editor" | "owner";
export type Color = "lavender" | "apricot" | "mint" | "sky";
export type MarkName = "orbit" | "strata" | "lattice" | "lens" | "spiral" | "beacon";

export interface User {
  id: string;
  name: string;
  email: string;
  csrf_token: string;
}

export interface Workspace {
  id: string;
  name: string;
  description: string;
  color: Color;
  mark: MarkName;
  created_at: string;
  role: Role;
}

export interface Member {
  user_id: string;
  name: string;
  email: string;
  role: Role;
}

export interface Invitation {
  id: string;
  role: Role;
  created_at: string;
  expires_at: string;
}
