import { jsx as _jsx, jsxs as _jsxs, Fragment as _Fragment } from "react/jsx-runtime";
import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ApiError, post } from "../shared/api";
import { useSession } from "../shared/session";
import "./strings";
const Ru = ({ children }) => _jsx("bdi", { lang: "ru", className: "ru", children: children });
const label = (o) => (o ? o.text_target ?? o.text_explain ?? o.id : "");
// The server wants a UUID; randomUUID needs a secure page (https or localhost).
function newToken() {
    if (typeof crypto.randomUUID === "function")
        return crypto.randomUUID();
    const b = crypto.getRandomValues(new Uint8Array(16));
    b[6] = (b[6] & 15) | 64;
    b[8] = (b[8] & 63) | 128;
    const h = [...b].map((x) => x.toString(16).padStart(2, "0")).join("");
    return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
}
// A test set as homework.
export function QuizPage() {
    const { id } = useParams();
    const { t } = useSession();
    return _jsx(QuizRunner, { startUrl: `/api/v1/me/assignments/${id}/quiz`, back: "/homework", backLabel: t("back_homework") }, id);
}
// One sitting of a test — homework or a unit test. Answers are saved one by
// one, but no verdict is shown until the test is handed in.
export function QuizRunner({ startUrl, back, backLabel, onRetry }) {
    const { t } = useSession();
    const [paper, setPaper] = useState(null);
    const [error, setError] = useState(null);
    const [index, setIndex] = useState(0);
    const [answers, setAnswers] = useState({});
    const [saved, setSaved] = useState(new Set());
    const [result, setResult] = useState(null);
    const [busy, setBusy] = useState(false);
    useEffect(() => {
        post(startUrl, {}).then((p) => {
            setPaper(p);
            setSaved(new Set(p.questions.filter((q) => q.answered).map((q) => q.id)));
            const first = p.questions.findIndex((q) => !q.answered);
            setIndex(first === -1 ? p.questions.length - 1 : first);
        }).catch((e) => setError(e instanceof ApiError && e.code === "quiz_done" ? t("quiz_done_already") : t("err_unknown")));
    }, [startUrl]);
    const question = paper?.questions[index];
    const parts = useMemo(() => (question?.text ?? "").split(/(\{\d+\})/), [question]);
    async function save(q) {
        const answer = answers[q.id];
        if (!answer || saved.has(q.id) || !paper)
            return;
        await post(`/api/v1/me/quiz-attempts/${paper.attempt_id}/answers`, { client_token: newToken(), question_id: q.id, answer })
            .catch((e) => { if (!(e instanceof ApiError && e.code === "already_answered"))
            throw e; });
        setSaved((s) => new Set(s).add(q.id));
    }
    async function next() {
        if (!question || !paper)
            return;
        setBusy(true);
        try {
            await save(question);
            setIndex((i) => Math.min(i + 1, paper.questions.length - 1));
        }
        finally {
            setBusy(false);
        }
    }
    async function handIn() {
        if (!question || !paper || !window.confirm(t("confirm_hand_in")))
            return;
        setBusy(true);
        try {
            await save(question);
            setResult(await post(`/api/v1/me/quiz-attempts/${paper.attempt_id}/finish`, {}));
        }
        finally {
            setBusy(false);
        }
    }
    if (error)
        return _jsxs("div", { className: "card", children: [_jsx("p", { children: error }), _jsx(Link, { to: back, children: backLabel })] });
    if (!paper || !question)
        return _jsx("p", { className: "muted pad", children: t("loading") });
    if (result)
        return (_jsxs("div", { className: "stack", children: [_jsxs("div", { className: "card center", children: [_jsx("h1", { children: _jsx(Ru, { children: paper.title }) }), _jsxs("p", { className: "big", children: [t("your_score"), ": ", _jsxs("bdi", { dir: "ltr", children: [result.score, "% \u00B7 ", result.correct, " / ", result.total] })] }), result.unit && (_jsxs("div", { className: `verdict ${result.unit.passed ? "ok" : "bad"}`, role: "status", children: [_jsx("strong", { children: result.unit.passed ? t("unit_passed") : t("unit_failed").replace("{n}", String(result.unit.pass_score)) }), !result.unit.passed && onRetry && _jsx("p", { children: _jsx("button", { className: "btn", onClick: onRetry, children: t("retake") }) })] }))] }), _jsx("div", { className: "card", children: _jsx("ol", { className: "result-list", children: paper.questions.map((q) => {
                            const r = result.results.find((x) => x.question_id === q.id);
                            const expected = q.options.find((o) => o.id === r.expected?.id);
                            return (_jsxs("li", { children: [_jsx("strong", { className: r.is_correct ? "ok-text" : "error", children: r.is_correct ? "✓" : "✗" }), " ", q.prompt_explain && _jsxs("span", { children: [q.prompt_explain, " "] }), q.prompt_target && _jsx(Ru, { children: q.prompt_target }), !r.is_correct && expected && _jsxs("p", { className: "small", children: [t("expected"), ": ", _jsx("bdi", { className: "ru", children: label(expected) })] }), !r.is_correct && r.feedback && _jsx("p", { className: "small muted", children: r.feedback })] }, q.id));
                        }) }) }), _jsx(Link, { className: "btn secondary", to: back, children: backLabel })] }));
    const answer = answers[question.id] ?? {};
    const done = saved.has(question.id);
    const isFill = question.kind === "fill_blank";
    const set = (value) => setAnswers({ ...answers, [question.id]: value });
    const last = index === paper.questions.length - 1;
    return (_jsxs("div", { className: "stack player", children: [_jsxs("div", { className: "row", children: [_jsx("h1", { children: _jsx(Ru, { children: paper.title }) }), _jsx("span", { className: "muted", children: t("question_n").replace("{n}", String(index + 1)).replace("{total}", String(paper.questions.length)) })] }), _jsx("p", { className: "small muted", children: t("quiz_note") }), _jsxs("div", { className: "card exercise", children: [question.prompt_explain && _jsx("p", { className: "muted", children: question.prompt_explain }), question.image && _jsx("img", { className: "scene-pic", src: question.image.url, alt: question.image.alt_explain ?? "", width: question.image.width ?? undefined, height: question.image.height ?? undefined }), isFill ? (_jsx("p", { className: "ru fill", dir: "ltr", children: parts.map((part, i) => {
                            const m = part.match(/^\{(\d+)\}$/);
                            if (!m)
                                return _jsx("span", { children: part }, i);
                            const blanks = (answer.blanks ?? {});
                            return _jsx("input", { className: "blank", disabled: done || busy, "aria-label": `${t("type_here")} ${m[1]}`, value: blanks[m[1]] ?? "", onChange: (e) => set({ blanks: { ...blanks, [m[1]]: e.target.value } }) }, i);
                        }) })) : (_jsxs(_Fragment, { children: [question.prompt_target && _jsx("p", { className: "prompt", children: _jsx(Ru, { children: question.prompt_target }) }), _jsx("div", { className: "options", children: question.options.map((o) => (_jsx("button", { type: "button", disabled: done || busy, className: `option ${answer.id === o.id ? "chosen" : ""}`, onClick: () => set({ id: o.id }), children: o.text_target ? _jsx(Ru, { children: o.text_target }) : _jsx("bdi", { children: o.text_explain }) }, o.id))) })] }))] }), _jsxs("div", { className: "row nav", children: [_jsx("button", { className: "btn secondary", disabled: index === 0 || busy, onClick: () => setIndex(index - 1), children: "\u2190" }), last ? _jsx("button", { className: "btn", disabled: busy, onClick: handIn, children: t("hand_in") })
                        : _jsx("button", { className: "btn", disabled: busy, onClick: next, children: t("next") })] })] }));
}
