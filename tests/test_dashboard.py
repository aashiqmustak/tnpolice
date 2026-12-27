import re
from pathlib import Path

import pytest

from test_pipeline import client


@pytest.mark.skipif(not Path("frontend/dist/index.html").exists(), reason="requires npm run build")
async def test_dashboard(client):
    page = await client.get("/dashboard/")
    assert page.status_code == 200 and "SIDAZ Sentinel" in page.text
    assets = re.findall(r'(?:src|href)="(/dashboard/assets/[^"]+)"', page.text)
    assert len(assets) >= 2
    for url in assets:
        response = await client.get(url)
        assert response.status_code == 200
        assert "sentinel123" not in response.text
