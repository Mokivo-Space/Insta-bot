"""Render Cron entrypoint for Mokivo's scheduled automation cycle."""
import asyncio
from main import app

async def main():
    if not app.state.mokivo_automation_enabled():
        print("Mokivo automation is paused; skipping this scheduled run.")
        return
    result = await app.state.mokivo_automation_cycle()
    print(result.get("message", "Mokivo automation cycle completed."))

if __name__ == "__main__":
    asyncio.run(main())
