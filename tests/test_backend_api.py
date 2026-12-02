import json
import os
import sys
import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND_ROOT = os.path.join(REPO_ROOT, "backend")
for p in (REPO_ROOT, BACKEND_ROOT):
    if p not in sys.path:
        sys.path.insert(0, p)


def _load_app():
    from app import create_app
    from app.config import Config

    class TestConfig(Config):
        TESTING = True

    return create_app(config_class=TestConfig, start_broadcaster=False)


try:
    _app = _load_app()
    _DB_AVAILABLE = True
except Exception:
    _app = None
    _DB_AVAILABLE = False


@pytest.mark.skipif(not _DB_AVAILABLE, reason="PostgreSQL database not reachable in current environment")
class TestBackendAPI:
    @pytest.fixture(scope="class")
    def client(self):
        return _app.test_client()

    @pytest.fixture(scope="class")
    def owner_headers(self, client):
        from app.config import Config
        res = client.post("/api/auth/login", json={
            "email": Config.OWNER_EMAIL,
            "password": Config.OWNER_PASSWORD,
        })
        assert res.status_code == 200, res.get_json()
        token = res.get_json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    @pytest.fixture(scope="class")
    def operator_headers(self):
        from flask_jwt_extended import create_access_token
        with _app.app_context():
            tok = create_access_token(identity=json.dumps({
                "id": 9999,
                "email": "op@traffic.local",
                "name": "Operator",
                "role": "operator",
            }))
        return {"Authorization": f"Bearer {tok}"}

    def test_health_endpoint(self, client):
        res = client.get("/health")
        assert res.status_code == 200
        data = res.get_json()
        assert data["status"] == "healthy"
        assert data["database"] == "healthy"

    def test_auth_me_and_invalid_login(self, client, owner_headers):
        unauth = client.get("/api/auth/me")
        assert unauth.status_code == 401

        bad_login = client.post("/api/auth/login", json={"email": "bad", "password": "x"})
        assert bad_login.status_code == 400

        me = client.get("/api/auth/me", headers=owner_headers)
        assert me.status_code == 200
        assert me.get_json()["user"]["role"] == "owner"

    def test_rbac_blocks_operator_on_owner_routes(self, client, operator_headers):
        assert client.get("/api/auth/users", headers=operator_headers).status_code == 403
        assert client.post("/api/cameras", headers=operator_headers, json={"name": "X", "location": "Y"}).status_code == 403
        assert client.get("/api/reports", headers=operator_headers).status_code == 403

    def test_cameras_crud_cycle(self, client, owner_headers):
        res = client.get("/api/cameras", headers=owner_headers)
        assert res.status_code == 200
        cams = res.get_json()
        assert isinstance(cams, list) and len(cams) >= 1

        created = client.post("/api/cameras", headers=owner_headers, json={
            "name": "Pytest Temp Node",
            "location": "Test Sector",
            "zone": "Central Zone",
            "status": "active",
            "latitude": 12.97,
            "longitude": 77.59,
        })
        assert created.status_code == 201
        cam_id = created.get_json()["id"]

        updated = client.put(f"/api/cameras/{cam_id}", headers=owner_headers, json={
            "name": "Pytest Updated Node",
            "location": "Test Sector 2",
        })
        assert updated.status_code == 200

        deleted = client.delete(f"/api/cameras/{cam_id}", headers=owner_headers)
        assert deleted.status_code == 200

    def test_analytics_predictions_and_reports_routes(self, client, owner_headers):
        cams = client.get("/api/cameras", headers=owner_headers).get_json()
        cam_id = cams[0]["id"]

        stats = client.get("/api/analytics/overview-stats", headers=owner_headers)
        assert stats.status_code == 200
        assert "total_cameras" in stats.get_json()

        live = client.get(f"/api/analytics/live/{cam_id}", headers=owner_headers)
        assert live.status_code == 200
        assert "density_score" in live.get_json()

        hist = client.get(f"/api/analytics/history/{cam_id}", headers=owner_headers)
        assert hist.status_code == 200

        fore = client.get(f"/api/predictions/forecast/{cam_id}", headers=owner_headers)
        assert fore.status_code == 200
        assert len(fore.get_json()["forecasts"]) == 4

        csv_exp = client.get("/api/reports/export?scope=daily&format=csv", headers=owner_headers)
        assert csv_exp.status_code == 200

        xlsx_exp = client.get("/api/reports/export?scope=daily&format=excel", headers=owner_headers)
        assert xlsx_exp.status_code == 200

        # Test CSV validation endpoint rejects invalid CSV cleanly without corrupting DB
        import io
        bad_csv = (io.BytesIO(b"wrong_col\n123\n"), "bad.csv")
        csv_imp = client.post(
            "/api/analytics/import-csv",
            headers=owner_headers,
            data={"file": bad_csv},
            content_type="multipart/form-data",
        )
        assert csv_imp.status_code == 400

        # Test media analysis endpoint on generated image buffer
        import cv2
        import numpy as np
        img = np.zeros((240, 320, 3), dtype=np.uint8)
        ok, buf = cv2.imencode(".jpg", img)
        assert ok
        media_res = client.post(
            "/api/analytics/analyze-media",
            headers=owner_headers,
            data={"camera_id": str(cam_id), "file": (io.BytesIO(buf.tobytes()), "test.jpg")},
            content_type="multipart/form-data",
        )
        assert media_res.status_code == 200
        mdata = media_res.get_json()
        assert "vehicle_counts" in mdata and "heatmap" in mdata and "data_source" in mdata
