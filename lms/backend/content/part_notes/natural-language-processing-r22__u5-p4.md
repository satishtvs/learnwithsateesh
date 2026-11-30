### Recap: from Parts Two and Three
- Smoothing: Add-k gives unseen pairs a small probability
- Interpolation: A weighted sum of models; weights add to one
- Development set: Choose weights here, not on the test set
- Perplexity: Lower means less surprised by the text

### A model must match its text
- Data: background 37 everyday sentences, domain 6 cricket
- Table: each model is good only on its own text
- Last row: the mixture is decent on both

### Why text differs
- Topic: Cricket, medicine and law use different words
- Style: Speech, news and chat use different sentences
- Speaker: Each person has favourite words and names
- Time: New words and names appear every year

### The adaptation set-up
- Two sources: large background text, small domain sample
- Combination: merge the two models into one
- Settings: development text picks them

### Ways to adapt
- Interpolation: Mix the models with weights
- Prior: Domain counts plus pseudo-counts
- Cache model: Boost words used recently
- Topic mixture: Weights learned for each document
- Speaker data: Add a user's own text

### Interpolating the two models
- Left end: weight 0 is background only, dev 34.95
- Middle: best weight 0.6, dev 18.63
- Red curve: the school text gets worse, 5.0 to 9.0

### Interpolation results
- Background only | 34.95 | 24.25 | 4.97
- Domain sample only | 23.58 | 9.87 | 50.31
- Mixture, weight 0.6 | 18.63 | 9.08 | 8.96

### Where the bits are saved
- Chart: grey is the background model, green the mixture
- Savings: batsman, bowler and fielder gain most
- Common words: the stays almost unchanged

### The background as a prior
- Tau 1 | 24.22 | 7.04 | Trust the domain counts
- Tau 2 | 21.73 | 7.07 | A little background
- Tau 5 | 20.17 | 7.70 | More background
- Tau 10 | 20.07 | 8.62 | Best on dev: chosen
- Tau 50 | 22.27 | 12.15 | Background dominates

### Static model versus cache model
- Same probabilities for every document | Remembers the recent words
- Needs training text in advance | Learns while the text is read
- Blind to the topic of this page | A repeated word becomes likelier
- Fixed after training | Mixed with the static model by a weight

### Reading a match report with a cache
- Bars: the words in the cache so far
- Two curves: grey background only, green with cache
- End: 31.11 falls to 24.41

### When does a cache help?
- Orange curve: static background model
- Green curve: static model already adapted
- Lesson: small weights help the first, hurt the second

### Topic adaptation by E M
- Start: Give the topic models equal weights
- Score: Find each word's probability under each topic
- Share credit: Split each word between topics by probability
- Update: New weight = the average credit of a topic
- Repeat: Stop when the weights stop changing

### E M finds the topic of each document
- Cricket document: cricket weight rises to 0.74
- School document: cricket weight falls to 0.00
- Perplexity improves: 9.35 to 8.93, 7.75 to 4.97

### Speaker adaptation and choosing a method
- Small labelled domain sample | Interpolation or prior from background | Development text
- One document, no domain text | Cache or topic weights by E M | The document only
- One person's writing or speech | Speaker adaptation: add personal text | Some text of that person
- Two domains to serve | Keep both models; mix by topic | A topic signal

### Five ways, one domain sample
- Baselines: background only 24.25, domain only 9.87
- Two methods: mixture 9.08, prior from background 8.62
- Last bar: topic E M 8.93, no dev text needed

### Exam tips and important questions
- What is language model adaptation? | Mismatch of domain, topic, style, speaker; why
- Interpolation and prior methods | Weighted sum; weights on development set; pseudo-counts
- Cache model | Recent words boosted; mixed with static; limits
- Topic and speaker adaptation | Topic weights by E M; personal text mixed in

### Summary
- Mismatch: A model is good on its own kind of text only
- Combine models: Interpolate, or use the background as a prior
- Recent words: A cache helps a model that knows little
- Topic and speaker: Weights learned per document or person

### References
- D. Bikel and I. Zitouni (eds.), Multilingual Natural Language Processing Applications, Pearson
- Reference book: D. Jurafsky and J. Martin, Speech and Language Processing
- Reference book: T. Siddiqui and U. Tiwary, Natural Language Processing and Information Retrieval
- Explanations, examples and numbers in this video are original
