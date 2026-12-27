# Switchable Support Agent Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One support agent that switches between five business packs, answers from their documents, looks up live facts, and hands over to a person when it can't answer.

**Architecture:** FastAPI serves two plain web pages and a JSON API. A LangGraph graph routes each message: safety, router, then documents (hybrid RAG), an action, or a handover. Everything business-specific is data in a pack folder.

**Tech Stack:** Python 3.13, FastAPI, LangGraph, ChromaDB, SQLite (SQLAlchemy and FTS5), Ollama (`gemma4:12b`, `bge-m3`), optional Gemini, pytest.

**Spec:** `docs/superpowers/specs/2026-12-27-switchable-support-agent-design.md`

## Global Constraints

- Real client data only in `packs-private/` (ignored by git). Check before every push.
- Prices, slots and orders are written into replies by code from pack data, never by the model.
- Requests are "requested", never "confirmed", until accepted on the owner page.
- Clinic packs: emergency check runs before any model call; no diagnosis, medicine, dose or report reading.
- Unit tests never call a real model.
- Languages: English, Hindi, Hinglish.
- Ollama calls use `num_ctx` 8192 and `think: false`.
- Pass mark per pack: at least 90% overall; 100% on emergency, medicine and pack-mixing questions.

## Review Focus

- The customer changes the subject or says "cancel" halfway through a booking: answer or stop, don't store the message as their name.
- A phone number typed with spaces, +91 or a leading 0: accept it. A wrong length: ask again.
- Order number right but phone wrong: reveal nothing, not even that the order exists.
- The model returns broken JSON, times out or is not running: a polite reply and a ticket offer, never a 500.
- The owner switches pack while a chat is open: the old chat ends and never continues in the new business.

## File map

| File | Responsibility |
|---|---|
| `app/core/{config,logging,exceptions}.py` | settings, logs, error handler (from `feature/backend-foundation`) |
| `app/packs.py` | read and validate packs |
| `app/llm/{base,ollama,gemini,fake}.py` | one interface to the models |
| `app/rag/{chunk,index}.py` | split documents, hybrid search |
| `app/safety.py` | emergency phrases, medicine and number checks |
| `app/language.py`, `app/replies.py` | detect language, fixed reply texts |
| `app/actions/{catalog,appointments,orders,enquiries}.py` | lookups and requests |
| `app/agent/{state,router,graph}.py` | the LangGraph flow |
| `app/db/{models,session,store}.py` | chats, tickets, requests, active pack |
| `app/api/routes/{health,chat,owner}.py` | JSON API |
| `app/web/` | chat page and owner page |
| `evals/{run,score}.py` | question sets and scores |
| `packs/`, `packs-private/` | the businesses |

### Task 1: Environment and foundation

**Interfaces:** Produces `settings`, `logger`, `create_app() -> FastAPI`, `app`.

- [ ] Merge `origin/feature/backend-foundation`; keep `tests/test_health.py` passing
- [ ] Recreate `.venv` with 3.13; rewrite `requirements.txt` as UTF-8 with direct dependencies only
- [ ] Test: `GET /health` is 200; a route that raises returns 500 with `error.message == "Internal server error"` (the handler is currently never registered)
- [ ] Register the handler, run tests, commit

### Task 2: Packs

**Interfaces:** Produces `Pack` (`id, name, tagline, kind, colours, greeting, languages, actions, safety, demo_label, contact, hours, suggestions, documents: list[Document], data: dict[str, list[dict]], questions_path, private`), `load_packs(*dirs) -> dict[str, Pack]`.

- [ ] Tests: a valid pack loads; an unknown action name is rejected with the pack and field named; a broken pack is skipped and logged while others load; `packs-private` missing is fine
- [ ] Implement, run, commit

### Task 3: Models

