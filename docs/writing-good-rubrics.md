# Writing rubrics that graders (human or LLM) agree on

1. **One idea per criterion.** "Accurate and concise" is two criteria. Mixed criteria get inconsistent grades.
2. **Binary beats 1-10.** "Does the first bullet state the biggest change and its direction?" is easier to agree on than "rate clarity 1-10". Use weights for importance instead of scales.
3. **Check with code whatever code can check.** Word limits, banned phrases, required terms and *numbers that are not in the source* are exact and free. Save the LLM judge for tone, relevance and reasoning.
4. **Use gates for deal-breakers.** An invented figure in an executive summary should fail the answer no matter how well written it is (`"gate": true`).
5. **Write the failure, not only the ideal.** "Does not claim causes the data does not show" catches a real failure mode; "is insightful" catches nothing.
6. **Calibrate before you trust it.** Grade a handful of responses yourself (good, mediocre, bad), run the rubric, and compare. Where they disagree, the criterion is ambiguous; rewrite it.
7. **Keep the source next to the answer.** A grader cannot judge grounding without the context the model had.
8. **Version rubrics like code.** A change in a criterion changes every past score. Keep rubrics in git and report which version produced a number.
