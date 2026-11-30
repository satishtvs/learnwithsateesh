### Recap: what you need from Unit III
- Syntax tree: Words grouped into phrases
- Compositional meaning: A phrase means what its parts build
- Word senses: One word can have many senses
- Semantic parsing: Sentence in, meaning structure out

### Today in five steps
- Predicates, arguments: Who did what to whom
- Core or adjunct: Required parts and optional parts
- Thematic roles: Agent, patient, instrument
- Prop Bank, Frame Net: Two annotation schemes
- Other languages: Hindi and Telugu roles

### A predicate and its arguments
- The predicate names the event or state
- Arguments are the participants
- Each argument answers a question

### Finding the arguments, one by one
- Find the predicate first
- Mark each argument with its label
- Count core and adjunct pieces

### The five sentences in numbers
- 5: Sentences, one predicate each
- 18: Arguments marked in all
- 14: Core arguments
- 4: Adjuncts: place and time

### Core arguments versus adjuncts
- Needed by the meaning of the verb: a breaker, a thing broken | Free extra information: where, when, how
- The number and kind depend on the verb | Can be added to almost any verb
- Numbered labels: Arg zero, Arg one, and so on | Modifier labels, called ArgM
- Examples: the children, football | Examples: in the garden, every day

### Core and adjunct arguments per sentence
- Core: 14 of the 18 arguments
- Adjuncts: 4, all place or time
- Longer verbs take more core arguments

### Thematic roles
- Agent: The doer of the action: Ravi, Asha
- Patient, theme: What is affected or moved: a window
- Instrument: The tool used: with a stone
- Recipient: Who receives something: Ravi in gave

### The subject changes, the role stays
- Four shapes of one event
- The grammatical subject keeps changing
- Arg0 and Arg1 keep their meaning

### Prop Bank labels on two sentences
- Labels are added to treebank sentences
- Arg0 doer, Arg1 thing affected
- Arg2 and above depend on the verb

### The Prop Bank labels
- Arg0 | The doer, a proto-agent | The children
- Arg1 | The thing affected, a proto-patient | football
- Arg2 | Verb specific: receiver, instrument | Ravi, in gave
- Arg3 | Verb specific: for bought, the price | for fifty rupees
- ArgM-LOC | Adjunct: the place | in the garden
- ArgM-TMP | Adjunct: the time | yesterday

### Frame Net: one frame, named elements
- A frame is a small scene, such as buying
- Elements have names: Buyer, Goods
- Many words can evoke one frame

### Two annotations of one sentence
- Layer one: Prop Bank numbers
- Layer two: Frame Net elements
- The same spans, two vocabularies

### Prop Bank versus Frame Net
- Roles numbered per verb sense | Roles named per frame, shared by verbs
- Labels are coarse: Arg0, Arg1 | Labels are rich: Buyer, Goods, Seller
- Added to every verb of a treebank | Built for chosen example sentences
- Broad coverage, easy to train on | Richer meaning, smaller coverage

### The same roles in three languages
- English: order and prepositions
- Hindi: markers ne and se
- Telugu: endings, verb last

### Why roles matter
- Question answering: Who did it, to whom, when
- Information extraction: Events as rows of slots
- Machine translation: Keep who-did-what across languages
- Meaning-aware search: Find by meaning, not only words

### Exam tips and important questions
- Predicate, argument, adjunct | Define each; core versus adjunct with examples
- Thematic roles | Agent, patient, instrument, recipient with sentences
- Prop Bank versus Frame Net | Numbered per verb versus named per frame; example
- Roles in Hindi or Telugu | Markers and word order change, roles stay

### Summary
- Predicate, arguments: A verb and its participants
- Core and adjunct: 14 core and 4 adjuncts in our five
- Thematic roles: Agent, patient, instrument, recipient
- Two schemes: Prop Bank numbers, Frame Net names

### References
- D. Bikel and I. Zitouni (eds.), Multilingual Natural Language Processing Applications, Pearson
- Reference book: D. Jurafsky and J. Martin, Speech and Language Processing
- Reference book: T. Siddiqui and U. Tiwary, Natural Language Processing and Information Retrieval
- Explanations, examples and numbers in this video are original
