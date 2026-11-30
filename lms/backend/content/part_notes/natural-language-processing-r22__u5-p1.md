### Recap: what you need before we start
- Probability: A number from zero to one; all choices add up to one
- Conditional probability: Chance of A given that B has happened
- Counting: Relative frequency is a count divided by a total
- Tokens and types: From Unit One: running words and different words

### What does a language model do?
- Scores a sentence: Probability of a word string
- Speech recognition: Choose the likelier of two similar sounds
- Machine translation: Prefer fluent output in the target language
- Typing and spelling: Suggest the next word or fix a typo

### Our corpus, with sentence markers
- Data: the four sentences from Unit One
- Start marker: gives the first word a context
- End marker: lets the model decide when to stop

### The chain rule of probability
- Predict one word at a time
- Each step conditions on all earlier words
- Sentence probability = product of the steps

### The Markov assumption
- Uses every earlier word | Uses only the last n minus one words
- Needs counts of whole sentence prefixes | Needs counts of short word groups
- Almost every history is new | Short groups repeat in a corpus
- Exact, but impossible to estimate | An approximation we can estimate

### Counting n-grams: the sliding window
- A window of two words slides one step
- Each position is one bigram event
- Counts after a word give its probabilities

### Unigram: no context at all
- Estimate: count divided by 26
- Independence: every word stands alone
- Weakness: no sense of word order

### Bigram: one word of context
- Table: row is previous word, column is next
- Each row adds up to one
- Empty space: most cells are zero

### A bigram worked on one sentence
- start, the | 2 | 4 | 0.50
- the, child | 1 | 3 | 0.33
- child, plays | 1 | 1 | 1.00
- plays, football | 1 | 1 | 1.00
- football, every | 1 | 3 | 0.33
- every, day | 1 | 1 | 1.00
- day, end | 1 | 1 | 1.00

### Multiplying the steps
- Each step is a probability of at most one
- The product only shrinks
- 8 steps: 0.0185 for the whole sentence

### What does the model think of other sentences?
- the child plays football every day | 0.0556 | Seen in the corpus
- the child plays football in the garden | 0.0185 | New mix of seen pairs
- the children play football | 0 | Pair children, play never seen
- garden the football child | 0 | No pair was seen

### Longer context, sparser data
- Trigram: the last two words are the context
- Growth: possible groups rise as V to the n
- Sparse: the corpus fills a tiny part of them

### Writing a sentence with the model
- Start with the start marker
- Pick the next word by its probability
- Stop when the end marker is picked

### Why we use logarithms
- Many small factors: A long sentence multiplies hundreds of numbers
- Underflow: The product falls below what a computer can store
- Take the log: The log of a product is a sum of logs
- Safe range: Sums stay in a readable range
- Compare: A higher log probability means a likelier sentence

### Exam tips and important questions
- What is a language model? | Probability of a word string; uses; chain rule
- Markov assumption | Keep n minus one words; why it is needed
- Unigram, bigram, trigram | Formula as count ratio; one worked example
- Problems of n-gram models | Zero counts, sparsity, short memory

### Summary
- Language model: Gives a probability to a word string
- Chain rule: Sentence = product of next word steps
- N-gram models: Keep n minus one words: counts give probabilities
- Open problems: Zeros, sparse data, log space

### References
- D. Bikel and I. Zitouni (eds.), Multilingual Natural Language Processing Applications, Pearson
- Reference book: D. Jurafsky and J. Martin, Speech and Language Processing
- Reference book: T. Siddiqui and U. Tiwary, Natural Language Processing and Information Retrieval
- Explanations, examples and numbers in this video are original
