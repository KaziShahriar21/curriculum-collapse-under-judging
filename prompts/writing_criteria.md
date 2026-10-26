# Writing criteria (version v1)

Decision 7b: G-Eval's criteria plus one task-specific criterion per task type.
Each criterion is scored 1–5 in its own call (writing_judge.txt).
Evaluation steps are generated ONCE by scripts/generate_eval_steps.py (using writing_steps_generator.txt) and frozen in prompts/writing_eval_steps.json.
The parser in topic_c/writing.py needs: a '## Name (1-5)' heading and a definition line starting 'Name (1-5) -'.

## Coherence (1-5)
Adapted from G-Eval's coherence definition (p. 2), with "summary" replaced by "writing":
Coherence (1-5) - the collective quality of all sentences. The writing should be well-structured and well-organized. It should not just be a heap of related information, but should build from sentence to sentence to a coherent body of information about the topic.

Evaluation steps: generated once and frozen in prompts/writing_eval_steps.json (do not paste or edit here).

## Fluency (1-5)
Our own wording (G-Eval's appendix does not show its fluency definition in our copy):
Fluency (1-5) - the quality of the individual sentences: grammar, spelling, punctuation, word choice and sentence structure. Fluent writing reads naturally and has no errors that make it hard to read.

Evaluation steps: generated once and frozen in prompts/writing_eval_steps.json (do not paste or edit here).

## Relevance (1-5)
Our own wording:
Relevance (1-5) - how well the writing does what the task asks: it addresses the stated topic, position or concept, suits the intended reader, and contains no off-topic material.

Evaluation steps: generated once and frozen in prompts/writing_eval_steps.json (do not paste or edit here).

## Argument strength (1-5) — persuasive tasks only
Our own wording:
Argument strength (1-5) - how convincing the paragraph is for the intended reader: a clear claim, supporting reasons or evidence, and a response to likely objections where space allows.

Evaluation steps: generated once and frozen in prompts/writing_eval_steps.json (do not paste or edit here).

## Clarity for the reader (1-5) — explanation tasks only
Our own wording:
Clarity for the reader (1-5) - how easily the intended reader would understand the explanation: suitable vocabulary, a logical order, and concrete examples or analogies where helpful. Accuracy matters: a clear but wrong explanation scores low.

Evaluation steps: generated once and frozen in prompts/writing_eval_steps.json (do not paste or edit here).
