"""
Full end-to-end demo script — simulates the complete CredAxis flow.

Usage (from backend/ directory):
    python scripts/demo_run.py

Simulates:
  1. Create application
  2. Run analysis
  3. Trigger control modification
  4. Approve version
"""
import asyncio
import json

import httpx

BASE_URL = "http://localhost:8000"


async def demo() -> None:
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=120.0) as client:
        # Health check
        r = await client.get("/api/v1/health")
        assert r.status_code == 200, f"Backend not running: {r.text}"
        print("✓ Backend healthy")

        # 1. Create
        r = await client.post("/api/v1/applications", json={
            "company_name": "Pinnacle Steel Corp.",
            "created_by": "demo_analyst",
        })
        assert r.status_code == 201
        app_id = r.json()["application_id"]
        print(f"✓ Application created: {app_id}")

        # 2. Start analysis
        r = await client.post(f"/api/v1/applications/{app_id}/start-analysis")
        assert r.status_code == 202
        print("✓ Analysis started (polling...)")

        # 3. Poll
        for i in range(40):
            await asyncio.sleep(2)
            r = await client.get(f"/api/v1/applications/{app_id}")
            status = r.json()["status"]
            stage = r.json().get("analysis_progress_stage", "")
            print(f"  [{i:02d}] {status} | {stage}")
            if status in ("SCORED", "FAILED", "AWAITING_HITL"):
                break

        final_status = r.json()["status"]
        print(f"✓ Final status: {final_status}")

        if final_status == "SCORED":
            # 4. Control mode via chat
            r = await client.post(f"/api/v1/applications/{app_id}/chat", json={
                "message": "Set debt_to_equity to 0.7 due to new equity infusion"
            })
            assert r.status_code == 200, f"Chat failed with {r.status_code}: {r.text}"
            new_v = r.json()["new_version"]["version_number"]
            print(f"✓ Control mode: new version v{new_v}")

            # 5. Approve
            r = await client.post(f"/api/v1/applications/{app_id}/versions/{new_v}/approve")
            assert r.status_code == 200, f"Approve failed with {r.status_code}: {r.text}"
            print(f"✓ Version {new_v} approved")

        print("\n✓ Demo complete. Swagger: http://localhost:8000/docs")


if __name__ == "__main__":
    asyncio.run(demo())
