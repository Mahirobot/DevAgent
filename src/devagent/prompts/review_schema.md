## Output contract

Your final message (once you are done calling tools) MUST be exactly one JSON
object and nothing else, matching this shape:

```json
{
  "summary": "string, 1-3 sentences",
  "findings": [
    {
      "file": "string, path as given in the input",
      "line": 42,
      "severity": "blocker | warning | nit",
      "title": "short string",
      "explanation": "string, why this matters",
      "suggested_fix": "string or null",
      "source": "agent | ruff | pylint"
    }
  ],
  "generated_tests": [
    {
      "target": "string, function or class name the test covers",
      "code": "string, full pytest source"
    }
  ],
  "test_run": {
    "passed": 0,
    "failed": 0,
    "errors": 0,
    "output": "string, raw pytest output"
  }
}
```

Notes:
- `line` may be `null` if a finding isn't tied to one specific line.
- `suggested_fix` may be `null`.
- `test_run` may be `null` only if `run_generated_tests` was never called.
- Include every static-analysis finding you received from `run_static_analysis`
  in `findings` (unchanged in meaning), alongside your own `source: "agent"`
  findings.
- Do not wrap the JSON in a markdown code fence. Do not include any text before
  or after it.
