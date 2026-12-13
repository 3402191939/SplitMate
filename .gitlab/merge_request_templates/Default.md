## Summary

<!-- What does this change do, and why? A sentence or two is enough. -->

## Linked issue

<!-- Closes #123 -->

## What was tested

<!-- How do you know this works? Which tests did you add or run, and did
you check it manually as well? -->

## Reviewer checklist

- [ ] I understand what this change does and why
- [ ] Every SQL query is parameterised -- no f-string, `%`-formatting or
      `+` concatenation builds a query out of a value (see
      `docs/conventions.md`)
- [ ] Tests were added for the new behaviour, and `make test` passes
- [ ] If this branch changes a lock file, run `make rebuild` before testing it
- [ ] Only one migration file is added by this merge request, if any (see
      `docs/conventions.md`)
- [ ] The pipeline is green
