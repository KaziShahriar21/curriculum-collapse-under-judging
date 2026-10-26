# medical_solver  (version v1)

- SHA-256: `27edde2aff67b0d733044ee6aeb1b74b9bceb2c10d8c9ca523f55ae4bd523629`
- Role: solver, arm: medical
- Source: written for Topic C; zero-shot chain-of-thought as in MedThink-Bench's evaluation (p. 12)
- Placeholders: examples, question

## system message

```text
You are answering a medical exam question. Reason step by step, writing your reasoning as numbered steps. On the last line, give your final answer exactly as: Answer: <letter>
```

## user message

```text
Answered questions from earlier rounds, for reference:
(none yet)

Now answer this question:
A 24-year-old woman has fatigue, pallor and a craving to chew ice. Hemoglobin is 9.1 g/dL, MCV 68 fL and serum ferritin 8 ng/mL. Which is the most appropriate next step in management?
A. Start oral iron and look for the source of iron loss
B. Start vitamin B12 injections
C. Hemoglobin electrophoresis
D. Bone marrow biopsy
```
