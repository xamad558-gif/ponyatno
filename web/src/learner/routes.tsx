import { RequireRole } from "../shared/session";
import { LoginPage, RegisterPage } from "./AuthPages";
import { TeacherHome } from "./TeacherHome";

// Routes of the learner subsystem, picked up by App.tsx.
export const routes = [
  { path: "/login", element: <LoginPage /> },
  { path: "/register", element: <RegisterPage /> },
  { path: "/teacher", element: <RequireRole roles={["teacher"]}><TeacherHome /></RequireRole> },
];
