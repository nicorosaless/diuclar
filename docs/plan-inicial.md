# Gencat a un clic

> Initial plan from 25/11/2026, kept for history. It was superseded by [plan.md](plan.md) (the phone agent) and [plan-trabajo.md](plan-trabajo.md). The early prototype from those days, `assistant.py`, was removed from the repository and remains in the git history.

Build an America.gov-style assistant for Generalitat procedures. People describe what they need in everyday Catalan and get a short answer, the correct next step, and a link to the official service. Cover the whole Generalitat catalogue across departments. Renda Garantida is one demonstration of a multi-step journey.

The first milestone is a text assistant that works end to end on real questions. Aranese is a second-stage priority. Voice input and output come later.

## 1. Architecture

1. **Understand the question.** Salamandra turns the current question and relevant history into a standalone query and identifies language and intent.
2. **Retrieve candidate procedures.** Combine SQLite FTS5 and AINA embeddings with reciprocal rank fusion. Search official text and variant titles, then test adding synthetic colloquial queries. Keep the best candidates and preserve their variants and steps.
3. **Decide the next action.** Salamandra returns structured output choosing a procedure and variant from the retrieved IDs, asking one clarification, directing the user to another administration, or indicating that the request is outside the supported scope.
4. **Show the official route.** Render the link, fees, dates, requirements, documents and channels from the selected record. Salamandra can write a short summary based on that record. Derive any suggested follow-ups from the actions the catalogue actually offers.

## 2. Data and updates

| Source | Use |
| --- | --- |
| [Tràmits de la Generalitat de Catalunya](https://analisi.transparenciacatalunya.cat/api/views/mpt8-vn6c) | Sync nightly. Rebuild the procedure → variant → step → channel hierarchy from flat rows. Preserve language, responsible authority, source URL, and last refresh date. |
| Official horizontal services | Add a small set of sourced cards for services such as idCAT Mòbil, Àrea privada, status, appointments, 012 and videoatenció. |
| Official pages for other administrations | Add common handoffs for cases such as DNI, padró and SEPE. Attribute the responsible administration explicitly. |
| Synthetic colloquial queries | Generate offline paraphrases and action-specific examples. Try indexing them and using them as retrieval training pairs. Measure their effect against human-written questions. |

The catalogue snapshot used for planning had 15,400 Catalan rows for 2,413 procedure IDs. Its scope field classified 2,385 IDs as Generalitat, 22 as local and six as state. Retain the scope for routing. The same snapshot contained official Aranese rows for 94 IDs. Treat all counts as snapshot figures.

Use the plain-language variant fields when available. Interpret structured step dates in context and confirm what each window represents before displaying an open or closed badge.

## 3. Hybrid retrieval

- **Lexical search.** Use SQLite FTS5 with accent folding to match exact procedure names, acronyms and official terminology.
- **Semantic search.** Evaluate the AINA Catalan sentence-similarity model `projecte-aina/ST-NLI-ca_paraphrase-multilingual-mpnet-base` as the starting candidate and BGE-M3 as a comparison. Confirm the model ID and benchmark both on catalogue queries.
- **Fusion.** Use reciprocal rank fusion to combine keyword and embedding rankings. Group duplicate hits by procedure while preserving the strongest matching variants and steps.
- **Storage.** Start with SQLite and a local vector matrix or SQLite vector extension. Precompute document embeddings during catalogue refresh.
- **Ranking experiments.** Test whether scope and application windows improve matching. Preserve the right route for questions about a closed call, a pending case, or an appeal.

## 4. Salamandra and follow-ups

Start with [Salamandra 7B Instruct](https://huggingface.co/BSC-LT/salamandra-7b-instruct-2606) in Ollama using a Q5 build and keep the model warm. The initial design uses short structured calls for query rewriting and route selection, followed by a streamed summary. Measure the cost of each call and test whether routine requests can use one call after retrieval.

Keep the active procedure and variant in conversation state. A follow-up such as *«I quins papers em calen?»* should go straight to documentation for that procedure. Ask a clarification when the missing information changes the official route. Supply real application, appointment and case-status links from the official service. Keep any simulated transactions clearly identified as demonstrations.

Expose search and lookup through MCP using the same functions as the chat backend. Source attribution and applicable reuse terms should travel with the results.

## 5. Evaluation

Start with 30 hand-written questions for retrieval development. Build toward 150 human-written cases spanning different departments, including 100 single-turn cases, 30 multi-turn cases and 20 out-of-scope or other-administration cases. Label the correct procedure, variant, step, acceptable link and required clarification. Include colloquial wording, typos and pairs where a small wording change changes the route.

- Measure procedure and step Recall@1 and Recall@5, decision accuracy, correct next action and source support.
- Check both link reachability and whether the link opens the intended official action.
- Record median and slow-case latency, including time to first useful result and time to the complete answer. Measure cold starts separately.
- Compare against Gencat search, BM25 alone and dense search without synthetic queries.
- Run failed cases again with the correct evidence supplied to diagnose search and model failures.

## 6. Specialization

If retrieval misses the correct section, train the embedding model on citizen queries paired with the right section and plausible alternatives from the same procedure. Try adding synthetic colloquial queries to the index as a separate experiment. Measure both changes on held-out, human-written cases.

If Salamandra repeatedly chooses the wrong action with good evidence in front of it, train a LoRA adapter on route selection and clarification. Keep procedure families out of training for the final test. Keep changing facts in the refreshed catalogue.

## 7. Aranese and voice

After the Catalan system works, evaluate an AINA translator for Aranese queries and answers. Use official Aranese records where available. Label machine-translated content and retain the official destination. Validate the translator and coverage on native-written queries. The catalogue also has Spanish records for a later language option. ASR and TTS follow the text system.

## 8. Interface and build order

Use FastAPI and a small web interface with one input and an action card. Show only the sections relevant to the question, with an official action button and access to the underlying source. Keep the prototype local and leave conversation logging off by default. Evaluate optional anonymous feedback with the product.

1. Ingest and normalize the catalogue. Build the hybrid index and retrieval CLI.
2. Run Salamandra against real retrieved records. Verify direct answers, clarifications, follow-ups and official handoffs in the terminal.
3. Build the small web interface and complete the human-written evaluation. Test offline synthetic queries as a retrieval improvement.
4. Tune the weak part of the system using evaluation data. Compare quality and end-to-end latency on the actual demo hardware.
5. Expand Aranese support, then add voice.

The first end-to-end review should use unseen questions across unrelated procedure families and include one complete Renda Garantida journey. Use those results to choose the next improvement.
