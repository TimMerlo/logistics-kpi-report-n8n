# Weekly Logistics KPI Report: SQL + n8n + Claude

An automated weekly report for logistics managers. Every Monday, n8n reads the KPIs from a Supabase (PostgreSQL) database, asks Claude to write a short summary, and sends the numbers and a chart to Telegram. All data in this repository is fake.

![Telegram report](docs/telegram_report.png)

## Demo video (1:24)

https://github.com/user-attachments/assets/94f0bbaa-b7fd-49cb-982d-4653df68714e

Every week, SQL views in Supabase calculate the KPIs,
and Claude writes a short summary for Telegram.
Automation developed by Teymur Adigozalov. Fake data, AI voice.

## The problem

Managers in a freight or cargo team often build the weekly shipment report by hand: export data, calculate on-time rates and averages, compare with last week, and write a summary. The work is repetitive, easy to forget, and the numbers can differ from person to person.

## The solution

A scheduled n8n workflow with three clear parts:

1. **SQL does the maths.** Two views (`weekly_kpi`, `lane_kpi`) in Supabase calculate shipments, on-time %, average transit time and cost per kg per week and per lane.
2. **Code compares weeks.** A Code node calculates the week-over-week change and finds the lane with the lowest on-time rate, the biggest drop and the biggest gain.
3. **Claude writes the words, not the numbers.** The model receives only the calculated facts as JSON and must use only those numbers. The message always shows the exact SQL numbers next to the summary, so a reader can check the text.

## How it works

![n8n workflow](docs/n8n_workflow_canvas.png)

1. **Trigger:** every Monday 08:00, or manually for a demo.
2. **Config:** project URL and Telegram chat ID in one place.
3. **Get weekly KPI / Get lane KPI:** REST calls to Supabase views.
4. **Build report (Code):** week-over-week comparison, lane ranking, and the prompt for the LLM.
5. **Ask Claude:** Anthropic Messages API (Haiku model, low cost).
6. **Compose message (Code):** formats the Telegram message and builds the chart link.
7. **Send report + Send chart:** Telegram bot.

### Reliability details

- If the LLM call fails or its answer is cut off (`stop_reason = max_tokens`), the workflow uses a template summary. The report is never empty and never ends mid-sentence.
- Network steps retry 3 times.
- The model sometimes returns a "thinking" block before the text block. The code reads the block of type `text`, not the first block.

## Tech

PostgreSQL (Supabase), SQL views, n8n (Schedule trigger, HTTP Request, Code, Telegram), Anthropic API, QuickChart for the chart image.

## Try it yourself

1. Create a free Supabase project and run `sql/01_schema_and_fake_data.sql` in the SQL Editor. It creates 320 fake shipments over 12 weeks.
2. Import `n8n/Weekly_KPI_Report_workflow.json` into n8n.
3. Create credentials: Supabase API (service role key), Anthropic API, Telegram API (a bot from @BotFather).
4. Fill in your project URL and Telegram chat ID in the node **Config (edit me)**.
5. Click **Execute workflow**.

Secrets live only in n8n credentials. This repository contains no keys or tokens.

## Results

Measured from real runs of this workflow (demo data):

- **Run time:** about 4 to 7 seconds from trigger to Telegram message, with no human step.
- **Cost per report:** about USD 0.0002. A typical run sends roughly 400 input tokens and gets about 400 output tokens from Claude Haiku 5.5 (USD 0.10 / 0.50 per million tokens). A year of weekly reports costs about one cent.
- **Consistency:** the numbers come from SQL views, so the report is the same every time and anyone can re-check it with the same query.

## What I would add next

- Alerts when a lane's on-time rate falls below a threshold.
- A per-customer report.
- Live tracking data instead of the demo table.

---

Developed by **Teymur Adigozalov** · [GitHub profile](https://github.com/TimMerlo)
