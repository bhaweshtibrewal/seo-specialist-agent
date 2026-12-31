# Monthly AI-answer run

The point is comparability. Same questions, same wording, same engines, every month.

## One owner, one schema

`ai-visibility-analyst-agent` owns the AI-answer method, the question set and the CSV schema for the whole crew. This
skill only runs it on schedule. Leave it out until search itself brings visitors. Do not keep a second question set or a second column set.

With that repo installed, run its script:

```bash
python3 answer_check.py plan --brand "<brand>" --category "<category>" --problem "<problem>" --out checks/<date>-ai/
# a person or an approved tool asks each question and saves each raw answer under checks/<date>-ai/raw/
python3 answer_check.py detect checks/<date>-ai/sheet.csv --alias "<other name>" --domain <domain>
python3 answer_check.py score checks/<date>-ai/sheet.detected.csv --previous checks/<last>-ai/sheet.detected.csv
```

Without it, keep the same columns by hand so a later run can still be scored:

`run_date,engine,qid,repeat,kind,question,named,cited,cited_url,position,accurate,named_instead,answer_file`

## Rules that stay here

- Ask each question exactly as written, one per call, nothing added. New questions are new rows, never rewordings.
- Record the engine and the mode (web grounded or model knowledge only) and the region if known.
- Logins and paid API calls need the owner's yes. Free quotas may need the run spread over two days.
- Save every raw answer before scoring. A failed call is recorded with its exact error text.
- Brand questions measure accuracy. Reach counts only the other kinds.
- Never contact anyone on the "named instead" list.
