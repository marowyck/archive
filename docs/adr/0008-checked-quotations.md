# 8. Quotations are checked by code

**Status:** accepted

A model can cite a source that does not say what it claims, or that does not exist.

**Decision.** The model must return the words that support each sentence, and code looks for them in
the passage. Only what is found becomes a citation. If nothing is found, the answer is withheld.

**Alternatives.** Asking a second model to judge costs more and can be wrong in the same way. The
citations feature of one vendor would make the others second class.

**Order of the answer.** The model writes the quotation, then the sentence, then whether it answered
the question. With granite4:micro, asking first whether it could answer made it refuse questions
that it could answer. Not asking made it give true sentences about something else.

**Cost.** Answers are longer, because they contain the quotations.
