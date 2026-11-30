### Recap: from Part One
- N-gram model: Next-word probability from counts of short groups
- Sentence probability: Product of the step probabilities
- Log probability: A sum of logs instead of a product
- Zero problem: An unseen group gets probability zero

### Two ways to evaluate
- Judges the final task: speech, translation | Judges the model on held-out text
- Needs a full system to run | Needs only the model and test text
- Slow and expensive to repeat | Fast and cheap to repeat
- Shows what the user gets | A good guide, not the final truth

### Training, development and test data
- Training set: Count the n-grams here: the model learns
- Development set: Tune settings: smoothing, order, vocabulary
- Test set: Used once, at the end, for the final score
- Golden rule: The model must never see the test text

### Our three data sets
- Training: 24 sentences, 173 tokens
- Other parts: development 4 sentences, test 4 sentences
- Flow: counts come from the training part only

### From probability to perplexity
- Probability: Probability of the test text, word by word
- Take logs: Log base two of each step probability
- Cross-entropy: Average bits per word: minus the mean log
- Perplexity: Two to the power of the cross-entropy
- Read the number: Lower is better: fewer choices per word

### Worked example: one sentence in bits
- start, the | 24 / 46 | 0.522 | 0.94
- the, child | 8 / 64 | 0.125 | 3.00
- child, likes | 3 / 30 | 0.100 | 3.32
- likes, the | 3 / 25 | 0.120 | 3.06
- the, garden | 9 / 64 | 0.141 | 2.83
- garden, end | 8 / 30 | 0.267 | 1.91
- Sum of six steps |  |  | 15.06

### Scoring a sentence, word by word
- Bars: bits the model needs for one word
- Running average: the cross-entropy so far
- Perplexity: two to that power

### Perplexity as a branching factor
- Thought experiment: a fair choice among k words gives k
- Meaning: as confused as k equal options
- Result: unigram 15.6, bigram 7.0 on our test set

### Where the bits go
- Picture: bars are bigram bits, dots are unigram bits
- Cheap words: the after a start marker
- Tallest bar: one unknown word costs the most

### Running perplexity of two models
- Set up: same test tokens, two models
- Early swing: values move a lot
- End: unigram 15.59, bigram 6.99

### Training score versus test score
- Gap: test is a little worse than training
- Comparison: bigram beats unigram on every set
- Surprise: trigram with add-one is worse than bigram

### Unknown words
- Problem: a test word not in the vocabulary
- Fix: map it to one unknown symbol
- Learning: also map rare training words to it

### A trap: shrinking the vocabulary
- Experiment: raise the minimum count, keep fewer words
- Result: perplexity falls from 7.17 to 5.16
- Trap: the model is not better, the task got easier

### Evaluating carefully
- No peeking: Never tune on the test set
- Same vocabulary: Compare models on one vocabulary
- Enough text: A short test set gives an unstable number
- Task matters: Check the final task when you can

### Exam tips and important questions
- Extrinsic versus intrinsic | Task score versus model score; cost; example
- Data sets for evaluation | Training, development, test; never tune on test
- Cross-entropy and perplexity | Formula in words; two to the power; lower is better
- Unknown words | OOV, the unknown symbol, rare words mapped to it

### Summary
- Evaluation: Extrinsic judges the task; intrinsic judges the model
- Data: Train to count, develop to tune, test once
- Perplexity: Two to the power of the cross-entropy: lower is better
- Traps: Unknown words, vocabulary size, tiny test sets

### References
- D. Bikel and I. Zitouni (eds.), Multilingual Natural Language Processing Applications, Pearson
- Reference book: D. Jurafsky and J. Martin, Speech and Language Processing
- Reference book: T. Siddiqui and U. Tiwary, Natural Language Processing and Information Retrieval
- Explanations, examples and numbers in this video are original
