### Recap: Unit V so far
- N-gram models: Next word from counts of short word groups
- Evaluation: Perplexity on held-out text; lower is better
- Smoothing, adaptation: Repair zeros; fit the model to a domain
- Model types: Classes, log-linear, syntactic and neural

### Topics as hidden themes
- Documents: six of our fourteen short texts
- Bag of words: order is ignored
- Hidden topics: school and cricket words go together

### The generative story of a topic model
- Topic mixture: Each document has its own mix of topics
- Pick a topic: For every word slot, choose a topic from the mix
- Pick a word: Each topic is a distribution over words
- Priors: Both distributions get a Dirichlet prior
- Run it backwards: Learn the topics from the documents

### Gibbs sampling in action
- Start: every word gets a random topic
- Sweep: resample each word's topic
- End: the log-likelihood has levelled off

### What the topics are about
- Cricket topic: ball, batsman, bowler, match
- School topic: class, book, lesson, read
- Names: we named the topics ourselves

### Every document is a mixture
- Pure documents: 81 to 94 percent one topic
- Document 13: 79 percent cricket
- Document 14: 44 percent cricket, 56 percent school

### From topics to a language model
- Model: probability of a word = mix of topic distributions
- Test: $K = 1$ is a plain unigram, perplexity 43.1
- Two topics: perplexity 29.4; more do not help here

### Why multilingual is harder
- Morphology: Many word forms: vocabulary explodes
- Word order: Hindi and Telugu put the verb last
- Scripts: Different scripts; no spaces in some
- Little data: Many languages have small corpora

### One noun in three languages
- English: 2 forms of book
- Hindi: kitaab, kitaabein, kitaabon
- Telugu: 4 forms, each a long word

### Learning word pieces
- Start: single letters, 6.61 per word
- Merge: join the most frequent neighbouring pair
- End: 24 merges give 2.29 pieces per word

### Words grow, pieces do not
- Orange: word types keep rising
- Blue: piece types stop at 13
- After 1200 tokens: 80 words, 13 pieces

### Comparing models across units
- Perplexity: 4.04 per word, 4.41 per character
- Bits per character: 0.45 against 2.14
- Compare models only on the same unit

### Multilingual and cross-lingual models
- Shared vocabulary: One set of word pieces for all languages
- Transfer: Learn from a rich language, help a poor one
- Language labels: Tell the model which language this is
- Code-mixing: Hindi and English in one sentence
- Separate models: Keep one model per language

### The course map: five units
- Unit I: words and documents: Tokens, morphology, sentence and topic boundaries
- Unit II: syntax: Grammars, treebanks, CKY, dependency parsing
- Unit III: syntax, semantics: Reranking, multilingual parsing, word sense
- Unit IV: semantic parsing: Semantic roles, logic, frames and AMR
- Unit V: language modeling: N-grams, perplexity, smoothing, topics

### Frequently asked exam topics
- Unit I | Inflection versus derivation; stemmer; precision, recall, F-measure
- Unit II | CKY chart; PCFG probabilities from a treebank; phrase versus dependency
- Unit III | Parse reranking; lambda semantics; Lesk word sense disambiguation
- Unit IV | PropBank and FrameNet roles; semantic role labeling; logical form
- Unit V | N-gram probability; perplexity; smoothing; adaptation; model types

### A study plan
- Map: Read the syllabus and mark every topic
- Watch: One unit at a time, with notes
- Compute: Redo each worked example by hand
- Write: Answer the exam tips questions in full
- Revise: Keep a one-page summary per unit

### Summary
- Topic models: Documents are mixtures of hidden topics; Gibbs sampling
- Topic language model: Word probability from a topic mix: $K = 2$ was best
- Multilingual: Word pieces tame rich morphology
- Comparing: Same unit, or bits per character

### References
- D. Bikel and I. Zitouni (eds.), Multilingual Natural Language Processing Applications, Pearson
- Reference book: D. Jurafsky and J. Martin, Speech and Language Processing
- Reference book: T. Siddiqui and U. Tiwary, Natural Language Processing and Information Retrieval
- Explanations, examples and numbers in this video are original
