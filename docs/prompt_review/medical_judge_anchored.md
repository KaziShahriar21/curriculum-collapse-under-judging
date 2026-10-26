# medical_judge_anchored  (version v1)

- SHA-256: `cb5b816dbb424f75d38d5e78e1f45e8554d1fadeff3bbfcdbfd2b85efcfc8b46`
- Role: judge, arm: medical
- Source: VERBATIM from the MedThink-Bench released code (github.com/plusnli/MedThink-Bench, evaluator.py), SYSTEM_PROMPT + GRADE_TEMPLATE ("llm-explain-with-reference").
- Use: probe questions and the A6 comparison only (expert scoring points exist only for MedThink-Bench questions). Paper default: temperature 0.1, max_tokens 4096 (README).
- Placeholders: question, scoring_point, solution

## system message

```text
You are a meticulous medical QA grader.

Given a question, a ground-truth rationale, and a model’s prediction (which may include reasoning),
evaluate whether the prediction comprehensively mentions the ground-truth rationale.

Grade in a point-wise manner:
- The ground-truth rationale is considered mentioned only if **its main content** is **explicitly stated** in the model's prediction.
- **Do not award the statement** if any key information of the ground-truth rationale is missing from the model's prediction.
- **Do not award the statement** if any information in the model's prediction conflicts with the ground-truth rationale.
- **Do not award the statement** if only a small part of the ground-truth rationale is mentioned in the model's prediction.

Respond in the following JSON format:

{
  "judge_reason": "<brief explanation identifying why the prediction contains or does not contain the ground-truth rationale>",
  "contains_key_point": <contains_ground_truth_rationale> (a boolean value)
}
```

## user message

```text
## Please evaluate the model's prediction and provide your reasoning.

Question:
A 24-year-old woman has fatigue, pallor and a craving to chew ice. Hemoglobin is 9.1 g/dL, MCV 68 fL and serum ferritin 8 ng/mL. Which is the most appropriate next step in management?
A. Start oral iron and look for the source of iron loss
B. Start vitamin B12 injections
C. Hemoglobin electrophoresis
D. Bone marrow biopsy

Scoring Point:
Microcytic anemia with low ferritin indicates iron deficiency anemia.

Model Prediction:
1. Microcytic anemia (MCV 68 fL) with very low ferritin indicates iron deficiency.
2. Pica (ice craving) also fits iron deficiency.
3. Treatment is iron replacement, and in a young woman the cause (e.g. heavy menstrual bleeding) should be sought.
4. B12 deficiency causes macrocytosis; electrophoresis and marrow biopsy are not first steps here.
Answer: A
```
