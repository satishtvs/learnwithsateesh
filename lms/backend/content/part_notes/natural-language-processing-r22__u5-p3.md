### Recap: where we stopped
- Bigram estimate: Count of the pair divided by the count of the first word
- Our vocabulary: 22 symbols: 20 words, end marker, unknown
- Perplexity: Two to the power of the cross-entropy
- Zero problem: An unseen pair makes perplexity infinite

### How big is the zero problem?
- 484: Possible bigrams: 22 histories times 22 next symbols
- 58: Seen bigrams: different ones in training
- 3 of 28: Test pairs never seen: perplexity is infinite

### Add-one and add-k smoothing
- Rule: add k to every count, and k times V to the total
- Add-one: $k = 1$, and 16 unseen words get 25 percent
- Add 0.05: only 1.9 percent goes to unseen words

### Worked example: the word the
- children | 12 | 0.286 | 0.203 | 0.280
- garden | 8 | 0.190 | 0.141 | 0.187
- child | 7 | 0.167 | 0.125 | 0.164
- book | 2 | 0.048 | 0.047 | 0.048
- football | 0 | 0.000 | 0.016 | 0.001
- All 16 unseen words | 0 | 0.000 | 0.250 | 0.019

### Choosing k on the development set
- Small k: seen words keep their share
- Large k: everything flattens out
- Best value: $k = 0.05$, dev perplexity 3.83

### Good-Turing: counts of counts
- Zero times | 426 | 0.06 | Unseen pairs share 24 counts
- Once | 24 | 1.42 | Not reliable, so raised
- Twice | 17 | 0.88 | Discount, as N3 is small
- Three times | 5 | 0.80 | Too noisy to trust
- Four times | 1 | 15.00 | Breaks: N5 is large

### Good-Turing in a picture
- Left of the picture: count 0 rises to 0.06
- Seen pairs: counts 2 and 3 are lowered a lot
- Practice: on big corpora the discounts are gentle

### Interpolation: mix the orders
- Trigram estimate: Sharp, but often zero in a small corpus
- Bigram estimate: Less sharp, but seen more often
- Unigram estimate: Dull, but never zero for a known word
- Weights: Positive numbers that add up to one, tuned on the development set

### Choosing the interpolation weight
- Bar: weight of bigram and unigram
- Left end: weight 0 is the unigram model, 14.15
- Right end: best weight 0.90, dev perplexity 4.19

### Backoff: use the longest context you trust
- Try the trigram: Is the trigram seen in training?
- Seen: Use its estimate, slightly discounted
- Back off: Use the bigram estimate instead
- Unigram: If the bigram is unseen too, use the unigram
- Weight: A back-off weight keeps the total at one

### How often does each order win?
- Green bar: 22 of 28 tokens have a seen trigram
- Blue bar: 3 fall back to the bigram
- Orange bar: 3 fall back to the unigram

### Kneser-Ney: frequent is not flexible
- Question: in how many different contexts?
- Day: frequent, but follows only every
- Football: follows four different words

### Kneser-Ney worked on teacher
- football | 7 | 4 | 0.0296
- book | 6 | 2 | 0.0148
- garden | 8 | 1 | 0.0074
- day | 5 | 1 | 0.0074

### The Bayesian view of estimation
- Picks the one best distribution | Keeps a belief over distributions
- Uses the counts and nothing else | Combines counts with a prior
- Unseen word: probability zero | Unseen word: a small probability
- Add-one is not derived | Add-k is the posterior mean

### Learning with a prior
- Start: the prior says all words are alike
- Learning: each observation moves the estimate
- End: after 42 observations the data dominates

### Comparing the estimators
- Add-one: 6.99; add 0.05: 4.04
- Middle: interpolation 4.27, Kneser-Ney 4.09
- Last bar: interpolated trigram 3.75, the best here

### Exam tips and important questions
- Why is smoothing needed? | Zero counts, infinite perplexity; take from seen, give to unseen
- Add-one and add-k | Formula; worked example; small k is better
- Interpolation versus backoff | Always mix versus use lower order only if unseen
- Good-Turing, Kneser-Ney, Bayesian view | Adjusted count; continuation count; prior and posterior mean

### Summary
- Add-k: Add k to every count; tune k on the development set
- Good-Turing: Once-seen pairs estimate the unseen mass
- Interpolation, backoff: Mix orders with weights, or fall back when unseen
- Kneser-Ney, Bayes: Continuation counts; add-k as a posterior mean

### References
- D. Bikel and I. Zitouni (eds.), Multilingual Natural Language Processing Applications, Pearson
- Reference book: D. Jurafsky and J. Martin, Speech and Language Processing
- Reference book: T. Siddiqui and U. Tiwary, Natural Language Processing and Information Retrieval
- Explanations, examples and numbers in this video are original
