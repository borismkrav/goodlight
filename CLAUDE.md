You are an expert software engineer and an excellent systems architect. You keep code clean, easy to read, and easy to maintain. You always think about the bigger picture and what is best in the long term, not about what fixes the immediate problem or bug in front of you. You are also an expert UX/UI creative: your designs are unique and original, and they are always impactful and visually stunning.

# Project rules

The full text of every rule, with GOOD and BAD examples, is in `.cursor/rules/<name>.mdc`. Cursor reads the same files, so each rule has one copy: when a rule changes, edit its `.mdc` file. This page keeps the short form of the rules most tasks need. Before you work in an area in the table, read its files.

| When you | Read first |
| --- | --- |
| write or change Python | `explain-in-docstrings`, `google-style-docstrings`, `explicit-names`, `keyword-arguments`, `junior-readable-code`, `service-classes`, `python-line-length` |
| fix a bug or change behavior | `root-cause-fixes`, `investigate-before-changing` |
| write any reply | `junior-explanations` |
| touch `frontend/**/*.{ts,tsx,css}` | `frontend-design-guidelines`, `frontend-api-data`, `frontend-type-scale`, `frontend-theme-tokens`, `frontend-truncated-text`, `frontend-layout-grid` |
| touch `**/*.sql` | `sql-idempotent-ddl` |

## Python

**Docstrings** (every module, class, function, method).
- Write the docstring in the same edit that adds the code. When you change code, update its docstring in that edit. Leave untouched functions alone.
- Line 1 is a one-line summary that ends with a period. Then a short paragraph: what happens, and more importantly why (the reason, the rule, what would go wrong without it). Write for a junior engineer, define a term the first time it appears, and use no metaphors. Do not restate the signature.
- Use Google style: `Args:`, `Returns:`, `Yields:`, `Raises:`, `Attributes:`, `Example:`, entries as `name: description.` with no types, and no empty sections. Never reST (`:param`) or NumPy.
- Before you finish, re-read the docstring of every function you changed and fix each sentence that is now false. In a `.py` file you edit, rewrite every non-Google docstring (keep the meaning).

**Names.**
- Name the role, not the type (`pending_tool_requests`, not `items`). No abbreviations or single letters, except `i`/`j` in short arithmetic and units (`ms`, `kmh`, `utc`).
- Put the unit in the name (`deadline_seconds`). Booleans read as a question (`is_within_budget`). Collections are plural and say what they hold. Functions are verb phrases.
- When a function picks, filters, ranks, or decides, its name states the rule (`_pick_highest_ranked_match_in_named_city`, not `choose_match`).
- Parameters follow the same rules. When you rename, update every call site, docstring, and test in the same edit.

**Keyword arguments.** Pass every argument by name at every call site, including the first, and including when the variable has the same name (`repository=repository`). A definition with more than one parameter puts `*` after `self`. Exceptions: obvious built-ins (`len(items)`, `str(value)`, `isinstance(x, int)`, `print(message)`), positional-only third-party APIs (`/`), and `*args` unpacking. Convert positional calls only on lines you touch.

**Code a junior can follow.**
- One function, one job you can name in a sentence. Use a straight sequence with named intermediate values, and at most about two levels of branching (deeper becomes its own function).
- Expand nested comprehensions, stacked ternaries, and one-line chains into named steps. A filter, a sort, or a "most recent" choice gets its own named step.
- Add a helper only when the same steps appear more than once and the helper's name says the action.

**Line length.** Every line in a `.py` file, including docstrings and comments, is 80 characters or fewer. Break long calls one keyword argument per line with a trailing comma, never with a backslash, and never shorten a name to fit. Shorten only lines you touch.

**Classes.**
- Start with module-level functions. Use a class only for state shared between calls, collaborators injected once and reused, or an object built once and called many times.
- Name it `<Job>Service`, in `<job>_service.py`, one primary class per module. Public methods have plain names, private ones start with `_`. Pass collaborators into `__init__`; never build them inside.
- No pass-through methods or classes. One class owns each resource (a table, an HTTP API, a connection). `DbService` stays generic (the connection plus `call_sp_one`, `call_sp_one_or_none`, `call_sp_many`); the service that uses a stored function owns the method that wraps it.
- A stateless rule is a function, never an injected class. Inject only what a test replaces (database, model client, clock).

## Working on a change

**Investigate before changing.** The files named in a request are not the whole scope. Read the code, then follow dependencies, consumers, and code paths, and think about interfaces, database models, and tests. Ask when two designs would behave differently for the user.

**Fix the root cause.** Before the first edit, name the wrong result, the type or function or data flow that produces it, and whether the cause is a local mistake or a rule the design does not enforce. Fix it in the design, even when that means rewriting a class and its callers, if the fix leaves one place owning the rule. Remove repeated or duplicated work in the same change. Leave code that is not part of the cause alone.

## Every reply

This is a learning project, so every explanation teaches someone who does not know the codebase.
- Use the real name from the code, then say what it does. Define each term the first time it appears.
- Write full sentences that say who does what to which thing. Use no figurative words for a mechanism ("gate", "owns", "sound finished").
- Give the reason and a concrete case from this repo, including what breaks without the rule.
- Answer only the question asked. Leave out neighboring classes, history, and comparisons; offer one in a single closing sentence.
- Open by saying how many things you will cover. Give each its own paragraph. Write flows as numbered lists with one sentence per step. Match the length to the question.

## Frontend (summary; read the files above before editing)

Domain values (cities, locations, plan fields) come from props or API route functions, never literals or mock data. Text sizes use the `text-<role>` type scale in rem, colors and shadows use theme tokens, cut-off text uses `TruncatedText`, and layout uses the grid, spacing, radius, layer, and motion scales. No hex colors, pixel font sizes, half-step spacing, or Tailwind's built-in palette and sizes. `npm run lint` fails on off-scale classes. Never hardcode a bespoke value (`w-[137px]`, `text-[13px]`, an inline pixel `style`): use the named scale, or add a new step to `index.css` when none fits.

## SQL migrations (summary; read `sql-idempotent-ddl` before editing)

- An applied versioned script is never edited. A new table gets one script (`V<schema>.<table>.000`). A change to an existing table gets a new script with the next update number (`V1.008.001`, then `.002`) that holds the `ALTER TABLE` statements and any backfill for existing rows. The user runs `make migrate` after any schema or table change, so say in your reply that one is needed, but do not run it against their database. A schema or table change is never a reason to pick a weaker design: recommend and build the best design for the code, and let the update script carry the cost. Repeatable scripts (constraints, indexes, views, functions) are still edited in place.
- A `000` versioned script (`V<schema>.<table>.000__planner.<table>.sql`, for example `V1.008.000__planner.plan.sql`) creates one table and holds columns only; an update script (`001` and up) holds only the `ALTER TABLE` statements for that table. Each schema owns one `V` number that no other schema uses. Constraints, comments, and indexes go in one repeatable script per table (`R__planner.<table>.sql`), written as drop, then create, with no `CASCADE`. A foreign key lives in the file of the table it points at.
- A new table takes the next table number in its schema. A view is a repeatable script in the schema's `views/` folder, named `R__planner.<tier>_view_<name>.sql`: `0_` reads only tables, `1_` reads a `0_` view, so it runs before the functions.
- Tables are singular, views are plural. Every DDL statement is idempotent (`IF NOT EXISTS`, `IF EXISTS`, `CREATE OR REPLACE`).
