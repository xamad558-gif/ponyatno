import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useState } from "react";
import { ApiError, api, post } from "../shared/api";
import { useSession } from "../shared/session";
import "./strings";
// The teacher's homework card (ФТ-8): set a lesson, a test from the question
// bank (by grammar topic or by lesson) or a lesson's words, and see who did it.
export function TeacherAssignments({ groupId, students = [] }) {
    const { t } = useSession();
    const [bank, setBank] = useState(null);
    const [items, setItems] = useState([]);
    const [type, setType] = useState("quiz");
    const [from, setFrom] = useState("grammar");
    const [lesson, setLesson] = useState(null);
    const [grammar, setGrammar] = useState(null);
    const [count, setCount] = useState(10);
    const [days, setDays] = useState(7);
    const [title, setTitle] = useState("");
    // Empty means the whole group; otherwise only the ticked students get the work.
    const [chosen, setChosen] = useState([]);
    const [toSome, setToSome] = useState(false);
    const [message, setMessage] = useState(null);
    const load = () => api(`/api/v1/groups/${groupId}/assignments`).then(setItems);
    useEffect(() => {
        api("/api/v1/content/bank").then((b) => {
            setBank(b);
            setLesson(b.lessons[0]?.id ?? null);
            setGrammar(b.grammar[0]?.code ?? null);
        });
    }, []);
    useEffect(() => { setMessage(null); setToSome(false); setChosen([]); load(); }, [groupId]);
    const toggle = (id) => setChosen((c) => (c.includes(id) ? c.filter((x) => x !== id) : [...c, id]));
    // How many questions the bank holds for the current choice: a test can never
    // be longer than that, so a larger request is cut down and the teacher is told.
    const byGrammar = type === "quiz" && from === "grammar";
    const available = !bank ? 0 : byGrammar
        ? bank.grammar.find((g) => g.code === grammar)?.questions ?? 0
        : bank.lessons.find((l) => l.id === lesson)?.questions ?? 0;
    const questions = Math.max(1, Math.min(count, available || count));
    async function submit(event) {
        event.preventDefault();
        if (toSome && chosen.length === 0) {
            setMessage({ ok: false, text: t("err_pick_student") });
            return;
        }
        const body = {
            type, title: title || null, due_days: days,
            ...(toSome ? { student_ids: chosen } : {}),
            ...(byGrammar ? { grammar_code: grammar } : { lesson_id: lesson }),
            ...(type === "quiz" ? { count: questions } : {}),
        };
        try {
            await post(`/api/v1/groups/${groupId}/assignments`, body);
            setTitle("");
            setChosen([]);
            setToSome(false);
            setMessage({ ok: true, text: t("hw_created") });
            load();
        }
        catch (e) {
            const code = e instanceof ApiError ? e.code : "";
            setMessage({ ok: false, text: code === "bank_empty" ? t("err_bank_empty") : code === "no_students" ? t("err_no_students") : t("err_unknown") });
        }
    }
    async function remove(a) {
        if (!window.confirm(t("confirm_delete_hw").replace("{name}", a.title)))
            return;
        await api(`/api/v1/groups/${groupId}/assignments/${a.id}`, { method: "DELETE" });
        setMessage(null);
        load();
    }
    const date = (iso) => (iso ? new Date(iso).toLocaleDateString("ru-RU") : "—");
    const size = (a) => a.question_count ? ` · ${a.question_count} ${t("hw_questions")}`
        : a.word_count ? ` · ${a.word_count} ${t("hw_words")}` : "";
    return (_jsxs("div", { className: "card", children: [_jsx("h2", { children: t("assignments") }), bank && (_jsxs("form", { className: "form hw-form", onSubmit: submit, "aria-label": t("new_assignment"), children: [_jsxs("label", { children: [t("hw_type"), _jsxs("select", { value: type, onChange: (e) => setType(e.target.value), children: [_jsx("option", { value: "quiz", children: t("hw_quiz") }), _jsx("option", { value: "lesson", children: t("hw_lesson") }), _jsx("option", { value: "list", children: t("hw_list") })] })] }), type === "quiz" && (_jsxs("label", { children: [t("hw_from"), _jsxs("select", { value: from, onChange: (e) => setFrom(e.target.value), children: [_jsx("option", { value: "grammar", children: t("from_grammar") }), _jsx("option", { value: "lesson", children: t("from_lesson") })] })] })), type === "quiz" && from === "grammar" ? (_jsxs("label", { children: [t("hw_grammar"), _jsx("select", { value: grammar ?? "", onChange: (e) => setGrammar(e.target.value), children: bank.grammar.map((g) => _jsxs("option", { value: g.code, children: [g.title, " (", g.questions, ")"] }, g.code)) })] })) : (_jsxs("label", { children: [t("hw_lesson_pick"), _jsx("select", { value: lesson ?? "", onChange: (e) => setLesson(Number(e.target.value)), children: bank.lessons.map((l) => (_jsxs("option", { value: l.id, children: [l.topic, " \u00B7 ", l.title, " (", type === "list" ? `${l.words} ${t("hw_words")}` : `${l.questions} ${t("hw_questions")}`, ")"] }, l.id))) })] })), type === "quiz" && (_jsxs("label", { children: [t("questions_n"), _jsx("input", { type: "number", min: 1, max: 50, value: count, onChange: (e) => setCount(Number(e.target.value)) })] })), type === "quiz" && available > 0 && count > available && (_jsx("p", { className: "wide small muted", role: "note", children: t("few_questions").split("{n}").join(String(available)) })), _jsxs("label", { children: [t("due_days"), _jsx("input", { type: "number", min: 1, max: 60, value: days, onChange: (e) => setDays(Number(e.target.value)) })] }), students.length > 1 && (_jsxs("fieldset", { className: "wide hw-to", children: [_jsx("legend", { children: t("hw_to") }), _jsxs("label", { className: "inline", children: [_jsx("input", { type: "radio", checked: !toSome, onChange: () => setToSome(false) }), " ", t("hw_whole_group")] }), _jsxs("label", { className: "inline", children: [_jsx("input", { type: "radio", checked: toSome, onChange: () => setToSome(true) }), " ", t("hw_some_students")] }), toSome && (_jsx("div", { className: "hw-students", children: students.map((s) => (_jsxs("label", { className: "inline", children: [_jsx("input", { type: "checkbox", checked: chosen.includes(s.id), onChange: () => toggle(s.id) }), " ", s.name] }, s.id))) }))] })), _jsxs("label", { className: "wide", children: [t("hw_title"), _jsx("input", { value: title, maxLength: 120, onChange: (e) => setTitle(e.target.value) })] }), _jsxs("div", { className: "wide row", children: [_jsx("button", { className: "btn", children: t("assign") }), message && _jsx("span", { role: "status", className: message.ok ? "ok-text" : "error", children: message.text })] })] })), items.length === 0 ? _jsx("p", { className: "muted", children: t("no_assignments") }) : items.map((a) => (_jsxs("details", { className: "hw hw-detail", children: [_jsxs("summary", { className: "row", children: [_jsxs("span", { children: [_jsxs("span", { className: "muted small", children: [t(`hw_${a.type}`), size(a), " \u00B7 "] }), a.title] }), _jsxs("span", { className: "small", children: [t("done_of"), " ", _jsx("b", { children: _jsxs("bdi", { dir: "ltr", children: [a.done, " / ", a.total] }) }), " \u00B7 ", t("due"), ": ", date(a.due_at)] })] }), _jsx("div", { className: "table-wrap", children: _jsxs("table", { className: "table", children: [_jsx("thead", { children: _jsxs("tr", { children: [_jsx("th", { children: t("student") }), _jsx("th", { children: t("status") }), _jsx("th", { children: a.type === "list" ? t("words_reviewed") : t("attempts_n") }), a.type !== "list" && _jsx("th", { children: t("best_score") })] }) }), _jsx("tbody", { children: a.students.map((s) => (_jsxs("tr", { children: [_jsx("td", { children: s.name }), _jsx("td", { children: t(`st_${s.status}`) }), _jsx("td", { children: a.type === "list" ? _jsxs("bdi", { dir: "ltr", children: [s.attempts, " / ", a.word_count] }) : s.attempts }), a.type !== "list" && _jsx("td", { children: s.best_score ?? "—" })] }, s.id))) })] }) }), _jsxs("p", { className: "small", children: [_jsx("button", { className: "link-btn danger", onClick: () => remove(a), children: t("delete_hw") }), _jsxs("span", { className: "muted", children: [" \u2014 ", t("delete_hw_note")] })] })] }, a.id)))] }));
}
