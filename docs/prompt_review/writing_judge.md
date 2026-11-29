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

1. Identify the paragraph’s main topic and check that each sentence contributes to that central idea.  
2. Examine the logical flow: ensure that each sentence follows naturally from the one before, using clear transitions or implied connections.  
3. Look for any abrupt jumps, unrelated statements, or sentences that do not build on prior content; note the severity of such weaknesses.  
4. Assign a score: 5 if every sentence builds on the previous with no weaknesses; 4 if only one minor issue; 3 if a clear jump or weak link exists; 2 if several organizational problems force the reader to infer connections; 1 if the paragraph is a disordered heap of statements.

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
1. Identify the paragraph’s main topic and check that each sentence contributes to that central idea.  
2. Examine the logical flow: ensure that each sentence follows naturally from the one before, using clear transitions or implied connections.  
3. Look for any abrupt jumps, unrelated statements, or sentences that do not build on prior content; note the severity of such weaknesses.  
4. Assign a score: 5 if every sentence builds on the previous with no weaknesses; 4 if only one minor issue; 3 if a clear jump or weak link exists; 2 if several organizational problems force the reader to infer connections; 1 if the paragraph is a disordered heap of statements.
```

### Fluency (all)

```text
1. Read each sentence carefully, noting any grammatical errors, misspellings, or punctuation mistakes that could impede comprehension.  
2. Examine word choice and sentence structure for awkward phrasing, redundancy, or unnatural constructions that disrupt the flow of the paragraph.  
3. Judge the overall naturalness of the writing: does it read smoothly, or do errors and clumsy sentences slow the reader down?  
4. Based on the findings, assign a score: 5 = no errors and reads naturally; 4 = one or two minor slips or slightly awkward phrasings; 3 = several errors or awkward sentences; 2 = frequent errors that slow the reader; 1 = errors make the writing hard to understand.
```

### Relevance (all)

```text
1. Identify the task prompt and list all stated requirements (topic, position, intended reader, and any specific elements to include).  
2. Read the paragraph and verify that it addresses each requirement, staying on topic and targeting the intended reader.  
3. Note any omissions, misinterpretations, or off‑topic material that detracts from meeting the prompt.  
4. Assign a relevance score: 5 if every requirement is fully met with no off‑topic content; 4 if only one small gap or minor off‑topic material; 3 if a requirement is missing or mishandled; 2 if the paragraph only partly addresses the task; 1 if it fails to address the task.
```

### Argument strength (persuasive)

```text
1. Identify whether the paragraph states a clear, specific claim aimed at the intended reader.  
2. Check that the paragraph offers strong, specific reasons or evidence that directly support the claim.  
3. Verify that the paragraph anticipates and addresses at least one likely objection or counter‑argument.  
4. Assign a score: 5 if claim, support, and objection handling are all strong and no weaknesses; 4 if one of these elements is weak; 3 if support is generic or no objection is addressed; 2 if the claim is unclear or weak; 1 if there is no discernible argument.
```

### Clarity for the reader (explanation)

```text
1. Identify the target reader and confirm that the vocabulary and concepts are appropriate for that level.  
2. Check that the paragraph follows a logical order, with each sentence building clearly on the previous one.  
3. Verify that any examples or analogies are concrete, accurate, and help the reader grasp the idea.  
4. Assign a score: 5 if the explanation is fully clear, correct, and helpful; 4 if it is clear with one minor issue; 3 if it is mostly understandable but contains some vague or slightly technical parts; 2 if it is hard to follow or contains factual errors; 1 if it is confusing or largely wrong.
```