**Interfaces:** Produces `LLM.chat_json(system: str, messages: list[dict], schema: dict) -> dict`, `LLM.embed(texts: list[str]) -> list[list[float]]`, `LLM.name`, `ModelUnavailable`, `get_llm(settings) -> LLM`, `FakeLLM(answers, ...)`.

- [ ] Tests with a mocked HTTP transport: request carries `num_ctx` 8192, `think` false and the schema; invalid JSON is retried once then raises `ModelUnavailable`; connection error raises `ModelUnavailable`
- [ ] Implement Ollama and Gemini, run, commit

### Task 4: Hybrid search

**Interfaces:** Produces `split_document(doc) -> list[Chunk]`, `PackIndex(pack, llm, data_dir)`, `.build()`, `.search(query, k=5) -> list[Hit]` where `Hit` has `chunk, score, similarity`.

- [ ] Tests: headings stay with their text; an exact code is found by keyword; two packs with the same heading never return each other's text; unchanged documents are not embedded again; each model has its own index; a query of only punctuation returns an empty list
- [ ] Implement with Chroma (cosine) and FTS5, merged by reciprocal rank; commit

### Task 5: Safety and language

**Interfaces:** Produces `is_emergency(text) -> bool`, `asks_for_medicine(text) -> bool`, `unsupported_numbers(answer, sources) -> set[str]`, `detect_language(text) -> "en"|"hi"|"hinglish"`.

- [ ] Tests: "chest pain", "seene mein dard", "सांस नहीं आ रही" are emergencies; "chest X-ray price" and "bleeding gums cleaning cost" are not; "kaunsi painkiller lu" asks for medicine; an answer saying Rs 500 when sources say Rs 400 is caught
- [ ] Implement, commit

### Task 6: Database

**Interfaces:** Produces `Store` with `active_pack()/set_active_pack(id)`, `add_message`, `history`, `get_flow/set_flow`, `create_ticket`, `create_request`, `set_status`, `list_*`, `reset(pack_id)`.

- [ ] Tests: data is separated by pack; reset clears only that pack; requests start as `requested`
- [ ] Implement, commit

### Task 7: Actions

**Interfaces:** Produces `ACTIONS: dict[str, Action]`; `Action.run(ctx, args) -> ActionResult(text, cards, flow)`. Actions: `search_catalog`, `find_department`, `show_slots`, `book_appointment`, `order_status`, `return_request`, `enquiry`.

- [ ] Tests: price text equals pack data; no slots on closed days or in the past; a taken slot is not offered; order lookup needs both number and matching phone and gives the same reply for wrong phone and unknown order; the return window is respected; Jain and veg filters
- [ ] Implement, commit

### Task 8: Agent graph

**Interfaces:** Produces `Agent(pack, llm, index, store).reply(conversation_id, text) -> Reply(text, route, sources, cards, buttons, language)`.

- [ ] Tests with `FakeLLM`: each route; emergency makes zero model calls; low relevance leads to a ticket offer; an unsupported number is never shown; every Review Focus line except the last
- [ ] Implement, commit

### Task 9: API and limits

- [ ] Tests: chat works; owner routes need the password; switching pack ends old chats; message over 1000 characters is refused; per-visitor and daily limits; upload accepts .md, .txt and .pdf up to 5 MB, and search finds the new text
- [ ] Implement, commit

### Task 10: Chat page and owner page

- [ ] Build, check in a real browser on laptop and phone sizes, fix, commit

### Task 11: Scoring

**Interfaces:** Produces `python -m evals.run --pack <id>`; writes `evals/results/<pack>.json` (private packs: `data/evals/`).

- [ ] Tests for the scorer; commit

### Task 12-16: Packs, in order

Dental clinic, sandwich outlet (private), medical clinic, dry fruits (private, plus a public version under an invented name), clothing shop.

- [ ] For each: documents, data, about 60 questions, real-model run, fix until it meets the pass mark, commit public packs

### Task 17: Finish

- [ ] README with scores, `.env.example`, start script, Jenkins runs the tests, full test run, check for private data, push, open PR
