### Recap: where we stand
- Parse tree: Words grouped into phrases
- Compositional meaning: The parts build the whole
- Semantic roles: Who did what to whom
- Role labeling: Labels found by a classifier

### Today in five steps
- Logic basics: Constants, predicates, quantifiers
- Sentences to formulas: Translate and test in a world
- Events: One event, named roles
- Lambda expressions: Build meaning from words
- Reasoning: New facts from rules

### The parts of a logical formula
- Constants: Names of things: asha, ravi, b1
- Predicates: Properties and relations: book, read
- Variables: Placeholders: x, y, z
- Connectives: and, or, not, implies
- Quantifiers: For all, there exists

### A small world to test sentences in
- Three students and two books
- Three facts: who read what
- A formula is true or false here

### Sentences and their formulas
- Ravi is a student. | $\text{student}(\text{ravi})$ | true
- Asha read a book. | $\exists x\,(\text{book}(x) \land \text{read}(\text{asha}, x))$ | true
- Meera read every book. | $\forall x\,(\text{book}(x) \rightarrow \text{read}(\text{meera}, x))$ | false
- Every student read a book. | $\forall s\,(\text{student}(s) \rightarrow \exists b\,(\text{book}(b) \land \text{read}(s, b)))$ | true
- A book was read by every student. | $\exists b\,(\text{book}(b) \land \forall s\,(\text{student}(s) \rightarrow \text{read}(s, b)))$ | false
- No student read every book. | $\neg \exists s\,(\text{student}(s) \land \forall b\,(\text{book}(b) \rightarrow \text{read}(s, b)))$ | true

### Checking the two readings
- Reading 1: a book for each student
- Reading 2: one book for all students
- Same words, different truth values

### Scope ambiguity
- Every student, then a book: true
- A book, then every student: false
- The order of quantifiers is the scope

### Plain predicates versus events
- give(asha, ravi, b1) has a fixed number of places | One event with any number of roles
- Adding a place needs a new predicate | Adding a place is one more conjunct
- Entailments must be written by hand | Dropping a conjunct gives them
- Roles hide in the argument order | Roles are named: agent, theme

### One event, named roles
- The event e1 is a thing
- Roles are edges to the participants
- The place is one more edge

### What follows from what
- Asha gave Ravi a book in the library. | Asha gave Ravi a book. | yes: drop a conjunct
- Asha gave Ravi a book. | Asha gave Ravi a book in the library. | no: not stated
- A book was read by every student. | Every student read a book. | yes: no counter-example
- Every student read a book. | A book was read by every student. | no: our world refutes it
- Asha gave Ravi a book. | Ravi has a book. | yes, with a rule

### Building meaning with lambda
- Each word has a function meaning
- Beta reduction plugs in an argument
- The result is checked in the world

### Meaning composed up the tree
- Each node carries a lambda term
- A parent applies one child to the other
- The root holds the formula

### Reasoning with formulas
- Facts come from the sentences
- Rules add new facts, round by round
- Stop when nothing new appears

### The reasoning in numbers
- 11: Facts from the two sentences
- 2: Rules about giving and reading
- 4: Derived facts in two rounds
- 2 of 3: Questions answered yes

### Three languages, one logical form
- English, Hindi and Telugu sentences
- One event formula for all three
- The parser handles the language

### Strengths and limits of logical forms
- Precise: Every claim can be checked
- Inference: New facts follow by rules
- Needs knowledge: The world and rules must be supplied
- Fragile: Vague or figurative language is hard

### Exam tips and important questions
- Parts of first-order logic | Constants, predicates, variables, connectives, quantifiers
- Translate a sentence to logic | Choose predicates, quantifiers, scope; give the formula
- Why event semantics | One event, named roles, details as conjuncts
- Lambda and beta reduction | Word meanings as functions; reduce step by step

### Summary
- First-order logic: Constants, predicates, quantifiers
- Scope: One sentence, two readings, two truth values
- Events and lambda: Named roles; meaning built by beta reduction
- Reasoning: Rules add facts until nothing new appears

### References
- D. Bikel and I. Zitouni (eds.), Multilingual Natural Language Processing Applications, Pearson
- Reference book: D. Jurafsky and J. Martin, Speech and Language Processing
- Reference book: T. Siddiqui and U. Tiwary, Natural Language Processing and Information Retrieval
- Explanations, examples and numbers in this video are original
