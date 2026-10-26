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

Evaluation Steps:

1. Identify whether the paragraph has a clear central idea or topic sentence that signals the main focus.  
2. Examine the logical flow between sentences: look for smooth transitions, consistent sequencing, and absence of abrupt jumps or contradictions.  
3. Assess overall unity and organization: determine if every sentence contributes to the central idea, avoids digressions, and maintains a coherent structure throughout the paragraph.  
4. Based on the observations in steps 1‑3, assign a coherence score on the 1‑5 scale, where 5 indicates a perfectly structured, logically progressing, and unified paragraph, and 1 indicates a disjointed, poorly organized set of sentences.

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
1. Identify whether the paragraph has a clear central idea or topic sentence that signals the main focus.  
2. Examine the logical flow between sentences: look for smooth transitions, consistent sequencing, and absence of abrupt jumps or contradictions.  
3. Assess overall unity and organization: determine if every sentence contributes to the central idea, avoids digressions, and maintains a coherent structure throughout the paragraph.  
4. Based on the observations in steps 1‑3, assign a coherence score on the 1‑5 scale, where 5 indicates a perfectly structured, logically progressing, and unified paragraph, and 1 indicates a disjointed, poorly organized set of sentences.
```

### Fluency (all)

```text
1. Scan the paragraph for any grammatical errors, misspellings, or punctuation mistakes that disrupt the flow of reading.  
2. Examine word choice and sentence structure, noting any awkward phrasing, redundancy, or unnatural syntax that hinders smooth comprehension.  
3. Read the paragraph aloud to judge overall naturalness and readability, considering whether the sentences flow logically and sound natural.  
4. Based on the findings from steps 1–3, assign a Fluency score on the 1‑5 scale, where 5 indicates flawless, natural prose and 1 indicates frequent, distracting errors.
```

### Relevance (all)

```text
1. Identify the task prompt and confirm the stated topic, position, or concept that the writing is supposed to address.  
2. Read the paragraph and verify that every sentence contributes directly to that topic, position, or concept, with no digressions.  
3. Assess whether the language, tone, and content are appropriate for the intended reader (e.g., age, background, purpose).  
4. If the paragraph fully meets the above criteria, assign a score of 5; if it partially meets them, assign 4, 3, 2, or 1 accordingly, with 1 indicating almost no relevance.
```

### Argument strength (persuasive)

```text
1. Locate the paragraph’s central claim and verify it is explicitly stated.  
2. Evaluate the supporting reasons or evidence: are they relevant, specific, and logically linked to the claim?  
3. Check whether the paragraph anticipates and responds to likely objections or counter‑arguments.  
4. Assign a score of 1–5: 1 = no clear claim or no support, 5 = clear claim, strong, well‑evidenced, and fully addresses objections.
```

### Clarity for the reader (explanation)

```text
1. Verify that the vocabulary is appropriate for the intended audience and that terms are used correctly, ensuring no jargon or ambiguous words that could confuse the reader.  
2. Examine the logical flow of the paragraph, confirming that ideas progress in a clear, sequential order and that transitions between sentences and concepts are smooth and understandable.  
3. Identify whether the paragraph includes concrete examples, analogies, or illustrative details that help the reader grasp abstract points; note the quality and relevance of these aids.  
4. Based on the findings from steps 1–3, assign a clarity score on a 1–5 scale, where 5 indicates highly clear, accurate, and well-supported explanation, and 1 indicates poor clarity, confusing language, or lack of logical structure.
```
