import { jsx as _jsx } from "react/jsx-runtime";
import { RequireRole } from "../shared/session";
import { LoginPage, RegisterPage } from "./AuthPages";
import { AccountPage } from "./AccountPage";
import { HomeworkPage } from "./HomeworkPage";
import { ProgressPage } from "./ProgressPage";
import { QuizPage } from "./QuizPage";
import { ReviewPage } from "./ReviewPage";
import { UnitTestPage } from "./UnitTestPage";
import { TeacherHome } from "./TeacherHome";
import { AdminPage } from "./AdminPage";
import "./learner.css";
// Routes of the learner subsystem, picked up by App.tsx.
export const routes = [
    { path: "/login", element: _jsx(LoginPage, {}) },
    { path: "/register", element: _jsx(RegisterPage, {}) },
    { path: "/progress", element: _jsx(RequireRole, { roles: ["student"], children: _jsx(ProgressPage, {}) }) },
    { path: "/homework", element: _jsx(RequireRole, { roles: ["student"], children: _jsx(HomeworkPage, {}) }) },
    { path: "/homework/:id/quiz", element: _jsx(RequireRole, { roles: ["student"], children: _jsx(QuizPage, {}) }) },
    { path: "/unit/:topicId", element: _jsx(RequireRole, { roles: ["student"], children: _jsx(UnitTestPage, {}) }) },
    { path: "/review", element: _jsx(RequireRole, { roles: ["student"], children: _jsx(ReviewPage, {}) }) },
    { path: "/account", element: _jsx(RequireRole, { roles: ["student"], children: _jsx(AccountPage, {}) }) },
    { path: "/teacher", element: _jsx(RequireRole, { roles: ["teacher"], children: _jsx(TeacherHome, {}) }) },
    { path: "/admin", element: _jsx(RequireRole, { roles: ["admin"], children: _jsx(AdminPage, {}) }) },
];
