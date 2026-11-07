# Functional ownership and GitHub paths

One repository is used for the whole project. Every commit and pull request must come from the responsible developer's own GitHub account.

| GitHub account | Functional path | Branch prefix | Owns |
| --- | --- | --- | --- |
| `@xamad558-gif` | Content track | `content/` | Levels, topics, lessons, vocabulary, verbs, pronouns, grammar, multilingual explanations, exercises, dialogues, audio and listening material (Д-48), content management, and Russian Life vocabulary import |
| `@abouelkomsan10` | Training track | `training/` | Authentication, attempts, answers including listening exercises, learner recordings, progress, errors, SM-2, teacher groups/tests, assignments, dashboards, and analytics |

## Pull request route

```text
content/<issue>-<topic>  -> content reviewer  -> joint review -> main
training/<issue>-<topic> -> training reviewer -> joint review -> main
shared/<issue>-<topic>   -> both reviewers    -> joint review -> main
```

- Do not divide work as frontend versus backend; ownership follows the functional subsystem end to end.
- A change that crosses both tracks must name one primary owner and request both specialist reviews.
- Changes to authentication, shared infrastructure, frozen database contracts, or public APIs are `shared/` changes.
- Implementing the frozen lesson endpoint belongs to the content track; changing its public contract is a `shared/` decision requiring both-track review.
- The repository remote must point to the new Понятно repository, never to the Russian Life repository.
- Personal email addresses are not stored in this public ownership file. GitHub account identity and verified commits/PR authorship are the public proof of contribution.

