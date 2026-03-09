"""
Mock application loader — seeds a demo application for presentations.

Usage:
    python -m backend.scripts.load_mock_application

Creates an application, starts analysis, and prints the result.
Requires the backend to be running: uvicorn main:app
"""
import asyncio
import httpx
import json

BASE_URL = "http://localhost:8000"


async def run_demo() -> None:
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=60.0) as client:
        print("=" * 60)
        print("  CredAxis — Demo Application Loader")
        print("=" * 60)

        # 1. Create application
        print("\n[1] Creating application...")
        resp = await client.post("/applications", json={
            "company_name": "Acme Manufacturing Ltd.",
            "created_by": "demo_officer",
        })
        resp.raise_for_status()
        app = resp.json()
        app_id = app["application_id"]
        print(f"    ✓ Application created: {app_id}")
        print(f"    Status: {app['status']}")

        # 2. Start analysis
        print("\n[2] Triggering full analysis (background task)...")
        resp = await client.post(f"/applications/{app_id}/start-analysis")
        resp.raise_for_status()
        print(f"    ✓ Analysis started")

        # 3. Poll until done
        print("\n[3] Polling for completion...")
        for attempt in range(30):
            await asyncio.sleep(2)
            resp = await client.get(f"/applications/{app_id}")
            resp.raise_for_status()
            app = resp.json()
            status = app["status"]
            stage = app.get("analysis_progress_stage", "")
            print(f"    [{attempt+1:02d}] Status: {status} | Stage: {stage}")
            if status in ("SCORED", "AWAITING_HITL", "FAILED", "APPROVED"):
                break

        print(f"\n    Final status: {app['status']}")

        if app["status"] == "SCORED":
            # 4. Get versions
            print("\n[4] Fetching decision versions...")
            resp = await client.get(f"/applications/{app_id}/versions")
            versions = resp.json()
            for v in versions:
                print(f"    Version {v['version_number']}: "
                      f"score={v.get('risk_score'):.4f} "
                      f"grade={v.get('risk_grade')} "
                      f"rate={v.get('interest_rate'):.2f}% "
                      f"limit=₹{v.get('approved_limit'):,.0f}")

            # 5. Send a control chat message
            print("\n[5] Sending control mode instruction via chat...")
            resp = await client.post(f"/applications/{app_id}/chat", json={
                "message": "The company recently retired significant debt. Please recalculate with debt_to_equity at 0.8",
            })
            resp.raise_for_status()
            result = resp.json()
            new_v = result["new_version"]
            print(f"    ✓ New version created: v{new_v['version_number']}")
            print(f"    Risk score: {new_v.get('risk_score'):.4f}")
            print(f"    Grade: {new_v.get('risk_grade')}")

            # 6. Approve the latest version
            latest_version = new_v["version_number"]
            print(f"\n[6] Approving version {latest_version}...")
            resp = await client.post(
                f"/applications/{app_id}/versions/{latest_version}/approve"
            )
            resp.raise_for_status()
            action = resp.json()
            print(f"    ✓ {action['message']}")

        # 7. Final state
        print("\n[7] Final application state:")
        resp = await client.get(f"/applications/{app_id}")
        app = resp.json()
        print(json.dumps(app, indent=2, default=str))

        print("\n[8] Agent execution timeline:")
        resp = await client.get(f"/applications/{app_id}/agent-steps")
        steps = resp.json()
        for s in steps:
            print(f"    [{s['agent_name']}] confidence={s.get('confidence_score')} "
                  f"hitl={s['requires_human']}")

        print("\n" + "=" * 60)
        print("  Demo complete!")
        print("=" * 60)


if __name__ == "__main__":
    asyncio.run(run_demo())
