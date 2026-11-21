import type { Role } from "../shared/session";
import "./strings";

// Menu entries of the learner subsystem, picked up by the shared layout.
export const navItems: { to: string; label: string; roles: Role[] }[] = [
  { to: "/homework", label: "homework", roles: ["student"] },
  { to: "/review", label: "review", roles: ["student"] },
  { to: "/progress", label: "my_progress", roles: ["student"] },
  { to: "/account", label: "my_account", roles: ["student"] },
  { to: "/teacher", label: "teacher_home", roles: ["teacher"] },
];
