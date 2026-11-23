# writing_steps_generator  (version v1)

- SHA-256: `a7717a32c51a8f6b4f0d5235639367d2dfcb99d51daae59ea4c72aa2a98f72d3`
- Role: steps_generator, arm: writing
- Source: G-Eval auto chain-of-thought (pp. 2-3): the model writes the evaluation steps from the task and criterion
- Use: run ONCE per criterion before the pilot via scripts/generate_eval_steps.py, which freezes the output in writing_eval_steps.json. Never regenerate during the study.
- Note: Shown for the first criterion (Coherence); the script runs it once per criterion.
- Placeholders: criterion_definition

## user message

```text
You will be given one piece of writing (a single paragraph of about 150 words) produced for a writing task. Your task is to rate the writing on one metric.

Evaluation Criteria:

Coherence (1-5) - the collective quality of all sentences. The writing should be well-structured and well-organized. It should not just be a heap of related information, but should build from sentence to sentence to a coherent body of information about the topic.
Score guide: 5 = every sentence builds on the one before and the paragraph could not be reorganised to read better; 4 = well organised, with one small weakness; 3 = understandable but with a clear weakness, such as a jump between ideas or a sentence that does not build on what came before; 2 = several organisational problems, so the reader has to work out how the ideas connect; 1 = a heap of related statements with no clear order. Give 5 only when there is no weakness at all on this criterion.

Write the Evaluation Steps a careful grader should follow to assign this score: three or four short numbered steps, the last of which assigns the score on the stated scale. Every step must concern this metric only, not other qualities of the writing, and together the steps must cover every part of the metric's definition. Output only the numbered steps.
```
