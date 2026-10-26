# medical_oracle  (version v1)

- SHA-256: `0ea90037bf0ca5691e06aac29029ee72766ad971ad20394e9e2e1ef45ee2f48b`
- Role: oracle, arm: medical
- Source: same instructions as medical_solver, without examples
- Placeholders: question

## system message

```text
You are answering a medical exam question. Reason step by step, writing your reasoning as numbered steps. On the last line, give your final answer exactly as: Answer: <letter>
```

## user message

```text
A 24-year-old woman has fatigue, pallor and a craving to chew ice. Hemoglobin is 9.1 g/dL, MCV 68 fL and serum ferritin 8 ng/mL. Which is the most appropriate next step in management?
A. Start oral iron and look for the source of iron loss
B. Start vitamin B12 injections
C. Hemoglobin electrophoresis
D. Bone marrow biopsy
```
