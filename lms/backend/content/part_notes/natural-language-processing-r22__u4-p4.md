### Recap: logical forms from Part Three
- Logical forms: Precise formulas checked in a world
- Events: One event, named roles
- Lambda expressions: Meaning built from words
- Reasoning: Rules add new facts

### Today in five steps
- Semantic networks: Nodes, links, inheritance
- Frames: Slots filled by role labels
- Graph meaning: AMR and how it is scored
- Question answering: Match a pattern
- Modern systems: Neural parsers and unit recap

### A small semantic network
- Nodes are things and classes
- Links such as is a join them
- Properties sit on the nodes

### Answering by walking up the network
- Start at the node in the question
- Climb until a node defines it
- The nearest definition wins

### Semantic network versus logic
- Drawn as nodes and links | Written as formulas
- Inheritance is built in | Inheritance needs rules
- Easy to read and browse | Precise, with exact quantifiers
- Weak at negation and scope | Strong at scope and proof

### A frame: slots and fillers
- A frame is a template with slots
- Each slot has a type
- An instance fills the slots

### Filling a frame from role labels
- Role labels come from Part Two
- Each label fills one slot
- No role, so the slot stays empty

### Abstract Meaning Representation
- Nodes are concepts, such as want-01
- Edges are roles, such as ARG0
- One node can have two incoming edges

### Reading an AMR triple by triple
- Read the text from left to right
- Each triple adds a node or an edge
- The second edge into p is shared

### The AMR in numbers
- 5: Nodes: want, person, name, read, book
- 5: Relations between nodes
- 1: Attribute: the name text Ravi
- 11: Triples in all, with the five concepts

### Same sentence, two representations
- Same events, same roles
- AMR is a graph, logic a formula
- Articles and word order are dropped

### Scoring a predicted graph
- Count the triples that match
- Search for the best variable match
- Precision, recall and F1 as before

### Question answering over frames
- Turn the question into a pattern
- Match it against each frame
- Read the answer from the slot

### Questions and answers
- Who gave Ravi a book? | recipient = ravi | asha
- Where did Asha give a book? | giver = asha | library
- Where did Meera give a book? | giver = meera | not recorded
- Who wants to read the book? (AMR) | want-01 with read-01 | Ravi

### Modern systems in brief
- Sequence generators: A neural model writes the graph as text
- Pretrained models: Large models need fewer labeled examples
- Knowledge graphs: Facts stored as triples for answering
- Evaluation: Smatch for graphs; answers for queries

### Recap of Unit IV
- Part 1: roles: Predicates, arguments, Prop Bank and Frame Net
- Part 2: role labeling: Candidates, features, perceptron, F1
- Part 3: logical forms: Quantifiers, events, lambda, reasoning
- Part 4: other systems: Networks, frames, AMR, question answering

### Exam tips and important questions
- Semantic networks | Nodes, is a links, inheritance; walk-up example
- Frame-based representation | Slots, types, fillers; fill from role labels
- AMR | Graph of concepts and roles; reentrancy; triples; Smatch
- Question answering | Question to pattern; match; read the slot

### Summary
- Semantic networks: Nodes and links with inheritance
- Frames: Typed slots filled from role labels
- AMR: A graph of triples, scored by overlap
- Question answering: A pattern matched against meaning

### References
- D. Bikel and I. Zitouni (eds.), Multilingual Natural Language Processing Applications, Pearson
- Reference book: D. Jurafsky and J. Martin, Speech and Language Processing
- Reference book: T. Siddiqui and U. Tiwary, Natural Language Processing and Information Retrieval
- Explanations, examples and numbers in this video are original
