"""HTTP API (thư viện chuẩn) phục vụ giao diện web. Mọi endpoint nằm dưới /api/v1."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from admission_core.inference import PredictionError, Predictor

MAX_BODY = 256 * 1024
MAX_BATCH = 300


def create_server(config, host="127.0.0.1", port=8000, allowed_origin="*"):
    """Tạo HTTP server (thư viện chuẩn) phục vụ /api/v1.

    Bản phát hành được nạp một lần. Nếu nạp lỗi, server vẫn chạy và báo lỗi qua /health và mã 503.

    Args:
        config: Config. Dùng paths.models, paths.reports.
        host: địa chỉ lắng nghe.
        port: cổng; 0 để hệ điều hành chọn cổng trống.
        allowed_origin: giá trị header Access-Control-Allow-Origin (CORS).

    Returns:
        
        ThreadingHTTPServer chưa chạy.
    """
    try:
        predictor, load_error = Predictor(config.path("models")), None
    except Exception as error:  # máy chủ vẫn chạy để báo lỗi qua /health
        predictor, load_error = None, str(error)
    evaluation_path = config.path("reports") / "evaluation.json"
    audit_path = config.path("reports") / "modeler_audit.json"

    class Handler(BaseHTTPRequestHandler):
        """Xử lý request HTTP cho các endpoint /api/v1."""
        def log_message(self, *args):
            """Tắt log truy cập mặc định của BaseHTTPRequestHandler.

            Args:
                *args: tham số định dạng log (bỏ qua).
            """
            pass

        def _headers(self, status, length=0):
            """Gửi dòng trạng thái và header JSON, CORS.

            Args:
                status: mã HTTP.
                length: độ dài body (byte).
            """
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", allowed_origin)
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Content-Length", str(length))
            self.end_headers()

        def send_json(self, status, payload):
            """Gửi một phản hồi JSON UTF-8.

            Args:
                status: mã HTTP.
                payload: đối tượng tuần tự hóa được sang JSON (không chứa NaN).
            """
            body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
            self._headers(status, len(body))
            self.wfile.write(body)

        def do_OPTIONS(self):
            """Trả lời preflight CORS với mã 204."""
            self._headers(204)

        def _ready(self):
            """Kiểm tra bản phát hành đã nạp; nếu chưa thì gửi 503.

            Returns:
        
                True nếu sẵn sàng phục vụ.
            """
            if predictor is None:
                self.send_json(503, {"error": "Chưa nạp được bản phát hành", "detail": load_error})
                return False
            return True

        def do_GET(self):
            """Định tuyến các endpoint GET: /health, /evaluation, /model, /schools, /programs, /cdf,
            /trends/keywords, /trends.

            Lỗi PredictionError trả về mã của nó; tham số thiếu hoặc sai kiểu trả về 400; endpoint lạ trả về 404.
            """
            url = urlparse(self.path)
            query = {k: v[0] for k, v in parse_qs(url.query).items()}
            try:
                if url.path == "/api/v1/health":
                    self.send_json(200 if predictor else 503, {"ready": predictor is not None, "error": load_error})
                elif url.path == "/api/v1/evaluation":
                    if not evaluation_path.exists():
                        raise PredictionError("Chưa có báo cáo đánh giá", 404)
                    report = json.loads(evaluation_path.read_text(encoding="utf-8"))
                    audit = json.loads(audit_path.read_text(encoding="utf-8")) if audit_path.exists() else None
                    self.send_json(200, {"evaluation": report, "data_audit": audit})
                elif not self._ready():
                    return
                elif url.path == "/api/v1/model":
                    self.send_json(200, predictor.metadata)
                elif url.path == "/api/v1/schools":
                    self.send_json(200, predictor.schools())
                elif url.path == "/api/v1/programs":
                    self.send_json(200, predictor.programs(query.get("school_id"), query.get("q"),
                                                           query.get("mode", "forecast"), query.get("year"),
                                                           min(int(query.get("limit", 200)), 1000)))
                elif url.path == "/api/v1/cdf":
                    self.send_json(200, predictor.cdf_curve(int(query["year"]), query["block"]))
                elif url.path == "/api/v1/trends/keywords":
                    self.send_json(200, predictor.trend_keywords(query.get("type", "school")))
                elif url.path == "/api/v1/trends":
                    self.send_json(200, predictor.trend_series(query.get("type", "school"), query["keyword"]))
                else:
                    self.send_json(404, {"error": "Endpoint không tồn tại"})
            except PredictionError as error:
                self.send_json(error.status, {"error": str(error)})
            except (KeyError, ValueError) as error:
                self.send_json(400, {"error": f"Tham số không hợp lệ: {error}"})

        def do_POST(self):
            """Định tuyến các endpoint POST: /predict (một dự báo) và /predict/batch (tối đa MAX_BATCH dự báo).

            Body tối đa MAX_BODY byte. Ở /predict/batch, lỗi của từng phần tử được trả trong kết quả của phần tử đó
            ({"ok": false, "error": ...}) thay vì làm hỏng cả request.
            """
            url = urlparse(self.path)
            if url.path not in ("/api/v1/predict", "/api/v1/predict/batch"):
                self.send_json(404, {"error": "Endpoint không tồn tại"})
                return
            if not self._ready():
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= MAX_BODY:
                    raise PredictionError("Kích thước request không hợp lệ", 400)
                body = json.loads(self.rfile.read(size).decode("utf-8"))
                if url.path == "/api/v1/predict":
                    self.send_json(200, predictor.predict(body))
                    return
                items = body.get("items") if isinstance(body, dict) else None
                if not isinstance(items, list) or not 0 < len(items) <= MAX_BATCH:
                    raise PredictionError(f"items phải là danh sách 1..{MAX_BATCH} phần tử", 400)
                results = []
                for item in items:
                    try:
                        results.append({"ok": True, "result": predictor.predict(item)})
                    except PredictionError as error:
                        results.append({"ok": False, "error": str(error)})
                self.send_json(200, {"results": results})
            except PredictionError as error:
                self.send_json(error.status, {"error": str(error)})
            except (ValueError, UnicodeError) as error:
                self.send_json(400, {"error": f"JSON không hợp lệ: {error}"})
            except Exception:
                self.send_json(500, {"error": "Lỗi suy luận nội bộ"})

    return ThreadingHTTPServer((host, port), Handler)


def serve(config, host="127.0.0.1", port=8000):
    """Khởi chạy API và phục vụ tới khi bị ngắt (Ctrl+C).

    Args:
        config: Config.
        host: địa chỉ lắng nghe.
        port: cổng.

    Returns:
        
        None.
    """
    server = create_server(config, host, port)
    print(f"API: http://{host}:{server.server_port}/api/v1/health")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
