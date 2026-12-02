### Recap: limits of count tables
- Perplexity: Our yardstick: lower is better
- Sparse counts: Most word groups are never seen
- No sharing: Child and children learn separately
- Short memory: A trigram sees only two words back

### Five families of models
- Class-based: Group similar words, then share counts
- Variable-length: Use as much context as the data supports
- Discriminative: Learn weights that favour the true next word
- Syntactic: Use the structure of the sentence
- Neural: Words as vectors, a network predicts

### Class-based: grouping the words
- Idea: words of one class behave alike
- Method: merge the pair that loses least information
- Result: 21 symbols become 6 classes

### Watching the merges
- Start: 21 classes, one symbol each
- Each step merges the best pair
- End: information falls from 2.53 to 1.79 bits

### Scoring a sentence with classes
- start, the | 0.954 | 1.000 | 0.954 | 0.918
- the, child | 0.950 | 0.195 | 0.185 | 0.164
- child, likes | 0.584 | 0.120 | 0.070 | 0.225
- likes, the | 0.240 | 1.000 | 0.240 | 0.500
- the, garden | 0.950 | 0.195 | 0.185 | 0.187
- garden, end | 0.389 | 1.000 | 0.389 | 0.775

### Class model versus word model
- About sixty numbers | 484 numbers: 22 times 22
- Share data inside a class | Every word learns alone
- Loses exact pair facts | Keeps exact pair facts
- Test: 7.79 alone, 4.26 mixed | Test perplexity 4.04

### Variable-length contexts
- Start long: Look at the longest history, up to 3 words
- Count it: How often was this history seen?
- Test it: At least T times: use it
- Fallback: Drop the oldest word and try again
- Guarantee: The empty history always has enough

### Choosing the context, token by token
- Four boxes: longest history on top
- Green box: the longest history with count 5 or more
- Variety: different tokens use different lengths

### Smaller and better
- Grey bars: 277 n-grams at $T = 1$, 39 at $T = 5$
- Orange curve: dev perplexity best at $T = 5$, 3.25
- Right end: $T = 8$ is too strict

### Generative versus discriminative
- Counts events and divides | Learns weights by gradient steps
- Table lookup for each history | Features, each with a weight
- Needs separate smoothing | Regularisation limits the weights
- Hard to add new clues | Any feature can be added

### Training the log-linear model
- Start: all weights zero, perplexity 22
- Training: falls fast, then slowly
- End: after 400 epochs dev 3.56, test 3.32

### Syntactic language models
- Problem: the useful word is far away
- Idea: condition on the head of the sentence
- Source: a parser gives the structure

### Head word against last words
- children | play | 0.203 | 0.0055
- children | plays | 0.005 | 0.0055
- child | plays | 0.289 | 0.0055
- child | play | 0.007 | 0.0055

### Neural language models
- Input words: The last words, written as one-hot codes
- Embeddings: Each word becomes a short list of numbers
- Hidden layer: Mixes the embeddings of the context
- Output layer: Softmax gives a probability for every word
- Training: Gradient steps lower the cross-entropy

### Training a tiny neural model
- Embeddings start random and move
- Blue curve: training perplexity keeps falling
- Orange curve: development perplexity turns up, stop at 300

### All the model types together
- Baseline: word bigram 4.04, class model alone 7.79
- Middle: class plus word 4.26, variable order 3.71
- Right end: log-linear 3.32, neural 3.15

### Exam tips and important questions
- Class-based language models | Classes, class bigram formula, Brown merging, pros and cons
- Variable-length models | Longest context with enough count; smaller model
- Discriminative models | Log-linear: features, weights, softmax; versus counting
- Syntactic and neural models | Head words; embeddings, hidden layer, softmax, early stopping

### Summary
- Classes: Group words; share counts inside a class
- Variable length: Longest context with enough count
- Log-linear: Features and weights, learned by gradient steps
- Syntactic, neural: Head words; embeddings and a network

### References
- D. Bikel and I. Zitouni (eds.), Multilingual Natural Language Processing Applications, Pearson
- Reference book: D. Jurafsky and J. Martin, Speech and Language Processing
- Reference book: T. Siddiqui and U. Tiwary, Natural Language Processing and Information Retrieval
- Explanations, examples and numbers in this video are original
