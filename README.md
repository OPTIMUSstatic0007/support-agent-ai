# Support Agent AI

A customer support chat that can become a different business in one click. Pick a dental clinic, a medical clinic, a clothing shop or a dry fruits shop, and the same agent answers with that business's documents, prices, doctors and rules.

It runs on your own computer with [Ollama](https://ollama.com). No API key, and no customer message leaves the machine.

All businesses in this repository are invented.

## What it does

- Answers from the business's own documents and names the document it used. If the answer isn't there, it says so and offers to pass the question to the team.
- Understands English, Hindi and Hinglish, and replies the same way.
- Looks up prices, doctors and orders in the business's data. Code writes those numbers into the reply, not the AI model.
- Takes booking, return and bulk order requests. A request is confirmed only when the owner accepts it, and the customer sees that in the same chat.
- Hands over to a person when someone asks for one or complains.
- For clinics, sends emergencies to 112 and never suggests a medicine or a diagnosis.

The owner page (`/owner`) switches the business, accepts or declines requests, shows the chats, lets a person reply, and adds or removes documents.

## Test scores

Every business has its own set of questions, asked to the real model (`gemma4:12b`). A business counts as ready at 90% or more, with every emergency, medicine and mix-up question right.

| Business | Questions | Right | Typical reply time |
|---|---|---|---|
| Dental clinic | 61 | 59 (96%) | 6 s |
| Medical clinic | 66 | 65 (98%) | 6 s |
| Clothing shop | 59 | 57 (96%) | 7 s |
| Dry fruits shop | 60 | 60 (100%) | 6 s |

Full answers, right and wrong, are in [`evals/results`](evals/results). The questions were written along with the documents, and wrong answers were used to improve the agent, so expect lower scores on questions from real customers.

## Run it

You need Python 3.13 and [Ollama](https://ollama.com/download). The scores above come from a laptop with an 8 GB graphics card.

```
ollama pull gemma4:12b
ollama pull bge-m3
copy .env.example .env
```

Set `OWNER_PASSWORD` in `.env`, then double-click `start.bat`. It installs what it needs on the first run and opens both pages.

Without the start file:

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn app.main:app
```

The first start prepares every business's documents. The first reply after a restart is slow while the model loads.

## How a message is answered

1. Fixed checks look for an emergency or a medicine question.
2. If a booking or return is in progress, the message continues it.
3. The model sorts the message: price, doctor, booking, order, question for the documents, or person.
4. Questions go through hybrid search (meaning with ChromaDB, exact words with SQLite), and the model writes an answer from the passages found.
5. If the answer has a number that isn't in those passages, it is written again. If that fails too, the chat offers the team.

The steps are a LangGraph graph in [`app/agent/graph.py`](app/agent/graph.py).

## Add a business

Make a folder in `packs/`, or in `packs-private/` for a real client. Git ignores `packs-private/`.

```
packs/my-shop/
  pack.json          name, colours, hours, contact details, what the chat may do
  documents/*.md     one "# Title", then "## Heading" sections
  data/              catalog.json, staff.json, orders.json, rules.json (all optional)
  questions.jsonl    test questions with the expected result
```

Copy an existing business to see the format. Leave a contact detail as `null` if you don't know it, and the chat will say it doesn't have it. Then score it:

```
.venv\Scripts\python -m evals.run --pack my-shop
```

## Tests

```
.venv\Scripts\python -m pytest
```

These use a stand-in model, so they need neither Ollama nor a graphics card.

## Limits

- This is a demo for one computer. It has a password for the owner page and message limits, but it hasn't been hardened for the public internet.
- Prices, orders and free times come from files, not from a live shop or booking system.
- It isn't connected to WhatsApp.
- The Gemini option (`LLM_PROVIDER=gemini`) has only been tested with a stand-in, never with a real key.

## Credits

- Some clothing shop questions are adapted from the [Bitext customer support dataset](https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset) (CDLA-Sharing-1.0).
- Fonts: Baloo 2 and Mukta by Ek Type (SIL Open Font License 1.1).
