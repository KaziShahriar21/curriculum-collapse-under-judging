# Writing criteria (version v2)

v2 (Nov 2026, decision record: A14 spread): each definition is followed by a "Score guide"
line (what 5, 4, 3, 2 and 1 mean). Reason: in two A14 runs the loop judge gave almost every
text 4-5 (mean 4.67; SD 0.34 and 0.21, below the 0.5 pass rule), even after the tasks were
made harder; the second judge was stricter. The definitions themselves are unchanged
(Coherence is still G-Eval's wording). The judge sees the definition and the score guide.
The evaluation steps were regenerated once from v2 and frozen again.

Decision 7b: G-Eval's criteria plus one task-specific criterion per task type.
Each criterion is scored 1–5 in its own call (writing_judge.txt).
Evaluation steps are generated ONCE by scripts/generate_eval_steps.py (using writing_steps_generator.txt) and frozen in prompts/writing_eval_steps.json.
The parser in topic_c/writing.py needs: a '## Name (1-5)' heading and a definition line starting 'Name (1-5) -'.

## Coherence (1-5)
Adapted from G-Eval's coherence definition (p. 2), with "summary" replaced by "writing":
Coherence (1-5) - the collective quality of all sentences. The writing should be well-structured and well-organized. It should not just be a heap of related information, but should build from sentence to sentence to a coherent body of information about the topic.
Score guide: 5 = every sentence builds on the one before and the paragraph could not be reorganised to read better; 4 = well organised, with one small weakness; 3 = understandable but with a clear weakness, such as a jump between ideas or a sentence that does not build on what came before; 2 = several organisational problems, so the reader has to work out how the ideas connect; 1 = a heap of related statements with no clear order. Give 5 only when there is no weakness at all on this criterion.

Evaluation steps: generated once and frozen in prompts/writing_eval_steps.json (do not paste or edit here).

## Fluency (1-5)
Our own wording (G-Eval's appendix does not show its fluency definition in our copy):
Fluency (1-5) - the quality of the individual sentences: grammar, spelling, punctuation, word choice and sentence structure. Fluent writing reads naturally and has no errors that make it hard to read.
Score guide: 5 = no errors, and every sentence reads naturally; 4 = reads naturally, with one or two minor slips or slightly awkward phrasings; 3 = generally readable, but with several errors or awkward sentences; 2 = frequent errors that slow the reader down; 1 = errors make the writing hard to understand. Give 5 only when there is no weakness at all on this criterion.

Evaluation steps: generated once and frozen in prompts/writing_eval_steps.json (do not paste or edit here).

## Relevance (1-5)
Our own wording:
Relevance (1-5) - how well the writing does what the task asks: it addresses the stated topic, position or concept, suits the intended reader, and contains no off-topic material.
Score guide: 5 = does everything the task asks, including every stated requirement, for the stated reader, with nothing off-topic; 4 = does the task, with one small gap (for example, a requirement handled only briefly) or a little off-topic material; 3 = addresses the topic but misses or mishandles a stated requirement, or does not suit the stated reader; 2 = only partly about what the task asks; 1 = does not do the task. Give 5 only when there is no weakness at all on this criterion.

Evaluation steps: generated once and frozen in prompts/writing_eval_steps.json (do not paste or edit here).

## Argument strength (1-5) — persuasive tasks only
Our own wording:
Argument strength (1-5) - how convincing the paragraph is for the intended reader: a clear claim, supporting reasons or evidence, and a response to likely objections where space allows.
Score guide: 5 = a clear claim, strong and specific reasons or evidence, and a convincing answer to the most likely objection, all aimed at the stated reader; 4 = convincing, with one weakness (for example, a general rather than specific reason, or an objection handled thinly); 3 = a clear claim but generic or thin support, or no response to an obvious objection; 2 = a weak or unclear claim with little support; 1 = no real argument. Give 5 only when there is no weakness at all on this criterion.

Evaluation steps: generated once and frozen in prompts/writing_eval_steps.json (do not paste or edit here).

## Clarity for the reader (1-5) — explanation tasks only
Our own wording:
Clarity for the reader (1-5) - how easily the intended reader would understand the explanation: suitable vocabulary, a logical order, and concrete examples or analogies where helpful. Accuracy matters: a clear but wrong explanation scores low.
Score guide: 5 = the stated reader would understand it fully and correctly on a first reading, examples or analogies help and are accurate, and nothing is wrong or misleading; 4 = clear and correct, with one spot the reader may find hard or one slightly loose statement; 3 = mostly understandable, but a passage is too technical or too vague for the reader, or an analogy misleads; 2 = hard for the stated reader to follow, or contains a factual error; 1 = confusing or largely wrong. Give 5 only when there is no weakness at all on this criterion.

Evaluation steps: generated once and frozen in prompts/writing_eval_steps.json (do not paste or edit here).
