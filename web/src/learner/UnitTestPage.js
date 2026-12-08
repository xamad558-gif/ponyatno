import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../shared/api";
import { useSession } from "../shared/session";
import { QuizRunner } from "./QuizPage";
import "./strings";
const Ru = ({ children }) => _jsx("bdi", { lang: "ru", className: "ru", children: children });
// The unit test (ФТ-12): after the unit's lessons, 70% to pass; passing opens
// the next unit. Each new sitting draws other questions from the unit's bank.
export function UnitTestPage() {
    const { topicId } = useParams();
    const { t } = useSession();
    const [state, setState] = useState(null);
    const [sitting, setSitting] = useState(0);
    const load = () => api(`/api/v1/me/units/${topicId}/test`).then(setState);
    useEffect(() => { setSitting(0); load(); }, [topicId]);
    if (!state)
        return _jsx("p", { className: "muted pad", children: t("loading") });
    if (sitting > 0)
        return (_jsx(QuizRunner, { startUrl: `/api/v1/me/units/${topicId}/test`, back: "/learn", backLabel: t("back_course"), onRetry: () => setSitting((s) => s + 1) }, sitting));
    return (_jsxs("div", { className: "stack", children: [_jsxs("div", { className: "card", children: [_jsx("h1", { children: _jsx(Ru, { children: state.title }) }), _jsx("p", { children: t("unit_test_about").replace("{q}", String(state.question_count)).replace("{n}", String(state.pass_score)) }), state.attempts > 0 && (_jsxs("p", { className: "small", children: [t("unit_tries").replace("{a}", String(state.attempts)), " \u00B7 ", t("best"), ": ", _jsxs("bdi", { dir: "ltr", children: [state.best_score, "%"] }), state.passed && _jsxs("span", { className: "tag completed", children: [" ", t("unit_passed_short")] })] })), !state.exists ? _jsx("p", { className: "muted", children: t("unit_no_test") })
                        : !state.available ? _jsxs("p", { className: "muted", children: ["\uD83D\uDD12 ", t("unit_locked")] })
                            : _jsx("button", { className: "btn", onClick: () => setSitting(1), children: state.attempts ? t("retake") : t("take_quiz") })] }), _jsx(Link, { to: "/learn", children: t("back_course") })] }));
}
