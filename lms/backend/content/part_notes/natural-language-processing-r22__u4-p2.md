### Recap: roles from Part One
- Predicate, arguments: A verb and its participants
- Core and adjunct: Required parts and optional parts
- Thematic roles: Agent, patient, instrument
- Prop Bank labels: Arg0, Arg1, and modifiers

### Today in five steps
- The task: Labels from a parse tree
- Features: Path, phrase type, voice, head word
- Learning: A small perceptron
- Scoring: Precision, recall, F1
- Other languages: Hindi and Telugu

### The pipeline
- Parse: Build the tree of the sentence
- Find the predicate: Usually a verb
- List candidates: Noun and prepositional phrases
- Label each one: A role or NONE
- Check and output: Keep the consistent labels

### Candidate phrases in a tree
- The parser gives the tree
- Candidates: noun and prepositional phrases
- Each gets a role or NONE

### Features of a phrase
- Phrase type | The kind of phrase | PP
- Path | The route in the tree to the predicate | PP↑VP↓VBD
- Position | Before or after the predicate | after
- Voice | Active or passive sentence | active
- Head word | The main word of the phrase | garden
- Preposition | The first word of a PP | in

### Building the path feature
- Start at the candidate phrase
- Climb to the common ancestor
- Descend to the predicate

### Active and passive paths
- Every candidate has its own path
- Passive: same role, another path
- So the voice is a useful feature

### The training set
- 12: Sentences with a tree and gold labels
- 45: Candidate phrases in all
- 34: Phrases that are arguments
- 11: Phrases labeled NONE

### How often each label occurs
- Arg0 and Arg1: 12 each
- Rare labels have few examples
- NONE: 11 phrases

### Learning the labels pass by pass
- Score every label for a phrase
- A wrong guess shifts the scores
- Mistakes fall pass by pass

### Predictions on the test sentences
- The children (played) | Arg0 | Arg0
- in the garden | ArgM-LOC | ArgM-LOC
- The window (was broken) | Arg1 | Arg1
- by Ravi | Arg0 | Arg0
- to Ravi (sold) | Arg2 | Arg2
- on Monday | ArgM-TMP | Arg3
- Ravi (gave Ravi a book) | Arg2 | Arg1

### Scoring the output
- A hit needs the right span and label
- Count correct, wrong and missed
- Then precision, recall and F1

### Precision, recall and F1
- 10: Correct: right span and right label
- 2: Wrong or extra predictions
- 2: Missed gold arguments
- 0.83: F1: precision 0.83 and recall 0.83

### Features decide the accuracy
- Phrase type alone: F1 0.29
- Adding position and path: 0.58
- Adding head word and preposition: 0.83

### Making the labeler better
- Two stages: First argument or not, then which role
- Constraints: No overlaps; each core role once
- Joint reranking: Pick the best whole labeling
- Neural models: Learn from the words with fewer hand features

### Where the arguments stand
- English: arguments on both sides
- Hindi: all before the verb
- Telugu: the same, with endings

### English versus Hindi and Telugu
- Roles shown by order and prepositions | Roles shown by markers and endings
- Subject first, object after the verb | Verb last, nouns can be reordered
- Large annotated corpora exist | Much smaller role data in most cases
- The tree path is a strong feature | Case markers become the key features

### Exam tips and important questions
- Define semantic role labeling | Task, pipeline steps, one label per candidate
- Features for role labeling | Path, phrase type, position, voice, head word
- Evaluate a labeler | Span and label match; precision, recall, F1
- Roles in Hindi or Telugu | Markers, verb last, less data

### Summary
- A classification task: One label per candidate phrase
- Features: Path, type, position, voice, head word
- Scoring: Precision, recall and F1: 0.83 here
- Other languages: Markers, verb last, less data

### References
- D. Bikel and I. Zitouni (eds.), Multilingual Natural Language Processing Applications, Pearson
- Reference book: D. Jurafsky and J. Martin, Speech and Language Processing
- Reference book: T. Siddiqui and U. Tiwary, Natural Language Processing and Information Retrieval
- Explanations, examples and numbers in this video are original
