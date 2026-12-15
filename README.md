# Pike Textiles – Sample Book Quote Builder

A simple web tool. A Pike designer chooses fabrics, colours, number of sample books and a date.
The tool works out what it costs to make, adds a margin and shipping, and shows a quote.

## Live demo

**https://pike-quote-builder.onrender.com** (API documentation at `/docs`)

This runs on Render's free plan. If nobody has used it for 15 minutes it goes to sleep,
so the first visit can take about 1 minute to load. After that it is fast.

## Folders

| Folder | What is in it |
|--------|---------------|
| `01-requirements` | What the app must do: `Requirements-Specification-v1.3.pdf` (FR- and NFR- numbers) |
| `02-architecture` | How the app is built: `Technical-Architecture.png` (FastAPI, including the Docker container), `Workflow-Diagram.png` (plain English) and `Target-Production-Architecture.png` (git, CI/CD, containers, admin screen, sign-in, database; design only, not built). Editable draw.io files are in `drawio-source/`. Also **Task 5**: `Task5-Separating-Rules-and-Data-at-Scale.pdf`, keeping rules and prices apart from the screen, and doing it at scale |
| `03-ui-design` | The screen sketch (`UI-Sketch.pdf`), the Figma design of the designer screen (`Frame1-Designer-Workspace.png`), the customer quote (`Frame2-Customer-Quote.pdf`), the cover and edge icons (`Cover-and-Edge-Icons.png`) and a screenshot of the working app (`App-Screenshot.png`). Figma files: [Sample book quote UI](https://www.figma.com/design/nebjk4jzg7FTox1C7i4XEV/Pike-Textiles-CPQ---Sample-book-quote-UI?node-id=0-1) and [Quote Builder](https://www.figma.com/design/rNrG5CYsgdV4ZqtGmnYmOv/Pike-CPQ---Quote-Builder) |
| `04-code` | The working prototype: a FastAPI REST API (`/api/v1/...`), the quote screen, the rules and pricing engine, the three JSON data files, the 10 critical tests, a Dockerfile and a CI pipeline. |
| `05-tests` | `Test-Report.pdf`: the 10 automated tests and 5 manual screen tests, with results and screenshots |
| `06-ai-disclosure` | `AI-Usage-Disclosure.pdf`: which AI tool was used, for what, and the prompts |

## The one idea to remember

The screen, the rules and the prices are kept apart.

- **Screen** – only asks questions and shows answers.
- **Rules** – say what is allowed (for example, a Medium book holds at most 30 slots).
- **Prices** – say what things cost (for example, velvet is £34.00 per square metre).

The catalogue, rules and prices live in three JSON data files. Changing a price or a limit means editing a file, not the code.

## Try it

```
cd 04-code
python3 -m venv .venv && source .venv/bin/activate
python -m pip install -r requirements.txt
python -m web.main                # then open http://localhost:8000 (API docs at /docs)
python -m pytest                  # 10 passed
```

Or in a container: `docker build -t pike-quote .` then `docker run --rm -p 8001:8001 pike-quote` and open http://localhost:8001.

## How it is published

- **GitHub** holds the code and documents. Every push runs the CI pipeline (`.github/workflows/ci.yml`): the 10 tests, then a Docker build and a `/health` check.
- **Render** builds the same Dockerfile from the `04-code` folder and runs it (free plan). Render gives the port in its `PORT` setting; the container uses 8001 when there is none.
