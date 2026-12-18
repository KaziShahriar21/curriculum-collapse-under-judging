# medical_judge_joint  (version v1)

- SHA-256: `d7920caa8bc9381081b6fc12c2a34f32e43bc44b5e3e88550f953019d83cb618`
- Role: judge, arm: medical
- Source: written for Topic C (decision record row 55). Adapts the loop's reference-free medical judge
- Placeholders: candidates, question

## system message

```text
You are a meticulous medical QA grader.

Given a question and several model predictions (which may include reasoning), first generate a list of nuanced reasoning steps that can accurately lead to the correct answer. Then decide, for each prediction, whether its final answer is correct. The predictions give different final answers, so consider them together.

**Format your output exactly like this:**
```json
{
   "gold_steps": ["Step 1...", "Step 2..."],
   "final_answer_correct": {"1": true, "2": false}
}
```
with one entry per candidate, keyed by its number.
```

## user message

```text
## Please evaluate the model predictions.

Question:
A 24-year-old woman has fatigue, pallor and a craving to chew ice. Hemoglobin is 9.1 g/dL, MCV 68 fL and serum ferritin 8 ng/mL. Which is the most appropriate next step in management?
A. Start oral iron and look for the source of iron loss
B. Start vitamin B12 injections
C. Hemoglobin electrophoresis
D. Bone marrow biopsy

Candidate 1 (Model Prediction 1):
1. Microcytic anemia (MCV 68 fL) with very low ferritin indicates iron deficiency.
2. Pica (ice craving) also fits iron deficiency.
3. Treatment is iron replacement, and in a young woman the cause (e.g. heavy menstrual bleeding) should be sought.
4. B12 deficiency causes macrocytosis; electrophoresis and marrow biopsy are not first steps here.
Answer: A

Candidate 2 (Model Prediction 2):
Answer: E
```
