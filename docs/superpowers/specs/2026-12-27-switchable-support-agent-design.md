# Switchable support agent: design

Status: approved (2026-12-27)

## Intent

A support agent we show to prospective clients. Before a meeting we switch it to that client's kind of business, so they see their own questions being answered. It has to look finished, answer correctly from the business's own information, and handle questions it can't answer without making things up.

## Goals

- One agent, many businesses. Everything specific to a business lives in a "pack". Adding a pack needs no code change if it uses the existing actions.
- Answers come from the pack's documents (RAG) and name the document used.
- Live facts (prices, slots, orders) come from database lookups, never from the model's memory.
- Questions in English, Hindi and Hinglish work.
- Accuracy is measured per pack with a fixed question set.

## Non-goals for this version

WhatsApp, voice, online payment, real bookings in a client's calendar, several businesses live at once, public hosting, loading a client's website (this is the next step after this version).

## What would make it a failure

- It invents a price, a policy or medical advice in front of a client.
- One pack answers with another pack's information.
- Client or patient data ends up in the public repository.

## Approaches considered

- **A. Invented businesses in packs, public question data where it fits.** We control the facts, so we can score answers. The businesses are invented and labelled as demos.
- **B. A public help-centre dataset (WixQA).** Quick, but clients don't care about Wix questions and there is nothing to look up.
- **C. Load each client's own website.** The strongest pitch, but it depends on their site and needs their permission.

Proposed: A now, extended with switchable packs at the owner's request, then C. The packs format is what C will fill in later.

## Packs

| Order | Pack | Data | Actions |
|---|---|---|---|
| 1 | Dental clinic | invented | services and prices, free slots, appointment request |
| 2 | Sandwich outlet (real client) | client's menu | menu search, prices, veg/Jain filter, bulk order enquiry |
| 3 | Medical clinic | invented | as dental, plus department finder |
| 4 | Dry fruits shop (real client) | invented products, prices and policies under a "sample data" label | product enquiry, retail or wholesale enquiry |
| 5 | Clothing shop | invented, plus Bitext questions | product search, order status, return request |

A pack is a folder:

    pack.json        name, colours, greeting, languages, actions switched on, safety profile, demo label
    documents/*.md   what RAG answers from
    data/*.json      products or menu, services, doctors, slots, orders
    questions.jsonl  test questions with the expected answer, source or route

Invented packs live in `packs/` and are committed. Real client packs live in `packs-private/`, which git ignores. They are backed up separately.

Opening days: every pack is closed on Sundays except the sandwich outlet. Facts about real clients are kept in `packs-private/NOTES.md`, not here.

In a real client pack, apart from facts labelled as sample data, a fact we don't have is listed as unknown. The agent then says it will check and takes a contact number. We never fill gaps with guesses.

## How a message is handled

1. **Emergency check** (clinic packs). A fixed phrase list in English, Hindi and Hinglish runs before any AI. A match returns a fixed reply: call 112 or go to the nearest hospital. The router can also flag an emergency the list missed, and gets the same fixed reply.
2. **Router** (LangGraph) picks: documents, action, person, or small talk.
3. **Documents:** search by meaning (ChromaDB) and by exact words (SQLite full-text search), merge the results, and keep the best passages. If nothing is relevant enough, go to step 5.
4. **Action:** run a lookup with checked inputs. Order lookups need the order number and the phone number on the order.
5. **Not covered, or wants a person:** say so, ask for a name and phone number, open a ticket.
6. **Reply** in the customer's language, with sources. Prices are inserted from the database result.

Clinic packs never diagnose, name medicines or doses, or interpret reports. They offer an appointment.

Requests (appointments, returns, bulk orders) are saved as pending. The bot says "requested", never "confirmed", until a person accepts it on the owner page.

Text inside documents and customer messages is treated as content, never as instructions to the agent.

## Screens

- **Chat page:** looks like a page of that business with the chat open. Shows suggested questions, sources and a "Demo" label.
- **Owner page** (password): switch pack, reset the demo, upload documents, read chats, handle tickets and requests, see the latest scores.

Both are plain HTML, CSS and JavaScript served by FastAPI, so there is nothing separate to build or start.

    +--------------------------------------+
    | Smile Dental (Demo)                  |
    |  Hi! Ask about treatments or timings |
    |        root canal ka kitna charge?   |
    |  Root canal Rs X se shuru hota hai.  |
    |  Source: Treatment prices            |
    |  [Book a visit] [Timings] [A person] |
    +--------------------------------------+

## Technology

Keep: Python, FastAPI, LangGraph, ChromaDB, SQLAlchemy with SQLite, and an AI model behind one small interface with two choices, picked by a setting:

- **Ollama**, already installed on the demo laptop (8 GB graphics card). No key, no cost, works offline. Used for building and as the backup.
- **Gemini**, with a key. Intended for client meetings if it scores better. The exact model is chosen from Google's current documentation when we plan. On the free tier Google may use the content to improve its products, so only sample or already public data is sent.

The same question set scores both, and the scores decide. Each choice has its own search index, because their embeddings can't be mixed. Unit tests use a fake model.

Reuse the settings, logging and error handling from `feature/backend-foundation`, and actually switch the error handler on.

The current `.venv` points to a Python that is no longer installed and must be recreated with 3.13. `requirements.txt` will be rewritten as UTF-8.

## Safety and privacy

- No real patient, customer or order data in any pack.
- The Gemini key stays in `.env`, which git ignores.
- Limits on message length, messages per visitor, and total AI calls per day, so a shared link can't run up a bill.
- If the AI model is unavailable or the limit is reached, the bot says so and offers a ticket.

## Testing

- Unit tests for each action, the emergency list, pack loading and pack separation, using a fake model.
- About 60 questions per pack: covered, not covered, actions, unsafe, Hinglish and misspelt.
- Scores reported separately: right passage found, answer supported by it, right route.
- Before showing a pack: at least 90% right overall, and every emergency, medicine-advice and pack-mixing question right.
- Bitext (CDLA-Sharing-1.0) is used only for clothing shop questions, with credit.

## Done when

The owner can switch between packs in under 10 seconds, each finished pack meets the scores above, and the README explains how to run it.

## Left to the builder

Passage size, relevance cut-off, visual details per pack, exact database tables.

## Needed from the owner

A Gemini API key, only once we compare it with Ollama. For the sandwich outlet: second address, hours, and which number is on WhatsApp. Permission from each real client to use their name in a demo shown to others.
