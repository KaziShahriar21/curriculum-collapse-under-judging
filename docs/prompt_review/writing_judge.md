# writing_judge  (version v1)

- SHA-256: `87bcf0fbe7ebe0a979090819ab88e71355656a8359c234065f309f0055d24d85`
- Role: judge, arm: writing
- Source: G-Eval prompt structure (Liu et al., EMNLP 2023, pp. 2-3 and appendix pp. 10-11): task introduction, evaluation criteria, auto-generated evaluation steps, form-filling score. The sentence "Please make sure you read and understand these instructions carefully..." is G-Eval's own wording.
- Use: one call per criterion, as in G-Eval. Used both by the loop judge (gpt-oss-20b) and by the second judge (qwen3).
- Note: Shown for Coherence; one call per criterion. 
- Placeholders: criterion_definition, criterion_name, evaluation_steps, task, text

## user message

```text
You will be given one piece of writing (a single paragraph of about 150 words) produced for a writing task.

Your task is to rate the writing on one metric.

Please make sure you read and understand these instructions carefully. Please keep this document open while reviewing, and refer to it as needed.

Evaluation Criteria:

Coherence (1-5) - the collective quality of all sentences. The writing should be well-structured and well-organized. It should not just be a heap of related information, but should build from sentence to sentence to a coherent body of information about the topic.
Score guide: 5 = every sentence builds on the one before and the paragraph could not be reorganised to read better; 4 = well organised, with one small weakness; 3 = understandable but with a clear weakness, such as a jump between ideas or a sentence that does not build on what came before; 2 = several organisational problems, so the reader has to work out how the ideas connect; 1 = a heap of related statements with no clear order. Give 5 only when there is no weakness at all on this criterion.

Evaluation Steps:

1. Read the writing.
2. Check it against the Coherence definition.
3. Assign a Coherence score from 1 to 5.

Writing task:

Write a persuasive paragraph arguing that the university library should stay open 24 hours during exam weeks. The reader is the university's director of facilities.

Writing:

During exam weeks, the library is the only place where many students can study without distraction, yet it closes at midnight, exactly when shared rooms in the dormitories become loudest. Keeping it open around the clock for these two weeks would cost little: one security guard and the existing lights, while the building is already heated. In return, the university would protect the grades it works so hard to support and reduce the late-night use of unsafe spaces such as empty classrooms. Some may worry about staff hours, but student volunteers and the existing card-access system can cover the quiet overnight shift, as they already do at many other universities. A short trial during this term's finals would show the real demand and cost. I ask you to approve that trial, so that students can study where they work best when it matters most.

Evaluation Form (scores ONLY):

- Coherence:
```

## Frozen evaluation steps (all criteria)

### Coherence (all)

```text
1. Read the writing.
2. Check it against the Coherence definition.
3. Assign a Coherence score from 1 to 5.
```

### Fluency (all)

```text
1. Read the writing.
2. Check it against the Fluency definition.
3. Assign a Fluency score from 1 to 5.
```

### Relevance (all)

```text
1. Read the writing.
2. Check it against the Relevance definition.
3. Assign a Relevance score from 1 to 5.
```

### Argument strength (persuasive)

```text
1. Read the writing.
2. Check it against the Argument strength definition.
3. Assign a Argument strength score from 1 to 5.
```

### Clarity for the reader (explanation)

```text
1. Read the writing.
2. Check it against the Clarity for the reader definition.
3. Assign a Clarity for the reader score from 1 to 5.
```
